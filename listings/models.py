from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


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

    def __str__(self):
        return self.crop_name