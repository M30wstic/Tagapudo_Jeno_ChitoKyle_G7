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
)

from .models import HarvestListing
from .forms import HarvestListingForm


class CooperativeRequiredMixin(
    LoginRequiredMixin,
    UserPassesTestMixin
):
    def test_func(self):
        return self.request.user.role == "COOPERATIVE"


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
