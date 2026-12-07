from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from contracts.models import ForwardContract
from .models import HarvestListing, Bid


User = get_user_model()


class BidManagementTests(TestCase):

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
            quantity_kg=Decimal("500.00"),
            starting_bid=Decimal("40.00"),
            harvest_date=(
                timezone.localdate() + timedelta(days=10)
            ),
            auction_deadline=(
                timezone.now() + timedelta(days=1)
            ),
            status=HarvestListing.Status.OPEN
        )

        self.other_listing = HarvestListing.objects.create(
            cooperative=self.other_cooperative,
            crop_name="Rice",
            quantity_kg=Decimal("100.00"),
            starting_bid=Decimal("30.00"),
            harvest_date=(
                timezone.localdate() + timedelta(days=10)
            ),
            auction_deadline=(
                timezone.now() + timedelta(days=1)
            ),
            status=HarvestListing.Status.OPEN
        )

        self.bid = Bid.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            amount=Decimal("60.00")
        )

        self.other_bid = Bid.objects.create(
            listing=self.other_listing,
            buyer=self.other_buyer,
            amount=Decimal("50.00")
        )

        self.incoming_bids_url = reverse(
            "listings:incoming_bids"
        )

        self.my_bids_url = reverse(
            "listings:my_bids"
        )

    # ==========================================
    # INCOMING BIDS TESTS (4)
    # ==========================================

    def test_incoming_bids_requires_login(self):
        response = self.client.get(
            self.incoming_bids_url
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_buyer_cannot_access_incoming_bids(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            self.incoming_bids_url
        )

        self.assertEqual(response.status_code, 403)

    def test_cooperative_sees_only_owned_listings(self):
        self.client.force_login(self.cooperative)

        response = self.client.get(
            self.incoming_bids_url
        )

        self.assertEqual(response.status_code, 200)

        listings = response.context["listings"]

        self.assertIn(self.listing, listings)
        self.assertNotIn(self.other_listing, listings)

    def test_incoming_bids_excludes_listings_without_bids(self):
        empty_listing = HarvestListing.objects.create(
            cooperative=self.cooperative,
            crop_name="Banana",
            quantity_kg=Decimal("100.00"),
            starting_bid=Decimal("20.00"),
            harvest_date=(
                timezone.localdate() + timedelta(days=10)
            ),
            auction_deadline=(
                timezone.now() + timedelta(days=1)
            ),
            status=HarvestListing.Status.OPEN
        )

        self.client.force_login(self.cooperative)

        response = self.client.get(
            self.incoming_bids_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            empty_listing,
            response.context["listings"]
        )

    # ==========================================
    # MY BIDS TESTS (4)
    # ==========================================

    def test_my_bids_requires_login(self):
        response = self.client.get(
            self.my_bids_url
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_cooperative_cannot_access_my_bids(self):
        self.client.force_login(self.cooperative)

        response = self.client.get(
            self.my_bids_url
        )

        self.assertEqual(response.status_code, 403)

    def test_buyer_sees_only_personal_bids(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            self.my_bids_url
        )

        self.assertEqual(response.status_code, 200)

        bids = response.context["bids"]

        self.assertIn(self.bid, bids)
        self.assertNotIn(self.other_bid, bids)

        self.assertContains(response, "Leading")

    def test_winning_buyer_can_access_contract_from_my_bids(self):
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
                kwargs={"pk": self.listing.pk}
            )
        )

        contract = ForwardContract.objects.get(
            listing=self.listing
        )

        self.client.force_login(self.buyer)

        response = self.client.get(
            self.my_bids_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "Won")

        self.assertContains(
            response,
            reverse(
                "contracts:contract_detail",
                kwargs={"pk": contract.pk}
            )
        )