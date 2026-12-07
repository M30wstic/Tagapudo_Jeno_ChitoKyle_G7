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

from .models import HarvestListing, Bid, HarvestDisruption
from .forms import HarvestListingForm, BidForm, HarvestDisruptionForm

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from contracts.models import ForwardContract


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

    @transaction.atomic
    def post(self, request, *args, **kwargs):

        listing = get_object_or_404(
            self.get_queryset().select_for_update(),
            pk=kwargs["pk"]
        )

        if listing.bids.exists():
            messages.error(
                request,
                "Listings with existing bids cannot be edited."
            )
            return redirect("listings:listing_list")

        return super().post(request, *args, **kwargs)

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

    @transaction.atomic
    def post(self, request, *args, **kwargs):

        listing = get_object_or_404(
            self.get_queryset().select_for_update(),
            pk=kwargs["pk"]
        )

        if listing.bids.exists():
            messages.error(
                request,
                "Listings with existing bids cannot be deleted."
            )
            return redirect("listings:listing_list")

        return super().post(request, *args, **kwargs)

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

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        listing = self.object
        highest_bid = listing.highest_bid

        context["bid_form"] = BidForm()
        context["highest_bid"] = highest_bid
        context["bid_history"] = listing.bids.all()
        context["auction_active"] = listing.is_auction_active

        return context

class BidCreateView(BuyerRequiredMixin, View):

    http_method_names = ["post", "options"]

    @transaction.atomic
    def post(self, request, pk):

        listing = get_object_or_404(
            HarvestListing.objects.select_for_update(),
            pk=pk
        )

        if not listing.is_auction_active:
            messages.error(
                request,
                "This auction is not accepting bids."
            )
            return redirect("listings:marketplace")

        form = BidForm(request.POST)

        if not form.is_valid():
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)

            return redirect(
                "listings:listing_detail",
                pk=listing.pk
            )

        amount = form.cleaned_data["amount"]

        highest_bid = listing.highest_bid

        if highest_bid is None:
            if amount < listing.starting_bid:
                messages.error(
                    request,
                    f"Your bid must be at least "
                    f"₱{listing.starting_bid:,.2f}/kg."
                )

                return redirect(
                    "listings:listing_detail",
                    pk=listing.pk
                )

        elif amount <= highest_bid.amount:
            messages.error(
                request,
                f"Your bid must exceed the current highest "
                f"bid of ₱{highest_bid.amount:,.2f}/kg."
            )

            return redirect(
                "listings:listing_detail",
                pk=listing.pk
            )

        Bid.objects.create(
            listing=listing,
            buyer=request.user,
            amount=amount
        )

        messages.success(
            request,
            "Your bid has been submitted successfully."
        )

        return redirect(
            "listings:listing_detail",
            pk=listing.pk
        )

class AuctionFinalizeView(CooperativeRequiredMixin, View):

    http_method_names = ["post", "options"]

    @transaction.atomic
    def post(self, request, pk):

        listing = get_object_or_404(
            HarvestListing.objects.select_for_update(),
            pk=pk,
            cooperative=request.user
        )

        if listing.status != HarvestListing.Status.OPEN:
            messages.error(
                request,
                "This auction is already closed or cancelled."
            )
            return redirect("listings:listing_list")

        if not listing.can_finalize:
            messages.error(
                request,
                "This auction cannot be finalized before its deadline."
            )
            return redirect("listings:listing_list")

        winning_bid = listing.highest_bid

        listing.status = HarvestListing.Status.CLOSED

        listing.save(
            update_fields=["status", "updated_at"]
        )

        if winning_bid:

            contract = ForwardContract.objects.create(
                listing=listing,
                winning_bid=winning_bid,
                cooperative=listing.cooperative,
                buyer=winning_bid.buyer,
                crop_name=listing.crop_name,
                quantity_kg=listing.quantity_kg,
                price_per_kg=winning_bid.amount,
                harvest_date=listing.harvest_date,
                status=ForwardContract.Status.PENDING
            )

            winner_name = (
                winning_bid.buyer.get_full_name()
                or winning_bid.buyer.username
            )

            messages.success(
                request,
                f"Auction finalized successfully. "
                f"Winning buyer: {winner_name}. "
                f"Winning bid: ₱{winning_bid.amount:,.2f}/kg. "
                f"Forward Contract #{contract.pk} generated. "
                f"Total contract value: ₱{contract.total_value:,.2f}."
            )

        else:

            messages.success(
                request,
                "Auction closed successfully without any bids."
            )

        return redirect("listings:listing_list")

class IncomingBidsView(CooperativeRequiredMixin, ListView):

    http_method_names = ["get", "head", "options"]

    model = HarvestListing
    template_name = "listings/incoming_bids.html"
    context_object_name = "listings"

    def get_queryset(self):
        return (
            HarvestListing.objects.filter(
                cooperative=self.request.user,
                bids__isnull=False
            )
            .distinct()
            .prefetch_related("bids__buyer")
            .order_by("-created_at")
        )


class MyBidsView(BuyerRequiredMixin, ListView):

    http_method_names = ["get", "head", "options"]

    model = Bid
    template_name = "listings/my_bids.html"
    context_object_name = "bids"

    def get_queryset(self):
        return (
            Bid.objects.filter(
                buyer=self.request.user
            )
            .select_related(
                "listing",
                "listing__cooperative",
                "listing__forward_contract"
            )
            .order_by("-created_at")
        )

class HarvestDisruptionCreateView(CooperativeRequiredMixin, View):

    http_method_names = ["get", "post", "head", "options"]

    def can_report(self, listing, contract):

        if HarvestDisruption.objects.filter(
            listing=listing
        ).exists():
            return False

        if listing.status == HarvestListing.Status.OPEN:
            return contract is None

        if listing.status == HarvestListing.Status.CLOSED:
            return (
                contract is not None
                and contract.status == ForwardContract.Status.PENDING
            )

        return False

    def get(self, request, pk):

        listing = get_object_or_404(
            HarvestListing,
            pk=pk,
            cooperative=request.user
        )

        contract = ForwardContract.objects.filter(
            listing=listing
        ).first()

        if not self.can_report(listing, contract):

            messages.error(
                request,
                "A disruption cannot be reported for this listing."
            )

            return redirect("listings:listing_list")

        return render(
            request,
            "listings/disruption_form.html",
            {
                "listing": listing,
                "contract": contract,
                "form": HarvestDisruptionForm()
            }
        )

    @transaction.atomic
    def post(self, request, pk):

        listing = get_object_or_404(
            HarvestListing.objects.select_for_update(),
            pk=pk,
            cooperative=request.user
        )

        contract = (
            ForwardContract.objects.select_for_update()
            .filter(listing=listing)
            .first()
        )

        if not self.can_report(listing, contract):

            messages.error(
                request,
                "A disruption cannot be reported for this listing."
            )

            return redirect("listings:listing_list")

        form = HarvestDisruptionForm(request.POST)

        if not form.is_valid():

            messages.error(
                request,
                "Please correct the errors below."
            )

            return render(
                request,
                "listings/disruption_form.html",
                {
                    "listing": listing,
                    "contract": contract,
                    "form": form
                }
            )

        disruption = form.save(commit=False)

        disruption.listing = listing
        disruption.reported_by = request.user

        disruption.save()

        listing.status = HarvestListing.Status.CANCELLED

        listing.save(
            update_fields=["status", "updated_at"]
        )

        if contract is not None:

            contract.status = ForwardContract.Status.CANCELLED

            contract.save(
                update_fields=["status", "updated_at"]
            )

            messages.success(
                request,
                f"Harvest disruption reported successfully. "
                f"The harvest listing and Forward Contract "
                f"#{contract.pk} have been cancelled."
            )

        else:

            messages.success(
                request,
                "Harvest disruption reported successfully. "
                "The harvest listing has been cancelled."
            )

        return redirect("listings:listing_list")