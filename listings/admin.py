from django.contrib import admin
from .models import HarvestDisruption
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

@admin.register(HarvestDisruption)
class HarvestDisruptionAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "listing",
        "reported_by",
        "reason",
        "created_at"
    )

    list_filter = (
        "reason",
        "created_at"
    )

    search_fields = (
        "listing__crop_name",
        "reported_by__username",
        "description"
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
