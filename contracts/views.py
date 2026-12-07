from django.contrib import messages
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    UserPassesTestMixin,
)
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import ListView, DetailView

from .models import ForwardContract


class ContractAccessMixin(
    LoginRequiredMixin,
    UserPassesTestMixin
):

    def test_func(self):
        user = self.request.user

        return (
            not user.is_superuser
            and user.role in ["COOPERATIVE", "BUYER"]
        )

    def get_queryset(self):
        user = self.request.user

        queryset = ForwardContract.objects.select_related(
            "listing",
            "winning_bid",
            "cooperative",
            "buyer"
        )

        if user.role == "COOPERATIVE":
            return queryset.filter(cooperative=user)

        if user.role == "BUYER":
            return queryset.filter(buyer=user)

        return queryset.none()


class ContractListView(ContractAccessMixin, ListView):

    http_method_names = ["get", "head", "options"]

    model = ForwardContract
    template_name = "contracts/contract_list.html"
    context_object_name = "contracts"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        if self.request.user.role == "COOPERATIVE":
            context["page_title"] = "Forward contracts"
            context["page_description"] = (
                "Manage your agreements with winning buyers."
            )
        else:
            context["page_title"] = "My purchases"
            context["page_description"] = (
                "Track your successful harvest purchases."
            )

        return context


class ContractDetailView(ContractAccessMixin, DetailView):

    http_method_names = ["get", "head", "options"]

    model = ForwardContract
    template_name = "contracts/contract_detail.html"
    context_object_name = "contract"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        contract = self.object

        context["can_fulfill"] = (
            self.request.user.role == "COOPERATIVE"
            and contract.cooperative_id == self.request.user.pk
            and contract.status == ForwardContract.Status.PENDING
            and timezone.localdate() >= contract.harvest_date
        )

        return context


class ContractFulfillView(
    LoginRequiredMixin,
    UserPassesTestMixin,
    View
):

    http_method_names = ["post", "options"]

    def test_func(self):
        return (
            self.request.user.role == "COOPERATIVE"
            and not self.request.user.is_superuser
        )

    @transaction.atomic
    def post(self, request, pk):

        contract = get_object_or_404(
            ForwardContract.objects.select_for_update(),
            pk=pk,
            cooperative=request.user
        )

        if contract.status != ForwardContract.Status.PENDING:
            messages.error(
                request,
                "Only pending contracts can be fulfilled."
            )

            return redirect(
                "contracts:contract_detail",
                pk=contract.pk
            )

        if timezone.localdate() < contract.harvest_date:
            messages.error(
                request,
                "This contract cannot be fulfilled before "
                "the expected harvest date."
            )

            return redirect(
                "contracts:contract_detail",
                pk=contract.pk
            )

        contract.status = ForwardContract.Status.FULFILLED
        contract.fulfilled_at = timezone.now()

        contract.save(
            update_fields=[
                "status",
                "fulfilled_at",
                "updated_at"
            ]
        )

        messages.success(
            request,
            f"Forward Contract #{contract.pk} "
            f"has been marked as fulfilled successfully."
        )

        return redirect(
            "contracts:contract_detail",
            pk=contract.pk
        )