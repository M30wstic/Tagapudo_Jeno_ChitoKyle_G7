from django import forms
from django.utils import timezone
from .models import HarvestListing, Bid, HarvestDisruption


class HarvestListingForm(forms.ModelForm):

    class Meta:
        model = HarvestListing

        fields = (
            "crop_name",
            "description",
            "quantity_kg",
            "harvest_date",
            "starting_bid",
            "auction_deadline",
        )

        labels = {
            "crop_name": "Crop name",
            "description": "Description (optional)",
            "quantity_kg": "Projected quantity (kg)",
            "harvest_date": "Expected harvest date",
            "starting_bid": "Starting bid (₱/kg)",
            "auction_deadline": "Auction deadline",
        }

        widgets = {
            "harvest_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),
            "description": forms.Textarea(
                attrs={"rows": 4}
            ),
            "auction_deadline": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["auction_deadline"].required = True

        self.fields["auction_deadline"].input_formats = [
            "%Y-%m-%dT%H:%M"
        ]

        self.fields["auction_deadline"].help_text = (
            "Bidding will stop at this date and time."
        )

    def clean_harvest_date(self):
        harvest_date = self.cleaned_data["harvest_date"]

        if harvest_date < timezone.localdate():
            raise forms.ValidationError(
                "Harvest date cannot be in the past."
            )

        return harvest_date

    def clean_auction_deadline(self):
        deadline = self.cleaned_data["auction_deadline"]

        if deadline <= timezone.now():
            raise forms.ValidationError(
                "Auction deadline must be in the future."
            )

        return deadline

    def clean(self):
        cleaned_data = super().clean()

        harvest_date = cleaned_data.get("harvest_date")
        deadline = cleaned_data.get("auction_deadline")

        if harvest_date and deadline:
            if timezone.localtime(deadline).date() > harvest_date:
                self.add_error(
                    "auction_deadline",
                    "Auction deadline cannot be after the harvest date."
                )

        return cleaned_data


class BidForm(forms.ModelForm):

    class Meta:
        model = Bid

        fields = ("amount",)

        labels = {
            "amount": "Your bid (₱/kg)",
        }

        widgets = {
            "amount": forms.NumberInput(
                attrs={
                    "min": "0.01",
                    "step": "0.01",
                    "placeholder": "Enter your bid",
                }
            ),
        }

class HarvestDisruptionForm(forms.ModelForm):

    class Meta:
        model = HarvestDisruption

        fields = [
            "reason",
            "description"
        ]

        labels = {
            "reason": "Reason for disruption",
            "description": "Disruption description"
        }

        widgets = {
            "reason": forms.Select(),

            "description": forms.Textarea(
                attrs={
                    "rows": 5,
                    "maxlength": 1000,
                    "placeholder": (
                        "Explain what happened and how "
                        "it affected the expected harvest."
                    )
                }
            )
        }

    def clean_description(self):
        description = self.cleaned_data.get(
            "description", ""
        ).strip()

        if not description:
            raise forms.ValidationError(
                "Please provide a description of the disruption."
            )

        if len(description) > 1000:
            raise forms.ValidationError(
                "The description cannot exceed 1,000 characters."
            )

        return description