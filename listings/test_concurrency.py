from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import connections, close_old_connections
from django.test import (
    Client,
    TransactionTestCase,
    skipUnlessDBFeature,
)
from django.urls import reverse
from django.utils import timezone

from .models import HarvestListing, Bid, HarvestDisruption

from contracts.models import ForwardContract


User = get_user_model()


@skipUnlessDBFeature("has_select_for_update")
class ConcurrencyTests(TransactionTestCase):

    def setUp(self):
        self.cooperative = User.objects.create_user(
            username="concurrent_coop",
            email="concurrent_coop@example.com",
            password="TestPassword123!",
            role="COOPERATIVE",
        )

        self.buyer1 = User.objects.create_user(
            username="concurrent_buyer1",
            email="concurrent_buyer1@example.com",
            password="TestPassword123!",
            role="BUYER",
        )

        self.buyer2 = User.objects.create_user(
            username="concurrent_buyer2",
            email="concurrent_buyer2@example.com",
            password="TestPassword123!",
            role="BUYER",
        )

        self.listing = HarvestListing.objects.create(
            cooperative=self.cooperative,
            crop_name="Yellow Corn",
            description="Concurrency testing",
            quantity_kg=Decimal("100.00"),
            starting_bid=Decimal("50.00"),
            harvest_date=(
                timezone.localdate() + timedelta(days=10)
            ),
            auction_deadline=(
                timezone.now() + timedelta(days=1)
            ),
            status=HarvestListing.Status.OPEN,
        )

        self.bid_url = reverse(
            "listings:listing_bid",
            kwargs={"pk": self.listing.pk},
        )

        self.update_url = reverse(
            "listings:listing_update",
            kwargs={"pk": self.listing.pk},
        )

        self.delete_url = reverse(
            "listings:listing_delete",
            kwargs={"pk": self.listing.pk},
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

    def run_concurrently(self, *requests):
        barrier = Barrier(len(requests))

        clients = []

        for user, url, data in requests:
            client = Client()
            client.force_login(user)
            clients.append((client, url, data))

        def worker(client, url, data):
            close_old_connections()

            try:
                with connections["default"].cursor() as cursor:
                    cursor.execute(
                        "SET lock_timeout = '15s'"
                    )
                    cursor.execute(
                        "SET statement_timeout = '30s'"
                    )

                barrier.wait(timeout=30)

                response = client.post(url, data)

                return response.status_code

            finally:
                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=len(requests)
        ) as executor:

            futures = [
                executor.submit(worker, client, url, data)
                for client, url, data in clients
            ]

            return [
                future.result(timeout=60)
                for future in futures
            ]
        
    # TEST 1: SIMULTANEOUS IDENTICAL BIDS
    def test_simultaneous_identical_bids(self):
        responses = self.run_concurrently(
            (
                self.buyer1,
                self.bid_url,
                {"amount": "75.00"},
            ),
            (
                self.buyer2,
                self.bid_url,
                {"amount": "75.00"},
            ),
        )

        self.assertEqual(responses, [302, 302])

        bids = Bid.objects.filter(
            listing=self.listing
        )

        self.assertEqual(bids.count(), 1)

        self.assertEqual(
            bids.first().amount,
            Decimal("75.00"),
        )

    # TEST 2: SIMULTANEOUS DIFFERENT BIDS
    def test_simultaneous_different_bids(self):
        responses = self.run_concurrently(
            (
                self.buyer1,
                self.bid_url,
                {"amount": "75.00"},
            ),
            (
                self.buyer2,
                self.bid_url,
                {"amount": "100.00"},
            ),
        )

        self.assertEqual(responses, [302, 302])

        bids = Bid.objects.filter(
            listing=self.listing
        )

        self.assertIn(bids.count(), [1, 2])

        self.assertEqual(
            self.listing.highest_bid.amount,
            Decimal("100.00"),
        )

        self.assertEqual(
            self.listing.highest_bid.buyer_id,
            self.buyer2.pk,
        )

        amounts = list(
            bids.order_by("created_at", "pk")
            .values_list("amount", flat=True)
        )

        self.assertIn(
            amounts,
            [
                [Decimal("100.00")],
                [
                    Decimal("75.00"),
                    Decimal("100.00"),
                ],
            ],
        )

    # TEST 3: BID VS LISTING EDIT
    def test_concurrent_bid_and_listing_edit(self):
        responses = self.run_concurrently(
            (
                self.buyer1,
                self.bid_url,
                {"amount": "55.00"},
            ),
            (
                self.cooperative,
                self.update_url,
                self.listing_data,
            ),
        )

        self.assertEqual(responses, [302, 302])

        self.listing.refresh_from_db()

        bids = Bid.objects.filter(
            listing=self.listing
        )

        if bids.exists():
            # Bid succeeded first.
            # Editing must have been rejected.

            self.assertEqual(bids.count(), 1)

            self.assertEqual(
                self.listing.crop_name,
                "Yellow Corn",
            )

            self.assertEqual(
                self.listing.starting_bid,
                Decimal("50.00"),
            )

            self.assertEqual(
                self.listing.quantity_kg,
                Decimal("100.00"),
            )

            self.assertEqual(
                bids.first().amount,
                Decimal("55.00"),
            )

        else:
            # Editing succeeded first.
            # The bid is below the new starting price.

            self.assertEqual(
                self.listing.crop_name,
                "Updated Corn",
            )

            self.assertEqual(
                self.listing.starting_bid,
                Decimal("60.00"),
            )

            self.assertEqual(
                self.listing.quantity_kg,
                Decimal("200.00"),
            )

    # TEST 4: BID VS LISTING DELETION
    def test_concurrent_bid_and_listing_deletion(self):
        bid_response, delete_response = (
            self.run_concurrently(
                (
                    self.buyer1,
                    self.bid_url,
                    {"amount": "75.00"},
                ),
                (
                    self.cooperative,
                    self.delete_url,
                    {},
                ),
            )
        )

        self.assertEqual(delete_response, 302)

        listing_exists = (
            HarvestListing.objects.filter(
                pk=self.listing.pk
            ).exists()
        )

        bids = Bid.objects.filter(
            listing_id=self.listing.pk
        )

        if listing_exists:
            # Bid succeeded first.
            # Deletion must have been rejected.

            self.assertEqual(bid_response, 302)
            self.assertEqual(bids.count(), 1)

            self.assertEqual(
                bids.first().amount,
                Decimal("75.00"),
            )

        else:
            # Deletion succeeded first.
            # Bid submission must return 404.

            self.assertEqual(bid_response, 404)
            self.assertEqual(bids.count(), 0)

    def test_simultaneous_auction_finalization(self):
        Bid.objects.create(
            listing=self.listing,
            buyer=self.buyer1,
            amount=Decimal("75.00"),
        )

        winning_bid = Bid.objects.create(
            listing=self.listing,
            buyer=self.buyer2,
            amount=Decimal("100.00"),
        )

        # Expire the auction.
        self.listing.auction_deadline = (
            timezone.now() - timedelta(minutes=1)
        )

        self.listing.save(
            update_fields=["auction_deadline"]
        )

        finalize_url = reverse(
            "listings:listing_finalize",
            kwargs={"pk": self.listing.pk},
        )

        responses = self.run_concurrently(
            (
                self.cooperative,
                finalize_url,
                {},
            ),
            (
                self.cooperative,
                finalize_url,
                {},
            ),
        )

        self.assertEqual(responses, [302, 302])

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CLOSED,
        )

        contracts = ForwardContract.objects.filter(
            listing=self.listing
        )

        # Only one contract must exist.
        self.assertEqual(contracts.count(), 1)

        contract = contracts.get()

        self.assertEqual(
            contract.winning_bid_id,
            winning_bid.pk,
        )

        self.assertEqual(
            contract.buyer_id,
            self.buyer2.pk,
        )

        self.assertEqual(
            contract.cooperative_id,
            self.cooperative.pk,
        )

        self.assertEqual(
            contract.status,
            ForwardContract.Status.PENDING,
        )

        self.assertEqual(
            contract.price_per_kg,
            Decimal("100.00"),
        )

        self.assertEqual(
            contract.quantity_kg,
            Decimal("100.00"),
        )

        self.assertEqual(
            contract.total_value,
            Decimal("10000.00"),
        )

        # Both original bids must remain intact.
        self.assertEqual(
            Bid.objects.filter(
                listing=self.listing
            ).count(),
            2,
        )

    # TEST 6: BID VS HARVEST DISRUPTION
    def test_concurrent_bid_and_disruption(self):
        disruption_url = reverse(
            "listings:listing_disruption",
            kwargs={"pk": self.listing.pk},
        )

        responses = self.run_concurrently(
            (
                self.buyer1,
                self.bid_url,
                {"amount": "75.00"},
            ),
            (
                self.cooperative,
                disruption_url,
                {
                    "reason": "PEST_INFESTATION",
                    "description": "Severe crop damage.",
                },
            ),
        )

        self.assertEqual(responses, [302, 302])

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED,
        )

        disruption = HarvestDisruption.objects.get(
            listing=self.listing
        )

        self.assertEqual(
            disruption.reported_by_id,
            self.cooperative.pk,
        )

        bids = Bid.objects.filter(
            listing=self.listing
        )

        # A bid may succeed before cancellation,
        # but not after cancellation.

        self.assertIn(bids.count(), [0, 1])

        if bids.exists():
            bid = bids.get()

            self.assertEqual(
                bid.amount,
                Decimal("75.00"),
            )

            self.assertLessEqual(
                bid.created_at,
                disruption.created_at,
            )

        self.assertFalse(
            ForwardContract.objects.filter(
                listing=self.listing
            ).exists()
        )

        # Verify that subsequent bids are rejected.

        client = Client()
        client.force_login(self.buyer2)

        original_count = bids.count()

        response = client.post(
            self.bid_url,
            {"amount": "150.00"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(bids.count(), original_count)

    # TEST 7: FINALIZATION VS DISRUPTION
    def test_concurrent_finalization_and_disruption(self):
        winning_bid = Bid.objects.create(
            listing=self.listing,
            buyer=self.buyer1,
            amount=Decimal("100.00"),
        )

        self.listing.auction_deadline = (
            timezone.now() - timedelta(minutes=1)
        )

        self.listing.save(
            update_fields=["auction_deadline"]
        )

        finalize_url = reverse(
            "listings:listing_finalize",
            kwargs={"pk": self.listing.pk},
        )

        disruption_url = reverse(
            "listings:listing_disruption",
            kwargs={"pk": self.listing.pk},
        )

        responses = self.run_concurrently(
            (
                self.cooperative,
                finalize_url,
                {},
            ),
            (
                self.cooperative,
                disruption_url,
                {
                    "reason": "CROP_FAILURE",
                    "description": "Harvest unavailable.",
                },
            ),
        )

        self.assertEqual(responses, [302, 302])

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED,
        )

        disruption = HarvestDisruption.objects.get(
            listing=self.listing
        )

        self.assertEqual(
            disruption.reason,
            "CROP_FAILURE",
        )

        contracts = ForwardContract.objects.filter(
            listing=self.listing
        )

        self.assertIn(contracts.count(), [0, 1])

        if contracts.exists():
            # Finalization succeeded first.
            # The generated contract must be cancelled.

            contract = contracts.get()

            self.assertEqual(
                contract.status,
                ForwardContract.Status.CANCELLED,
            )

            self.assertEqual(
                contract.winning_bid_id,
                winning_bid.pk,
            )

            self.assertEqual(
                contract.price_per_kg,
                Decimal("100.00"),
            )

            self.assertIsNone(contract.fulfilled_at)

            self.assertLessEqual(
                contract.created_at,
                disruption.created_at,
            )

        # Original bid must remain intact.

        self.assertTrue(
            Bid.objects.filter(
                pk=winning_bid.pk
            ).exists()
        )

    # TEST 8: FULFILLMENT VS DISRUPTION
    def test_concurrent_fulfillment_and_disruption(self):
        winning_bid = Bid.objects.create(
            listing=self.listing,
            buyer=self.buyer1,
            amount=Decimal("100.00"),
        )

        self.listing.auction_deadline = (
            timezone.now() - timedelta(minutes=1)
        )

        self.listing.harvest_date = timezone.localdate()

        self.listing.status = HarvestListing.Status.CLOSED

        self.listing.save(
            update_fields=[
                "auction_deadline",
                "harvest_date",
                "status",
            ]
        )

        contract = ForwardContract.objects.create(
            listing=self.listing,
            winning_bid=winning_bid,
            cooperative=self.cooperative,
            buyer=self.buyer1,
            crop_name=self.listing.crop_name,
            quantity_kg=self.listing.quantity_kg,
            price_per_kg=winning_bid.amount,
            harvest_date=self.listing.harvest_date,
            status=ForwardContract.Status.PENDING,
        )

        fulfill_url = reverse(
            "contracts:contract_fulfill",
            kwargs={"pk": contract.pk},
        )

        disruption_url = reverse(
            "listings:listing_disruption",
            kwargs={"pk": self.listing.pk},
        )

        responses = self.run_concurrently(
            (
                self.cooperative,
                fulfill_url,
                {},
            ),
            (
                self.cooperative,
                disruption_url,
                {
                    "reason": "EXTREME_WEATHER",
                    "description": "Harvest destroyed.",
                },
            ),
        )

        self.assertEqual(responses, [302, 302])

        self.listing.refresh_from_db()
        contract.refresh_from_db()

        disruptions = HarvestDisruption.objects.filter(
            listing=self.listing
        )

        self.assertIn(
            contract.status,
            [
                ForwardContract.Status.FULFILLED,
                ForwardContract.Status.CANCELLED,
            ],
        )

        if contract.status == ForwardContract.Status.FULFILLED:
            # Fulfillment succeeded first.
            # Disruption must have been rejected.

            self.assertEqual(
                self.listing.status,
                HarvestListing.Status.CLOSED,
            )

            self.assertIsNotNone(
                contract.fulfilled_at
            )

            self.assertEqual(
                disruptions.count(),
                0,
            )

        else:
            # Disruption succeeded first.
            # Fulfillment must have been rejected.

            self.assertEqual(
                self.listing.status,
                HarvestListing.Status.CANCELLED,
            )

            self.assertIsNone(
                contract.fulfilled_at
            )

            self.assertEqual(
                disruptions.count(),
                1,
            )

        self.assertEqual(
            contract.winning_bid_id,
            winning_bid.pk,
        )

        self.assertEqual(
            contract.total_value,
            Decimal("10000.00"),
        )

    # TEST 9: SIMULTANEOUS DISRUPTION REPORTS
    def test_simultaneous_disruption_reports(self):
        disruption_url = reverse(
            "listings:listing_disruption",
            kwargs={"pk": self.listing.pk},
        )

        responses = self.run_concurrently(
            (
                self.cooperative,
                disruption_url,
                {
                    "reason": "PEST_INFESTATION",
                    "description": "First disruption report.",
                },
            ),
            (
                self.cooperative,
                disruption_url,
                {
                    "reason": "CROP_DISEASE",
                    "description": "Second disruption report.",
                },
            ),
        )

        self.assertEqual(responses, [302, 302])

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            HarvestListing.Status.CANCELLED,
        )

        disruptions = HarvestDisruption.objects.filter(
            listing=self.listing
        )

        self.assertEqual(disruptions.count(), 1)

        disruption = disruptions.get()

        self.assertEqual(
            disruption.reported_by_id,
            self.cooperative.pk,
        )

        self.assertIn(
            (disruption.reason, disruption.description),
            [
                (
                    "PEST_INFESTATION",
                    "First disruption report.",
                ),
                (
                    "CROP_DISEASE",
                    "Second disruption report.",
                ),
            ],
        )

        self.assertFalse(
            ForwardContract.objects.filter(
                listing=self.listing
            ).exists()
        )