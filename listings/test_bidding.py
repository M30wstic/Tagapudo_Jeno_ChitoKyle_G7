from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from .models import HarvestListing, Bid
from .forms import HarvestListingForm


User = get_user_model()


class BiddingTests(TestCase):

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
            description="Auction testing",
            quantity_kg=Decimal("100.00"),
            starting_bid=Decimal("50.00"),
            harvest_date=timezone.localdate() + timedelta(days=10),
            auction_deadline=timezone.now() + timedelta(days=1),
            status=HarvestListing.Status.OPEN
        )

        self.bid_url = reverse(
            "listings:listing_bid",
            kwargs={"pk": self.listing.pk}
        )

        self.finalize_url = reverse(
            "listings:listing_finalize",
            kwargs={"pk": self.listing.pk}
        )

        self.update_url = reverse(
            "listings:listing_update",
            kwargs={"pk": self.listing.pk}
        )

        self.delete_url = reverse(
            "listings:listing_delete",
            kwargs={"pk": self.listing.pk}
        )

        self.listing_data = {
            "crop_name": "Updated Corn",
            "description": "Updated description",
            "quantity_kg": "200.00",
            "starting_bid": "60.00",
            "harvest_date": (
                timezone.localdate() + timedelta(days=10)
            ).isoformat(),
            "auction_deadline": (
                timezone.localtime() + timedelta(days=1)
            ).strftime("%Y-%m-%dT%H:%M"),
        }

    # ==========================================
    # HELPER METHODS
    # ==========================================

    def submit_bid(self, amount, buyer=None):
        self.client.force_login(buyer or self.buyer)

        return self.client.post(
            self.bid_url,
            {"amount": amount}
        )

    def expire_auction(self):
        self.listing.auction_deadline = (
            timezone.now() - timedelta(minutes=1)
        )

        self.listing.save(
            update_fields=["auction_deadline"]
        )

    def create_bid(self, amount="50.00", buyer=None):
        return Bid.objects.create(
            listing=self.listing,
            buyer=buyer or self.buyer,
            amount=Decimal(amount)
        )

    def finalize_auction(self):
        self.client.force_login(self.cooperative)
        return self.client.post(self.finalize_url)

    # ==========================================
    # SECURITY TESTS (12)
    # ==========================================

    def test_unauthenticated_buyer_cannot_bid(self):
        response = self.client.post(
            self.bid_url,
            {"amount": "50.00"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
        self.assertEqual(Bid.objects.count(), 0)

    def test_cooperative_cannot_submit_bid(self):
        self.client.force_login(self.cooperative)

        response = self.client.post(
            self.bid_url,
            {"amount": "50.00"}
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Bid.objects.count(), 0)

    def test_bid_get_request_rejected(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.bid_url)

        self.assertEqual(response.status_code, 405)
        self.assertEqual(Bid.objects.count(), 0)

    def test_bid_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.buyer)

        response = client.post(
            self.bid_url,
            {"amount": "50.00"}
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Bid.objects.count(), 0)

    def test_bidder_identity_manipulation_prevented(self):
        self.client.force_login(self.buyer)

        response = self.client.post(
            self.bid_url,
            {
                "amount": "50.00",
                "buyer": self.other_buyer.pk,
                "buyer_id": self.other_buyer.pk,
            }
        )

        self.assertEqual(response.status_code, 302)

        bid = Bid.objects.get()
        self.assertEqual(bid.buyer, self.buyer)

    def test_buyer_cannot_finalize_auction(self):
        self.expire_auction()
        self.client.force_login(self.buyer)

        response = self.client.post(self.finalize_url)

        self.assertEqual(response.status_code, 403)

        self.listing.refresh_from_db()
        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

    def test_other_cooperative_cannot_finalize(self):
        self.expire_auction()
        self.client.force_login(self.other_cooperative)

        response = self.client.post(self.finalize_url)

        self.assertEqual(response.status_code, 404)

        self.listing.refresh_from_db()
        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

    def test_finalization_requires_csrf_token(self):
        self.expire_auction()

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.cooperative)

        response = client.post(self.finalize_url)

        self.assertEqual(response.status_code, 403)

        self.listing.refresh_from_db()
        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

    def test_finalization_get_request_rejected(self):
        self.expire_auction()
        self.client.force_login(self.cooperative)

        response = self.client.get(self.finalize_url)

        self.assertEqual(response.status_code, 405)

        self.listing.refresh_from_db()
        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

    def test_listing_with_bids_cannot_be_updated(self):
        self.create_bid()
        self.client.force_login(self.cooperative)

        response = self.client.post(
            self.update_url,
            self.listing_data
        )

        self.assertEqual(response.status_code, 302)

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.crop_name,
            "Yellow Corn"
        )

        self.assertEqual(
            self.listing.starting_bid,
            Decimal("50.00")
        )

        self.assertEqual(
            self.listing.quantity_kg,
            Decimal("100.00")
        )

    def test_listing_with_bids_cannot_be_deleted(self):
        self.create_bid()
        self.client.force_login(self.cooperative)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

        self.assertEqual(Bid.objects.count(), 1)

    def test_superuser_cannot_submit_bid(self):
        admin = User.objects.create_superuser(
            username="auctionadmin",
            email="admin@example.com",
            password="TestPassword123!",
            role="BUYER"
        )

        self.client.force_login(admin)

        response = self.client.post(
            self.bid_url,
            {"amount": "50.00"}
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Bid.objects.count(), 0)

    # ==========================================
    # BIDDING VALIDATION TESTS (15)
    # ==========================================

    def test_first_bid_equals_starting_bid(self):
        response = self.submit_bid("50.00")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Bid.objects.count(), 1)

        self.assertEqual(
            Bid.objects.get().amount,
            Decimal("50.00")
        )

    def test_first_bid_exceeds_starting_bid(self):
        self.submit_bid("60.00")

        self.assertEqual(Bid.objects.count(), 1)

        self.assertEqual(
            Bid.objects.get().amount,
            Decimal("60.00")
        )

    def test_first_bid_below_starting_bid_rejected(self):
        self.submit_bid("49.00")

        self.assertEqual(Bid.objects.count(), 0)

    def test_higher_bid_accepted(self):
        self.create_bid("50.00")

        self.submit_bid("75.00", self.other_buyer)

        self.assertEqual(Bid.objects.count(), 2)

        self.assertEqual(
            self.listing.highest_bid.amount,
            Decimal("75.00")
        )

    def test_equal_highest_bid_rejected(self):
        self.create_bid("75.00")

        self.submit_bid("75.00", self.other_buyer)

        self.assertEqual(Bid.objects.count(), 1)

    def test_lower_bid_rejected(self):
        self.create_bid("75.00")

        self.submit_bid("60.00", self.other_buyer)

        self.assertEqual(Bid.objects.count(), 1)

    def test_zero_bid_rejected(self):
        self.submit_bid("0")

        self.assertEqual(Bid.objects.count(), 0)

    def test_negative_bid_rejected(self):
        self.submit_bid("-10.00")

        self.assertEqual(Bid.objects.count(), 0)

    def test_empty_bid_rejected(self):
        self.submit_bid("")

        self.assertEqual(Bid.objects.count(), 0)

    def test_decimal_bid_accepted(self):
        self.submit_bid("50.50")

        self.assertEqual(Bid.objects.count(), 1)

        self.assertEqual(
            Bid.objects.get().amount,
            Decimal("50.50")
        )

    def test_expired_auction_rejects_bid(self):
        self.expire_auction()

        self.submit_bid("75.00")

        self.assertEqual(Bid.objects.count(), 0)

    def test_closed_auction_rejects_bid(self):
        self.listing.status = HarvestListing.Status.CLOSED
        self.listing.save(update_fields=["status"])

        self.submit_bid("75.00")

        self.assertEqual(Bid.objects.count(), 0)

    def test_cancelled_auction_rejects_bid(self):
        self.listing.status = HarvestListing.Status.CANCELLED
        self.listing.save(update_fields=["status"])

        self.submit_bid("75.00")

        self.assertEqual(Bid.objects.count(), 0)

    def test_listing_without_deadline_rejects_bid(self):
        self.listing.auction_deadline = None
        self.listing.save(update_fields=["auction_deadline"])

        self.submit_bid("75.00")

        self.assertEqual(Bid.objects.count(), 0)

    def test_past_harvest_listing_rejects_bid(self):
        self.listing.harvest_date = (
            timezone.localdate() - timedelta(days=1)
        )

        self.listing.save(update_fields=["harvest_date"])

        self.submit_bid("75.00")

        self.assertEqual(Bid.objects.count(), 0)

    # ==========================================
    # AUCTION FINALIZATION TESTS (8)
    # ==========================================

    def test_active_auction_cannot_be_finalized(self):
        self.finalize_auction()

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

    def test_expired_auction_can_be_finalized(self):
        self.create_bid("75.00")
        self.expire_auction()

        response = self.finalize_auction()

        self.assertEqual(response.status_code, 302)

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED
        )

    def test_highest_bidder_becomes_winner(self):
        self.create_bid("50.00", self.buyer)

        highest = self.create_bid(
            "75.00",
            self.other_buyer
        )

        self.expire_auction()
        self.finalize_auction()

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.winning_bid,
            highest
        )

        self.assertEqual(
            self.listing.winning_bid.buyer,
            self.other_buyer
        )

    def test_auction_without_bids_can_be_closed(self):
        self.expire_auction()
        self.finalize_auction()

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED
        )

        self.assertIsNone(self.listing.winning_bid)

    def test_auction_cannot_be_finalized_twice(self):
        self.create_bid("75.00")
        self.expire_auction()

        self.finalize_auction()
        self.listing.refresh_from_db()

        original_updated_at = self.listing.updated_at

        self.finalize_auction()
        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED
        )

        self.assertEqual(
            self.listing.updated_at,
            original_updated_at
        )

        self.assertEqual(Bid.objects.count(), 1)

    def test_cancelled_auction_cannot_be_finalized(self):
        self.expire_auction()

        self.listing.status = HarvestListing.Status.CANCELLED
        self.listing.save(update_fields=["status"])

        self.finalize_auction()
        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED
        )

    def test_auction_without_deadline_cannot_be_finalized(self):
        self.listing.auction_deadline = None
        self.listing.save(update_fields=["auction_deadline"])

        self.finalize_auction()
        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN
        )

    def test_finalized_listing_excluded_from_marketplace(self):
        self.expire_auction()
        self.finalize_auction()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace")
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            self.listing,
            response.context["listings"]
        )

    # ==========================================
    # AUCTION DEADLINE VALIDATION TESTS (4)
    # ==========================================

    def test_valid_auction_deadline(self):
        form = HarvestListingForm(
            data=self.listing_data
        )

        self.assertTrue(
            form.is_valid(),
            form.errors.as_json()
        )

    def test_past_auction_deadline_rejected(self):
        data = self.listing_data.copy()

        data["auction_deadline"] = (
            timezone.localtime() - timedelta(days=1)
        ).strftime("%Y-%m-%dT%H:%M")

        form = HarvestListingForm(data=data)

        self.assertFalse(form.is_valid())
        self.assertIn("auction_deadline", form.errors)

    def test_deadline_after_harvest_rejected(self):
        data = self.listing_data.copy()

        data["auction_deadline"] = (
            timezone.localtime() + timedelta(days=15)
        ).strftime("%Y-%m-%dT%H:%M")

        form = HarvestListingForm(data=data)

        self.assertFalse(form.is_valid())
        self.assertIn("auction_deadline", form.errors)

    def test_missing_auction_deadline_rejected(self):
        data = self.listing_data.copy()

        data.pop("auction_deadline")

        form = HarvestListingForm(data=data)

        self.assertFalse(form.is_valid())
        self.assertIn("auction_deadline", form.errors)