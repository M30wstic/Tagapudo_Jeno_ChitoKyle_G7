from django.contrib import admin

from .models import ForwardContract


@admin.register(ForwardContract)
class ForwardContractAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "crop_name",
        "cooperative",
        "buyer",
        "quantity_kg",
        "price_per_kg",
        "total_value",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "harvest_date",
        "created_at",
    )

    search_fields = (
        "crop_name",
        "cooperative__username",
        "buyer__username",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False