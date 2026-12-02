from django.contrib import messages
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.messages.views import SuccessMessageMixin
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


class CooperativeRequiredMixin(
    LoginRequiredMixin,
    UserPassesTestMixin
):
    def test_func(self):
        return (
            self.request.user.role == "COOPERATIVE"
            and not self.request.user.is_superuser
        )


class BuyerRequiredMixin(
    LoginRequiredMixin,
    UserPassesTestMixin
):
    def test_func(self):
        return (
            self.request.user.role == "BUYER"
            and not self.request.user.is_superuser
        )


class HarvestListingListView(
    CooperativeRequiredMixin,
    ListView
):
    http_method_names = ["get", "head", "options"]

    model = HarvestListing
    template_name = "listings/listing_list.html"
    context_object_name = "listings"

    def get_queryset(self):
        return HarvestListing.objects.filter(
            cooperative=self.request.user
        )


class HarvestListingCreateView(
    CooperativeRequiredMixin,
    SuccessMessageMixin,
    CreateView
):
    http_method_names = ["get", "post", "head", "options"]

    model = HarvestListing
    form_class = HarvestListingForm
    template_name = "listings/listing_form.html"
    success_url = reverse_lazy("listings:listing_list")
    success_message = "Harvest listing created successfully."

    def form_valid(self, form):
        form.instance.cooperative = self.request.user
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(
            self.request,
            "Unable to create listing. Please fix the errors below."
        )
        return super().form_invalid(form)


class HarvestListingUpdateView(
    CooperativeRequiredMixin,
    SuccessMessageMixin,
    UpdateView
):
    http_method_names = ["get", "post", "head", "options"]

    model = HarvestListing
    form_class = HarvestListingForm
    template_name = "listings/listing_form.html"
    success_url = reverse_lazy("listings:listing_list")
    success_message = "Harvest listing updated successfully."

    def get_queryset(self):
        return HarvestListing.objects.filter(
            cooperative=self.request.user,
            status=HarvestListing.Status.OPEN
        )

    def form_invalid(self, form):
        messages.error(
            self.request,
            "Unable to update listing. Please fix the errors below."
        )
        return super().form_invalid(form)


class HarvestListingDeleteView(
    CooperativeRequiredMixin,
    DeleteView
):
    http_method_names = ["get", "post", "head", "options"]

    model = HarvestListing
    template_name = "listings/listing_confirm_delete.html"
    success_url = reverse_lazy("listings:listing_list")

    def get_queryset(self):
        return HarvestListing.objects.filter(
            cooperative=self.request.user,
            status=HarvestListing.Status.OPEN
        )

    def form_valid(self, form):
        response = super().form_valid(form)

        messages.success(
            self.request,
            "Harvest listing deleted successfully."
        )

        return response

    def form_invalid(self, form):
        messages.error(
            self.request,
            "Unable to delete the harvest listing."
        )
        return super().form_invalid(form)


class MarketplaceView(
    BuyerRequiredMixin,
    ListView
):
    http_method_names = ["get", "head", "options"]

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
    http_method_names = ["get", "head", "options"]

    model = HarvestListing
    template_name = "listings/listing_detail.html"
    context_object_name = "listing"

    def get_queryset(self):
        return HarvestListing.objects.filter(
            status=HarvestListing.Status.OPEN,
            harvest_date__gte=timezone.localdate()
        ).select_related("cooperative")