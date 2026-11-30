from django.contrib import admin
from .models import HarvestListing


@admin.register(HarvestListing)
class HarvestListingAdmin(admin.ModelAdmin):
    list_display = (
        "crop_name",
        "cooperative",
        "quantity_kg",
        "starting_bid",
        "harvest_date",
        "status",
    )

    list_filter = ("status", "harvest_date")

    search_fields = (
        "crop_name",
        "cooperative__username",
    )
