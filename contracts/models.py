from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class ForwardContract(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Fulfillment"
        FULFILLED = "FULFILLED", "Fulfilled"
        CANCELLED = "CANCELLED", "Cancelled"

    listing = models.OneToOneField(
        "listings.HarvestListing",
        on_delete=models.PROTECT,
        related_name="forward_contract"
    )

    winning_bid = models.OneToOneField(
        "listings.Bid",
        on_delete=models.PROTECT,
        related_name="forward_contract"
    )

    cooperative = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="seller_contracts",
        limit_choices_to={"role": "COOPERATIVE"}
    )

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="buyer_contracts",
        limit_choices_to={"role": "BUYER"}
    )

    crop_name = models.CharField(max_length=100)

    quantity_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ]
    )

    price_per_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ]
    )

    harvest_date = models.DateField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    fulfilled_at = models.DateTimeField(
        null=True,
        blank=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    quantity_kg__gte=Decimal("0.01")
                ),
                name="contract_quantity_positive"
            ),

            models.CheckConstraint(
                condition=models.Q(
                    price_per_kg__gte=Decimal("0.01")
                ),
                name="contract_price_positive"
            ),

            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "PENDING",
                        "FULFILLED",
                        "CANCELLED"
                    ]
                ),
                name="contract_valid_status"
            ),

            models.CheckConstraint(
                condition=~models.Q(crop_name=""),
                name="contract_crop_name_not_empty"
            ),

            models.CheckConstraint(
                condition=~models.Q(
                    cooperative=models.F("buyer")
                ),
                name="contract_distinct_parties"
            ),

            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="FULFILLED",
                        fulfilled_at__isnull=False
                    )
                    |
                    models.Q(
                        status__in=["PENDING", "CANCELLED"],
                        fulfilled_at__isnull=True
                    )
                ),
                name="contract_valid_fulfillment"
            ),
        ]

    @property
    def total_value(self):
        return (
            self.quantity_kg * self.price_per_kg
        ).quantize(Decimal("0.01"))

    def __str__(self):
        return f"Contract #{self.pk} - {self.crop_name}"