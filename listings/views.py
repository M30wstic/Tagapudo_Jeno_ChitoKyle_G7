
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    UserPassesTestMixin,
)
from django.urls import reverse_lazy
from django.views.generic import (
    ListView,
    CreateView,
    UpdateView,
    DeleteView,
    DetailView,
)
from django.db.models import Q
from django.utils import timezone

from .models import HarvestListing
from .forms import HarvestListingForm


# ==========================================
# ROLE-BASED ACCESS CONTROL
# ==========================================

class CooperativeRequiredMixin(
    LoginRequiredMixin,
    UserPassesTestMixin
):
    def test_func(self):
        return self.request.user.role == "COOPERATIVE"


class BuyerRequiredMixin(
    LoginRequiredMixin,
    UserPassesTestMixin
):
    def test_func(self):
        return (
            self.request.user.role == "BUYER"
            and not self.request.user.is_superuser
        )


# ==========================================
# COOPERATIVE HARVEST LISTING MANAGEMENT
# ==========================================

class HarvestListingListView(
    CooperativeRequiredMixin,
    ListView
):
    model = HarvestListing
    template_name = "listings/listing_list.html"
    context_object_name = "listings"

    def get_queryset(self):
        return HarvestListing.objects.filter(
            cooperative=self.request.user
        )


class HarvestListingCreateView(
    CooperativeRequiredMixin,
    CreateView
):
    model = HarvestListing
    form_class = HarvestListingForm
    template_name = "listings/listing_form.html"
    success_url = reverse_lazy("listings:listing_list")

    def form_valid(self, form):
        form.instance.cooperative = self.request.user
        return super().form_valid(form)


class HarvestListingUpdateView(
    CooperativeRequiredMixin,
    UpdateView
):
    model = HarvestListing
    form_class = HarvestListingForm
    template_name = "listings/listing_form.html"
    success_url = reverse_lazy("listings:listing_list")

    def get_queryset(self):
        return HarvestListing.objects.filter(
            cooperative=self.request.user,
            status=HarvestListing.Status.OPEN
        )


class HarvestListingDeleteView(
    CooperativeRequiredMixin,
    DeleteView
):
    model = HarvestListing
    template_name = "listings/listing_confirm_delete.html"
    success_url = reverse_lazy("listings:listing_list")

    def get_queryset(self):
        return HarvestListing.objects.filter(
            cooperative=self.request.user,
            status=HarvestListing.Status.OPEN
        )

class MarketplaceView(
    BuyerRequiredMixin,
    ListView
):
    model = HarvestListing
    template_name = "listings/marketplace.html"
    context_object_name = "listings"

    def get_queryset(self):
        queryset = HarvestListing.objects.filter(
            status=HarvestListing.Status.OPEN,
            harvest_date__gte=timezone.localdate()
        ).select_related("cooperative")

        search = self.request.GET.get("q", "").strip()

        if search:
            queryset = queryset.filter(
                Q(crop_name__icontains=search)
                | Q(description__icontains=search)
                | Q(cooperative__organization__icontains=search)
            )

        return queryset.order_by(
            "harvest_date",
            "-created_at"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_query"] = self.request.GET.get(
            "q", ""
        ).strip()

        return context


class MarketplaceDetailView(
    BuyerRequiredMixin,
    DetailView
):
    model = HarvestListing
    template_name = "listings/listing_detail.html"
    context_object_name = "listing"

    def get_queryset(self):
        return HarvestListing.objects.filter(
            status=HarvestListing.Status.OPEN,
            harvest_date__gte=timezone.localdate()
        ).select_related("cooperative")
