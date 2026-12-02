from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class CustomUser(AbstractUser):

    class Role(models.TextChoices):
        COOPERATIVE = "COOPERATIVE", "Farming Cooperative"
        BUYER = "BUYER", "Urban Buyer"

    email = models.EmailField("email address", unique=True)

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.BUYER
    )

    phone = models.CharField(max_length=20, blank=True)

    address = models.CharField(max_length=200, blank=True)

    organization = models.CharField(max_length=150, blank=True)

    credential_number = models.CharField(max_length=100, blank=True)

    profile_photo = models.ImageField(
        upload_to="profiles/",
        blank=True
    )

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    role__in=["COOPERATIVE", "BUYER"]
                ),
                name="user_valid_role"
            ),
            models.UniqueConstraint(
                Lower("email"),
                name="user_email_case_insensitive_unique"
            ),
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.username