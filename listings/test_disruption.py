from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from listings.models import HarvestListing, Bid, HarvestDisruption
from listings.forms import HarvestDisruptionForm
from contracts.models import ForwardContract


User = get_user_model()


class HarvestDisruptionTests(TestCase):

    def setUp(self):

        self.cooperative = User.objects.create_user(
            username="coop1",
            email="coop1@example.com",
            password="TestPassword123!",
            role="COOPERATIVE"
        )

        self.other_cooperative = User.objects.create_user(
            username="coop2",
            email="coop2@example.com",
            password="TestPassword123!",
            role="COOPERATIVE"
        )

        self.buyer = User.objects.create_user(
            username="buyer1",
            email="buyer1@example.com",
            password="TestPassword123!",
            role="BUYER"
        )

        self.other_buyer = User.objects.create_user(
            username="buyer2",
            email="buyer2@example.com",
            password="TestPassword123!",
            role="BUYER"
        )

        self.listing = HarvestListing.objects.create(
            cooperative=self.cooperative,
            crop_name="Yellow Corn",
            description="Disruption test harvest",
            quantity_kg=Decimal("500.00"),
            starting_bid=Decimal("40.00"),
            harvest_date=timezone.localdate() + timedelta(days=10),
            auction_deadline=timezone.now() + timedelta(days=1),
            status=HarvestListing.Status.OPEN
        )

        self.disruption_url = reverse(
            "listings:listing_disruption",
            args=[self.listing.pk]
        )

        self.valid_data = {
            "reason": "PEST_INFESTATION",
            "description": "Severe pest infestation damaged the harvest."
        }

    # --------------------------------------------------
    # Helpers
    # --------------------------------------------------

    def report_disruption(self, user=None, data=None):

        if user is None:
            user = self.cooperative

        self.client.force_login(user)

        return self.client.post(
            self.disruption_url,
            self.valid_data if data is None else data
        )

    def create_bid(self, buyer=None, amount="60.00"):

        return Bid.objects.create(
            listing=self.listing,
            buyer=buyer or self.buyer,
            amount=Decimal(amount)
        )

    def create_contract(self):

        self.create_bid()

        self.listing.auction_deadline = (
            timezone.now() - timedelta(minutes=5)
        )

        self.listing.save(
            update_fields=["auction_deadline"]
        )

        self.client.force_login(self.cooperative)

        self.client.post(
            reverse(
                "listings:listing_finalize",
                args=[self.listing.pk]
            )
        )

        self.listing.refresh_from_db()

        return ForwardContract.objects.get(
            listing=self.listing
        )

    # --------------------------------------------------
    # Disruption form validation
    # --------------------------------------------------

    def test_valid_disruption_form(self):

        form = HarvestDisruptionForm(
            data=self.valid_data
        )

        self.assertTrue(form.is_valid())

    def test_reason_is_required(self):

        form = HarvestDisruptionForm(data={
            "reason": "",
            "description": "Harvest damaged."
        })

        self.assertFalse(form.is_valid())
        self.assertIn("reason", form.errors)

    def test_invalid_reason_rejected(self):

        form = HarvestDisruptionForm(data={
            "reason": "INVALID_REASON",
            "description": "Harvest damaged."
        })

        self.assertFalse(form.is_valid())

    def test_description_is_required(self):

        form = HarvestDisruptionForm(data={
            "reason": "CROP_FAILURE",
            "description": ""
        })

        self.assertFalse(form.is_valid())
        self.assertIn("description", form.errors)

    def test_whitespace_description_rejected(self):

        form = HarvestDisruptionForm(data={
            "reason": "CROP_FAILURE",
            "description": "     "
        })

        self.assertFalse(form.is_valid())

    def test_description_length_limit(self):

        form = HarvestDisruptionForm(data={
            "reason": "CROP_FAILURE",
            "description": "A" * 1001
        })

        self.assertFalse(form.is_valid())

    def test_description_whitespace_removed(self):

        form = HarvestDisruptionForm(data={
            "reason": "CROP_FAILURE",
            "description": "  Harvest damaged.  "
        })

        self.assertTrue(form.is_valid())

        self.assertEqual(
            form.cleaned_data["description"],
            "Harvest damaged."
        )

    # --------------------------------------------------
    # Authorization and security
    # --------------------------------------------------

    def test_anonymous_get_redirects_to_login(self):

        response = self.client.get(
            self.disruption_url
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("next=", response.url)

    def test_anonymous_post_redirects_to_login(self):

        response = self.client.post(
            self.disruption_url,
            self.valid_data
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("next=", response.url)
        self.assertEqual(HarvestDisruption.objects.count(), 0)

    def test_buyer_cannot_access_reporting_form(self):

        self.client.force_login(self.buyer)

        response = self.client.get(
            self.disruption_url
        )

        self.assertEqual(response.status_code, 403)

    def test_buyer_cannot_report_disruption(self):

        response = self.report_disruption(
            user=self.buyer
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(HarvestDisruption.objects.count(), 0)

    def test_other_cooperative_cannot_access_form(self):

        self.client.force_login(
            self.other_cooperative
        )

        response = self.client.get(
            self.disruption_url
        )

        self.assertEqual(response.status_code, 404)

    def test_other_cooperative_cannot_report(self):

        response = self.report_disruption(
            user=self.other_cooperative
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(HarvestDisruption.objects.count(), 0)

    def test_owner_can_access_reporting_form(self):

        self.client.force_login(self.cooperative)

        response = self.client.get(
            self.disruption_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            "listings/disruption_form.html"
        )

    def test_reporting_requires_csrf_token(self):

        csrf_client = Client(
            enforce_csrf_checks=True
        )

        csrf_client.force_login(self.cooperative)

        response = csrf_client.post(
            self.disruption_url,
            self.valid_data
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(HarvestDisruption.objects.count(), 0)

    def test_forged_reporter_is_ignored(self):

        data = {
            **self.valid_data,
            "reported_by": self.other_cooperative.pk
        }

        self.report_disruption(data=data)

        disruption = HarvestDisruption.objects.get(
            listing=self.listing
        )

        self.assertEqual(
            disruption.reported_by,
            self.cooperative
        )

    def test_superuser_cannot_report_disruption(self):

        admin = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="TestPassword123!",
            role="COOPERATIVE"
        )

        response = self.report_disruption(user=admin)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(HarvestDisruption.objects.count(), 0)

    # --------------------------------------------------
    # Listing cancellation
    # --------------------------------------------------

    def test_open_listing_without_bids_cancelled(self):

        response = self.report_disruption()

        self.assertRedirects(
            response,
            reverse("listings:listing_list")
        )

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED
        )

    def test_disruption_record_created(self):

        self.report_disruption()

        disruption = HarvestDisruption.objects.get(
            listing=self.listing
        )

        self.assertEqual(
            disruption.reported_by,
            self.cooperative
        )

        self.assertEqual(
            disruption.reason,
            self.valid_data["reason"]
        )

        self.assertEqual(
            disruption.description,
            self.valid_data["description"]
        )

        self.assertIsNotNone(disruption.created_at)

    def test_existing_bids_preserved(self):

        self.create_bid(amount="50.00")

        self.create_bid(
            buyer=self.other_buyer,
            amount="65.00"
        )

        self.report_disruption()

        self.listing.refresh_from_db()

        self.assertEqual(self.listing.bids.count(), 2)

        self.assertEqual(
            self.listing.highest_bid.amount,
            Decimal("65.00")
        )

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED
        )

    def test_invalid_report_does_not_cancel_listing(self):

        self.report_disruption(data={
            "reason": "",
            "description": ""
        })

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

        self.assertEqual(
            HarvestDisruption.objects.count(),
            0
        )

    def test_duplicate_report_rejected(self):

        self.report_disruption()
        self.report_disruption()

        self.assertEqual(
            HarvestDisruption.objects.filter(
                listing=self.listing
            ).count(),
            1
        )

    def test_cancelled_listing_excluded_from_marketplace(self):

        self.report_disruption()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace")
        )

        self.assertNotContains(
            response,
            self.listing.crop_name
        )

    def test_cancelled_listing_rejects_new_bids(self):

        self.report_disruption()

        self.client.force_login(self.buyer)

        self.client.post(
            reverse(
                "listings:listing_bid",
                args=[self.listing.pk]
            ),
            {"amount": "100.00"}
        )

        self.assertEqual(self.listing.bids.count(), 0)

    def test_cancelled_listing_cannot_be_finalized(self):

        self.create_bid()
        self.report_disruption()

        self.client.post(
            reverse(
                "listings:listing_finalize",
                args=[self.listing.pk]
            )
        )

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED
        )

        self.assertFalse(
            ForwardContract.objects.filter(
                listing=self.listing
            ).exists()
        )

    def test_closed_listing_without_contract_rejected(self):

        self.listing.status = HarvestListing.Status.CLOSED

        self.listing.save(
            update_fields=["status"]
        )

        self.report_disruption()

        self.assertEqual(
            HarvestDisruption.objects.count(),
            0
        )

    # --------------------------------------------------
    # Forward contract cancellation
    # --------------------------------------------------

    def test_pending_contract_cancelled(self):

        contract = self.create_contract()

        self.report_disruption()

        contract.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.CANCELLED
        )

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED
        )

    def test_original_contract_terms_preserved(self):

        contract = self.create_contract()

        original_terms = (
            contract.crop_name,
            contract.quantity_kg,
            contract.price_per_kg,
            contract.total_value,
            contract.buyer_id,
            contract.cooperative_id,
            contract.winning_bid_id,
            contract.harvest_date,
            contract.created_at
        )

        self.report_disruption()

        contract.refresh_from_db()

        self.assertEqual(
            original_terms,
            (
                contract.crop_name,
                contract.quantity_kg,
                contract.price_per_kg,
                contract.total_value,
                contract.buyer_id,
                contract.cooperative_id,
                contract.winning_bid_id,
                contract.harvest_date,
                contract.created_at
            )
        )

    def test_fulfilled_contract_cannot_be_cancelled(self):

        contract = self.create_contract()

        contract.status = ForwardContract.Status.FULFILLED
        contract.fulfilled_at = timezone.now()

        contract.save(
            update_fields=["status", "fulfilled_at"]
        )

        self.report_disruption()

        contract.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.FULFILLED
        )

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED
        )

        self.assertEqual(
            HarvestDisruption.objects.count(),
            0
        )

    def test_cancelled_contract_cannot_be_fulfilled(self):

        contract = self.create_contract()

        self.report_disruption()

        self.client.post(
            reverse(
                "contracts:contract_fulfill",
                args=[contract.pk]
            )
        )

        contract.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.CANCELLED
        )

        self.assertIsNone(contract.fulfilled_at)

    def test_cancellation_transaction_rolls_back(self):

        contract = self.create_contract()

        with patch(
            "listings.views.ForwardContract.save",
            side_effect=IntegrityError("Simulated failure")
        ):

            with self.assertRaises(IntegrityError):
                self.report_disruption()

        contract.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING
        )

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED
        )

        self.assertEqual(
            HarvestDisruption.objects.count(),
            0
        )

    # --------------------------------------------------
    # Cancellation visibility
    # --------------------------------------------------

    def test_buyer_can_view_cancelled_contract(self):

        contract = self.create_contract()

        self.report_disruption()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse(
                "contracts:contract_detail",
                args=[contract.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "Cancellation details"
        )

        self.assertContains(
            response,
            self.valid_data["description"]
        )

    def test_unrelated_buyer_cannot_view_contract(self):

        contract = self.create_contract()

        self.report_disruption()

        self.client.force_login(self.other_buyer)

        response = self.client.get(
            reverse(
                "contracts:contract_detail",
                args=[contract.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_winning_bid_preserved_in_my_bids(self):

        contract = self.create_contract()

        self.report_disruption()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:my_bids")
        )

        self.assertContains(
            response,
            "Won - forward contract cancelled"
        )

        self.assertContains(
            response,
            reverse(
                "contracts:contract_detail",
                args=[contract.pk]
            )
        )

    def test_cancelled_auction_visible_in_my_bids(self):

        self.create_bid()
        self.report_disruption()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:my_bids")
        )

        self.assertContains(
            response,
            "Auction cancelled"
        )

        self.assertContains(
            response,
            self.valid_data["description"]
        )

    def test_disruption_visible_in_incoming_bids(self):

        self.create_bid()
        self.report_disruption()

        response = self.client.get(
            reverse("listings:incoming_bids")
        )

        self.assertContains(
            response,
            "Harvest disruption"
        )

        self.assertContains(
            response,
            self.valid_data["description"]
        )

    def test_disruption_visible_in_harvest_listings(self):

        self.report_disruption()

        response = self.client.get(
            reverse("listings:listing_list")
        )

        self.assertContains(
            response,
            self.valid_data["description"]
        )

        self.assertNotContains(
            response,
            self.disruption_url
        )