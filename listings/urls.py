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

        path(
        "<int:pk>/finalize/",
        views.AuctionFinalizeView.as_view(),
        name="listing_finalize"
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

    # Buyer bid submission
    path(
        "marketplace/<int:pk>/bid/",
        views.BidCreateView.as_view(),
        name="listing_bid"
    ),

    path(
        "incoming-bids/",
        views.IncomingBidsView.as_view(),
        name="incoming_bids"
    ),

    path(
        "my-bids/",
        views.MyBidsView.as_view(),
        name="my_bids"
    ),

    path(
        "<int:pk>/disruption/",
        views.HarvestDisruptionCreateView.as_view(),
        name="listing_disruption"
    ),
]