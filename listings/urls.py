
from django.urls import path
from . import views

app_name = "listings"

urlpatterns = [
    # Cooperative harvest listing management
    path(
        "",
        views.HarvestListingListView.as_view(),
        name="listing_list"
    ),
    path(
        "create/",
        views.HarvestListingCreateView.as_view(),
        name="listing_create"
    ),
    path(
        "<int:pk>/edit/",
        views.HarvestListingUpdateView.as_view(),
        name="listing_update"
    ),
    path(
        "<int:pk>/delete/",
        views.HarvestListingDeleteView.as_view(),
        name="listing_delete"
    ),

    # Buyer marketplace
    path(
        "marketplace/",
        views.MarketplaceView.as_view(),
        name="marketplace"
    ),
    path(
        "marketplace/<int:pk>/",
        views.MarketplaceDetailView.as_view(),
        name="listing_detail"
    ),
]
