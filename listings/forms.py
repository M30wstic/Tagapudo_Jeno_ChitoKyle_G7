from django import forms
from django.utils import timezone
from .models import HarvestListing


class HarvestListingForm(forms.ModelForm):
    class Meta:
        model = HarvestListing

        fields = (
            "crop_name",
            "description",
            "quantity_kg",
            "harvest_date",
            "starting_bid",
        )

        labels = {
            "crop_name": "Crop name",
            "description": "Description (optional)",
            "quantity_kg": "Projected quantity (kg)",
            "harvest_date": "Expected harvest date",
            "starting_bid": "Starting bid (₱/kg)",
        }

        widgets = {
            "harvest_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),
            "description": forms.Textarea(
                attrs={"rows": 4}
            ),
        }

    def clean_harvest_date(self):
        harvest_date = self.cleaned_data["harvest_date"]

        if harvest_date < timezone.localdate():
            raise forms.ValidationError(
                "Harvest date cannot be in the past."
            )

        return harvest_date
