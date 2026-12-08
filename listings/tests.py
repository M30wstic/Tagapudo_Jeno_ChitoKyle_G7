from datetime import timedelta

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from decimal import Decimal
from django.db import IntegrityError, transaction

from accounts.models import CustomUser
from .models import HarvestListing


class HarvestListingTests(TestCase):

    def setUp(self):
        self.cooperative = CustomUser.objects.create_user(
            username="coop1",
            email="coop1@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.COOPERATIVE,
            organization="Cebu Farmers Cooperative",
        )

        self.other_cooperative = CustomUser.objects.create_user(
            username="coop2",
            email="coop2@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.COOPERATIVE,
        )

        self.buyer = CustomUser.objects.create_user(
            username="buyer1",
            email="buyer1@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.BUYER,
        )

        self.listing = HarvestListing.objects.create(
            cooperative=self.cooperative,
            crop_name="Corn",
            description="Fresh yellow corn",
            quantity_kg=100,
            starting_bid=2500,
            harvest_date=timezone.localdate() + timedelta(days=10),
            status=HarvestListing.Status.OPEN,
        )

        self.listing_data = {
            "crop_name": "Rice",
            "description": "Freshly harvested rice",
            "quantity_kg": "200.00",
            "starting_bid": "5000.00",
            "harvest_date": (
                timezone.localdate() + timedelta(days=15)
            ).isoformat(),
            "auction_deadline": (
                timezone.localtime() + timedelta(days=5)
            ).strftime("%Y-%m-%dT%H:%M"),
        }

    # Authentication and role restrictions

    def test_listing_requires_login(self):
        response = self.client.get(
            reverse("listings:listing_list")
        )

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('listings:listing_list')}",
        )

    def test_buyer_cannot_create_listing(self):
        self.client.force_login(self.buyer)

        response = self.client.post(
            reverse("listings:listing_create"),
            self.listing_data,
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(HarvestListing.objects.count(), 1)

    def test_cooperative_cannot_access_marketplace(self):
        self.client.force_login(self.cooperative)

        response = self.client.get(
            reverse("listings:marketplace")
        )

        self.assertEqual(response.status_code, 403)

    # Listing creation and validation

    def test_valid_listing_creation(self):
        self.client.force_login(self.cooperative)

        response = self.client.post(
            reverse("listings:listing_create"),
            self.listing_data,
        )

        self.assertRedirects(
            response,
            reverse("listings:listing_list"),
        )

        listing = HarvestListing.objects.get(crop_name="Rice")

        self.assertEqual(listing.cooperative, self.cooperative)
        self.assertEqual(listing.quantity_kg, 200)
        self.assertEqual(listing.status, HarvestListing.Status.OPEN)

    def test_negative_quantity_rejected(self):
        self.client.force_login(self.cooperative)

        data = self.listing_data.copy()
        data["quantity_kg"] = "-10"

        response = self.client.post(
            reverse("listings:listing_create"), data
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("quantity_kg", response.context["form"].errors)
        self.assertEqual(HarvestListing.objects.count(), 1)

    def test_zero_quantity_rejected(self):
        self.client.force_login(self.cooperative)

        data = self.listing_data.copy()
        data["quantity_kg"] = "0"

        response = self.client.post(
            reverse("listings:listing_create"), data
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("quantity_kg", response.context["form"].errors)
        self.assertEqual(HarvestListing.objects.count(), 1)

    def test_negative_starting_bid_rejected(self):
        self.client.force_login(self.cooperative)

        data = self.listing_data.copy()
        data["starting_bid"] = "-500"

        response = self.client.post(
            reverse("listings:listing_create"), data
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("starting_bid", response.context["form"].errors)
        self.assertEqual(HarvestListing.objects.count(), 1)

    def test_past_harvest_date_rejected(self):
        self.client.force_login(self.cooperative)

        data = self.listing_data.copy()
        data["harvest_date"] = (
            timezone.localdate() - timedelta(days=1)
        ).isoformat()

        response = self.client.post(
            reverse("listings:listing_create"), data
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("harvest_date", response.context["form"].errors)
        self.assertEqual(HarvestListing.objects.count(), 1)

    def test_empty_crop_name_rejected(self):
        self.client.force_login(self.cooperative)

        data = self.listing_data.copy()
        data["crop_name"] = ""

        response = self.client.post(
            reverse("listings:listing_create"), data
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("crop_name", response.context["form"].errors)
        self.assertEqual(HarvestListing.objects.count(), 1)

    # Listing ownership and retrieval

    def test_cooperative_only_sees_own_listings(self):
        self.client.force_login(self.other_cooperative)

        response = self.client.get(
            reverse("listings:listing_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(
            self.listing,
            response.context["listings"],
        )

    def test_listing_owner_manipulation_prevented(self):
        self.client.force_login(self.cooperative)

        data = self.listing_data.copy()
        data["cooperative"] = self.other_cooperative.pk

        response = self.client.post(
            reverse("listings:listing_create"), data
        )

        self.assertRedirects(
            response,
            reverse("listings:listing_list"),
        )

        listing = HarvestListing.objects.get(crop_name="Rice")

        self.assertEqual(listing.cooperative, self.cooperative)

    # Listing updates

    def test_valid_listing_update(self):
        self.client.force_login(self.cooperative)

        response = self.client.post(
            reverse(
                "listings:listing_update",
                args=[self.listing.pk],
            ),
            self.listing_data,
        )

        self.assertRedirects(
            response,
            reverse("listings:listing_list"),
        )

        self.listing.refresh_from_db()

        self.assertEqual(self.listing.crop_name, "Rice")
        self.assertEqual(self.listing.quantity_kg, 200)

    def test_other_cooperative_cannot_update_listing(self):
        self.client.force_login(self.other_cooperative)

        response = self.client.post(
            reverse(
                "listings:listing_update",
                args=[self.listing.pk],
            ),
            self.listing_data,
        )

        self.assertEqual(response.status_code, 404)

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.crop_name, "Corn")

    def test_closed_listing_cannot_be_updated(self):
        self.listing.status = HarvestListing.Status.CLOSED
        self.listing.save()

        self.client.force_login(self.cooperative)

        response = self.client.post(
            reverse(
                "listings:listing_update",
                args=[self.listing.pk],
            ),
            self.listing_data,
        )

        self.assertEqual(response.status_code, 404)

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.crop_name, "Corn")

    # Listing deletion

    def test_valid_listing_deletion(self):
        self.client.force_login(self.cooperative)

        response = self.client.post(
            reverse(
                "listings:listing_delete",
                args=[self.listing.pk],
            )
        )

        self.assertRedirects(
            response,
            reverse("listings:listing_list"),
        )

        self.assertFalse(
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

    def test_get_request_does_not_delete_listing(self):
        self.client.force_login(self.cooperative)

        response = self.client.get(
            reverse(
                "listings:listing_delete",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

    def test_other_cooperative_cannot_delete_listing(self):
        self.client.force_login(self.other_cooperative)

        response = self.client.post(
            reverse(
                "listings:listing_delete",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

        self.assertTrue(
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

    def test_closed_listing_cannot_be_deleted(self):
        self.listing.status = HarvestListing.Status.CLOSED
        self.listing.save()

        self.client.force_login(self.cooperative)

        response = self.client.post(
            reverse(
                "listings:listing_delete",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

        self.assertTrue(
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

    # Buyer marketplace

    def test_buyer_can_view_marketplace(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace")
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.listing,
            response.context["listings"],
        )

    def test_marketplace_search_matching_crop(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace"),
            {"q": "corn"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.listing,
            response.context["listings"],
        )

    def test_marketplace_search_no_match(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace"),
            {"q": "nonexistentcrop"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["listings"].count(), 0
        )

    def test_marketplace_excludes_closed_listing(self):
        self.listing.status = HarvestListing.Status.CLOSED
        self.listing.save()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace")
        )

        self.assertNotIn(
            self.listing,
            response.context["listings"],
        )

    def test_marketplace_excludes_cancelled_listing(self):
        self.listing.status = HarvestListing.Status.CANCELLED
        self.listing.save()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace")
        )

        self.assertNotIn(
            self.listing,
            response.context["listings"],
        )

    def test_marketplace_excludes_past_harvest(self):
        self.listing.harvest_date = (
            timezone.localdate() - timedelta(days=1)
        )
        self.listing.save()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:marketplace")
        )

        self.assertNotIn(
            self.listing,
            response.context["listings"],
        )

    # Listing details and invalid IDs

    def test_buyer_can_view_listing_details(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse(
                "listings:listing_detail",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["listing"],
            self.listing,
        )

    def test_closed_listing_details_unavailable(self):
        self.listing.status = HarvestListing.Status.CLOSED
        self.listing.save()

        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse(
                "listings:listing_detail",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_nonexistent_listing_returns_404(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse(
                "listings:listing_detail",
                args=[999999],
            )
        )

        self.assertEqual(response.status_code, 404)

# Security and HTTP method restrictions

    def test_listing_creation_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.cooperative)

        response = client.post(
            reverse("listings:listing_create"),
            self.listing_data,
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(HarvestListing.objects.count(), 1)

    def test_listing_update_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.cooperative)

        response = client.post(
            reverse(
                "listings:listing_update",
                args=[self.listing.pk],
            ),
            self.listing_data,
        )

        self.assertEqual(response.status_code, 403)

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.crop_name, "Corn")

    def test_listing_deletion_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.cooperative)

        response = client.post(
            reverse(
                "listings:listing_delete",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

    def test_listing_put_rejected(self):
        self.client.force_login(self.cooperative)

        response = self.client.put(
            reverse(
                "listings:listing_update",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 405)

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.crop_name, "Corn")

    def test_listing_patch_rejected(self):
        self.client.force_login(self.cooperative)

        response = self.client.patch(
            reverse(
                "listings:listing_update",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 405)

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.crop_name, "Corn")

    def test_listing_http_delete_rejected(self):
        self.client.force_login(self.cooperative)

        response = self.client.delete(
            reverse(
                "listings:listing_delete",
                args=[self.listing.pk],
            )
        )

        self.assertEqual(response.status_code, 405)

        self.assertTrue(
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

# Database constraint enforcement

    def test_database_rejects_negative_quantity(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                HarvestListing.objects.filter(
                    pk=self.listing.pk
                ).update(quantity_kg=Decimal("-1.00"))

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.quantity_kg,
            Decimal("100.00"),
        )

    def test_database_rejects_zero_quantity(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                HarvestListing.objects.filter(
                    pk=self.listing.pk
                ).update(quantity_kg=Decimal("0.00"))

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.quantity_kg,
            Decimal("100.00"),
        )

    def test_database_rejects_negative_starting_bid(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                HarvestListing.objects.filter(
                    pk=self.listing.pk
                ).update(starting_bid=Decimal("-1.00"))

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.starting_bid,
            Decimal("2500.00"),
        )

    def test_database_rejects_zero_starting_bid(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                HarvestListing.objects.filter(
                    pk=self.listing.pk
                ).update(starting_bid=Decimal("0.00"))

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.starting_bid,
            Decimal("2500.00"),
        )

    def test_database_rejects_invalid_status(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                HarvestListing.objects.filter(
                    pk=self.listing.pk
                ).update(status="INVALID")

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.OPEN,
        )

    def test_database_rejects_empty_crop_name(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                HarvestListing.objects.filter(
                    pk=self.listing.pk
                ).update(crop_name="")

        self.listing.refresh_from_db()

        self.assertEqual(self.listing.crop_name, "Corn")