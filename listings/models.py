from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class HarvestListing(models.Model):

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"
        CANCELLED = "CANCELLED", "Cancelled"

    cooperative = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="harvest_listings",
        limit_choices_to={"role": "COOPERATIVE"}
    )

    crop_name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    quantity_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    harvest_date = models.DateField()

    starting_bid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    auction_deadline = models.DateTimeField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    quantity_kg__gte=Decimal("0.01")
                ),
                name="listing_quantity_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    starting_bid__gte=Decimal("0.01")
                ),
                name="listing_starting_bid_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["OPEN", "CLOSED", "CANCELLED"]
                ),
                name="listing_valid_status"
            ),
            models.CheckConstraint(
                condition=~models.Q(crop_name=""),
                name="listing_crop_name_not_empty"
            ),
        ]

    @property
    def is_auction_active(self):
        return (
            self.status == self.Status.OPEN
            and self.auction_deadline is not None
            and timezone.now() < self.auction_deadline
            and self.harvest_date >= timezone.localdate()
        )

    @property
    def highest_bid(self):
        return self.bids.order_by(
            "-amount", "created_at", "pk"
        ).first()

    @property
    def can_finalize(self):
        return (
            self.status == self.Status.OPEN
            and self.auction_deadline is not None
            and timezone.now() >= self.auction_deadline
        )

    @property
    def winning_bid(self):
        if self.status != self.Status.CLOSED:
            return None

        return self.highest_bid

    def __str__(self):
        return self.crop_name

class Bid(models.Model):

    listing = models.ForeignKey(
        HarvestListing,
        on_delete=models.PROTECT,
        related_name="bids"
    )

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_bids",
        limit_choices_to={"role": "BUYER"}
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))]
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-amount", "created_at", "pk"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    amount__gte=Decimal("0.01")
                ),
                name="bid_amount_positive"
            ),
        ]

        indexes = [
            models.Index(
                fields=["listing", "-amount"],
                name="bid_listing_amount_idx"
            ),
        ]

    def __str__(self):
        return (
            f"{self.buyer.username} - "
            f"{self.listing.crop_name} - "
            f"PHP {self.amount}/kg"
        )

class HarvestDisruption(models.Model):

    class Reason(models.TextChoices):
        EXTREME_WEATHER = (
            "EXTREME_WEATHER",
            "Extreme weather"
        )
        PEST_INFESTATION = (
            "PEST_INFESTATION",
            "Pest infestation"
        )
        CROP_DISEASE = (
            "CROP_DISEASE",
            "Crop disease"
        )
        CROP_FAILURE = (
            "CROP_FAILURE",
            "Crop failure"
        )
        NATURAL_DISASTER = (
            "NATURAL_DISASTER",
            "Natural disaster"
        )
        OTHER = (
            "OTHER",
            "Other"
        )

    listing = models.OneToOneField(
        HarvestListing,
        on_delete=models.PROTECT,
        related_name="disruption"
    )

    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_disruptions",
        limit_choices_to={
            "role": "COOPERATIVE"
        }
    )

    reason = models.CharField(
        max_length=30,
        choices=Reason.choices
    )

    description = models.TextField(
        max_length=1000
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    reason__in=[
                        "EXTREME_WEATHER",
                        "PEST_INFESTATION",
                        "CROP_DISEASE",
                        "CROP_FAILURE",
                        "NATURAL_DISASTER",
                        "OTHER"
                    ]
                ),
                name="disruption_valid_reason"
            ),

            models.CheckConstraint(
                condition=~models.Q(
                    description=""
                ),
                name="disruption_description_not_empty"
            ),
        ]

    def __str__(self):
        return (
            f"{self.listing.crop_name} - "
            f"{self.get_reason_display()}"
        )