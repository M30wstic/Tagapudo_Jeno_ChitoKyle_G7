from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from listings.models import HarvestListing, Bid
from .models import ForwardContract


User = get_user_model()


class ForwardContractTests(TestCase):

    def setUp(self):
        self.cooperative = User.objects.create_user(
            username="contract_coop",
            email="coop@example.com",
            password="TestPassword123!",
            role="COOPERATIVE"
        )

        self.other_cooperative = User.objects.create_user(
            username="other_coop",
            email="othercoop@example.com",
            password="TestPassword123!",
            role="COOPERATIVE"
        )

        self.buyer = User.objects.create_user(
            username="contract_buyer",
            email="buyer@example.com",
            password="TestPassword123!",
            role="BUYER"
        )

        self.other_buyer = User.objects.create_user(
            username="other_buyer",
            email="otherbuyer@example.com",
            password="TestPassword123!",
            role="BUYER"
        )

        self.listing = HarvestListing.objects.create(
            cooperative=self.cooperative,
            crop_name="Yellow Corn",
            description="Contract testing",
            quantity_kg=Decimal("500.00"),
            starting_bid=Decimal("40.00"),
            harvest_date=timezone.localdate(),
            auction_deadline=(
                timezone.now() - timedelta(minutes=5)
            ),
            status=HarvestListing.Status.OPEN
        )

        self.finalize_url = reverse(
            "listings:listing_finalize",
            kwargs={"pk": self.listing.pk}
        )

        self.contract_list_url = reverse(
            "contracts:contract_list"
        )

    # ==========================================
    # HELPER METHODS
    # ==========================================

    def create_bid(self, amount="60.00", buyer=None):
        return Bid.objects.create(
            listing=self.listing,
            buyer=buyer or self.buyer,
            amount=Decimal(amount)
        )

    def finalize_auction(self):
        self.client.force_login(self.cooperative)
        return self.client.post(self.finalize_url)

    def create_contract(self):
        self.create_bid()
        self.finalize_auction()

        return ForwardContract.objects.get(
            listing=self.listing
        )

    def detail_url(self, contract):
        return reverse(
            "contracts:contract_detail",
            kwargs={"pk": contract.pk}
        )

    def fulfill_url(self, contract):
        return reverse(
            "contracts:contract_fulfill",
            kwargs={"pk": contract.pk}
        )

    def fulfill_contract(self, contract, user=None):
        self.client.force_login(
            user or self.cooperative
        )

        return self.client.post(
            self.fulfill_url(contract)
        )

    def assert_invalid_update(self, contract, **fields):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ForwardContract.objects.filter(
                    pk=contract.pk
                ).update(**fields)

    # ==========================================
    # AUTOMATIC CONTRACT GENERATION (8)
    # ==========================================

    def test_finalization_generates_contract(self):
        self.create_bid()

        response = self.finalize_auction()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            ForwardContract.objects.count(), 1
        )

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED
        )

    def test_contract_uses_highest_bid(self):
        self.create_bid("50.00", self.other_buyer)

        winning_bid = self.create_bid(
            "75.00",
            self.buyer
        )

        self.finalize_auction()

        contract = ForwardContract.objects.get()

        self.assertEqual(
            contract.winning_bid,
            winning_bid
        )

        self.assertEqual(contract.buyer, self.buyer)

        self.assertEqual(
            contract.price_per_kg,
            Decimal("75.00")
        )

    def test_contract_preserves_agreed_terms(self):
        contract = self.create_contract()

        self.assertEqual(
            contract.cooperative,
            self.cooperative
        )

        self.assertEqual(contract.buyer, self.buyer)
        self.assertEqual(contract.listing, self.listing)

        self.assertEqual(
            contract.crop_name,
            self.listing.crop_name
        )

        self.assertEqual(
            contract.quantity_kg,
            self.listing.quantity_kg
        )

        self.assertEqual(
            contract.harvest_date,
            self.listing.harvest_date
        )

        self.assertEqual(
            contract.price_per_kg,
            Decimal("60.00")
        )

    def test_contract_initial_status_pending(self):
        contract = self.create_contract()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

        self.assertIsNone(contract.fulfilled_at)

    def test_no_bids_means_no_contract(self):
        self.finalize_auction()

        self.assertEqual(
            ForwardContract.objects.count(), 0
        )

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED
        )

    def test_active_auction_cannot_generate_contract(self):
        self.listing.auction_deadline = (
            timezone.now() + timedelta(hours=1)
        )

        self.listing.save(
            update_fields=["auction_deadline"]
        )

        self.create_bid()
        self.finalize_auction()

        self.assertEqual(
            ForwardContract.objects.count(), 0
        )

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

    def test_repeated_finalization_no_duplicate_contract(self):
        self.create_contract()
        self.finalize_auction()

        self.assertEqual(
            ForwardContract.objects.count(), 1
        )

    def test_contract_failure_rolls_back_finalization(self):
        self.create_bid()

        with patch(
            "listings.views.ForwardContract.objects.create",
            side_effect=IntegrityError(
                "Simulated contract creation failure"
            )
        ):
            with self.assertRaises(IntegrityError):
                self.finalize_auction()

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

        self.assertEqual(
            ForwardContract.objects.count(), 0
        )

    # ==========================================
    # MODEL AND DATABASE CONSTRAINTS (8)
    # ==========================================

    def test_contract_total_value(self):
        contract = self.create_contract()

        self.assertEqual(
            contract.total_value,
            Decimal("30000.00")
        )

    def test_contract_rejects_invalid_quantity(self):
        contract = self.create_contract()

        for quantity in ["0.00", "-1.00"]:
            with self.subTest(quantity=quantity):
                self.assert_invalid_update(
                    contract,
                    quantity_kg=Decimal(quantity)
                )

    def test_contract_rejects_invalid_price(self):
        contract = self.create_contract()

        for price in ["0.00", "-1.00"]:
            with self.subTest(price=price):
                self.assert_invalid_update(
                    contract,
                    price_per_kg=Decimal(price)
                )

    def test_contract_rejects_invalid_status(self):
        contract = self.create_contract()

        self.assert_invalid_update(
            contract,
            status="INVALID"
        )

    def test_contract_rejects_empty_crop_name(self):
        contract = self.create_contract()

        self.assert_invalid_update(
            contract,
            crop_name=""
        )

    def test_contract_rejects_identical_parties(self):
        contract = self.create_contract()

        self.assert_invalid_update(
            contract,
            buyer_id=self.cooperative.pk
        )

    def test_fulfilled_contract_requires_timestamp(self):
        contract = self.create_contract()

        self.assert_invalid_update(
            contract,
            status=ForwardContract.Status.FULFILLED,
            fulfilled_at=None
        )

    def test_pending_contract_rejects_fulfillment_timestamp(self):
        contract = self.create_contract()

        self.assert_invalid_update(
            contract,
            fulfilled_at=timezone.now()
        )

    # ==========================================
    # ACCESS AND OWNERSHIP (10)
    # ==========================================

    def test_contract_list_requires_login(self):
        response = self.client.get(
            self.contract_list_url
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_contract_detail_requires_login(self):
        contract = self.create_contract()

        self.client.logout()

        response = self.client.get(
            self.detail_url(contract)
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_cooperative_sees_own_contract(self):
        contract = self.create_contract()

        self.client.force_login(self.cooperative)

        response = self.client.get(
            self.contract_list_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            contract,
            response.context["contracts"]
        )

    def test_buyer_sees_own_contract(self):
        contract = self.create_contract()

        self.client.force_login(self.buyer)

        response = self.client.get(
            self.contract_list_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            contract,
            response.context["contracts"]
        )

    def test_other_cooperative_cannot_list_contract(self):
        contract = self.create_contract()

        self.client.force_login(
            self.other_cooperative
        )

        response = self.client.get(
            self.contract_list_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            contract,
            response.context["contracts"]
        )

    def test_other_buyer_cannot_list_contract(self):
        contract = self.create_contract()

        self.client.force_login(self.other_buyer)

        response = self.client.get(
            self.contract_list_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            contract,
            response.context["contracts"]
        )

    def test_other_cooperative_cannot_view_contract(self):
        contract = self.create_contract()

        self.client.force_login(
            self.other_cooperative
        )

        response = self.client.get(
            self.detail_url(contract)
        )

        self.assertEqual(response.status_code, 404)

    def test_other_buyer_cannot_view_contract(self):
        contract = self.create_contract()

        self.client.force_login(self.other_buyer)

        response = self.client.get(
            self.detail_url(contract)
        )

        self.assertEqual(response.status_code, 404)

    def test_contract_participants_can_view_details(self):
        contract = self.create_contract()

        for user in [self.cooperative, self.buyer]:

            with self.subTest(user=user.username):

                self.client.force_login(user)

                response = self.client.get(
                    self.detail_url(contract)
                )

                self.assertEqual(
                    response.status_code, 200
                )

                self.assertEqual(
                    response.context["contract"],
                    contract
                )

    def test_superuser_cannot_access_contract_pages(self):
        contract = self.create_contract()

        admin = User.objects.create_superuser(
            username="contract_admin",
            email="admin@example.com",
            password="TestPassword123!",
            role="BUYER"
        )

        self.client.force_login(admin)

        for url in [
            self.contract_list_url,
            self.detail_url(contract)
        ]:
            with self.subTest(url=url):
                response = self.client.get(url)

                self.assertEqual(
                    response.status_code, 403
                )

    # ==========================================
    # CONTRACT FULFILLMENT (10)
    # ==========================================

    def test_owner_can_fulfill_contract(self):
        contract = self.create_contract()

        response = self.fulfill_contract(contract)

        self.assertEqual(response.status_code, 302)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.FULFILLED
        )

        self.assertIsNotNone(contract.fulfilled_at)

    def test_buyer_cannot_fulfill_contract(self):
        contract = self.create_contract()

        response = self.fulfill_contract(
            contract,
            self.buyer
        )

        self.assertEqual(response.status_code, 403)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

    def test_other_cooperative_cannot_fulfill_contract(self):
        contract = self.create_contract()

        response = self.fulfill_contract(
            contract,
            self.other_cooperative
        )

        self.assertEqual(response.status_code, 404)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

    def test_fulfillment_requires_login(self):
        contract = self.create_contract()

        self.client.logout()

        response = self.client.post(
            self.fulfill_url(contract)
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

    def test_early_fulfillment_rejected(self):
        contract = self.create_contract()

        contract.harvest_date = (
            timezone.localdate() + timedelta(days=1)
        )

        contract.save(update_fields=["harvest_date"])

        self.fulfill_contract(contract)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

        self.assertIsNone(contract.fulfilled_at)

    def test_cancelled_contract_cannot_be_fulfilled(self):
        contract = self.create_contract()

        contract.status = ForwardContract.Status.CANCELLED
        contract.save(update_fields=["status"])

        self.fulfill_contract(contract)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.CANCELLED
        )

        self.assertIsNone(contract.fulfilled_at)

    def test_repeated_fulfillment_rejected(self):
        contract = self.create_contract()

        self.fulfill_contract(contract)
        contract.refresh_from_db()

        original_timestamp = contract.fulfilled_at

        self.fulfill_contract(contract)
        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.FULFILLED
        )

        self.assertEqual(
            contract.fulfilled_at,
            original_timestamp
        )

    def test_fulfillment_rejects_get_request(self):
        contract = self.create_contract()

        self.client.force_login(self.cooperative)

        response = self.client.get(
            self.fulfill_url(contract)
        )

        self.assertEqual(response.status_code, 405)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

    def test_fulfillment_requires_csrf_token(self):
        contract = self.create_contract()

        client = Client(enforce_csrf_checks=True)

        client.force_login(self.cooperative)

        response = client.post(
            self.fulfill_url(contract)
        )

        self.assertEqual(response.status_code, 403)

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

    def test_buyer_can_view_fulfilled_contract(self):
        contract = self.create_contract()

        self.fulfill_contract(contract)

        self.client.force_login(self.buyer)

        response = self.client.get(
            self.detail_url(contract)
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["contract"].status,
            ForwardContract.Status.FULFILLED
        )

        self.assertFalse(
            response.context["can_fulfill"]
        )

        self.assertContains(
            response,
            "This contract has been successfully fulfilled."
        )