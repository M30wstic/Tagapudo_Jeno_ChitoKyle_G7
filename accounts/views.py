import logging

from botocore.exceptions import BotoCoreError, ClientError
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView
from django.views.decorators.http import require_safe, require_http_methods

from .forms import CustomUserCreationForm, ProfileForm


logger = logging.getLogger(__name__)


class SignUpView(SuccessMessageMixin, CreateView):
    form_class = CustomUserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("login")
    success_message = "Account created. You can now log in."
    http_method_names = ["get", "post", "head", "options"]

    def form_invalid(self, form):
        messages.error(self.request, "Please fix the errors below.")
        return super().form_invalid(form)


@login_required
@require_safe
def profile(request):
    return render(request, "accounts/profile.html")


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def profile_edit(request):
    form = ProfileForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=request.user,
    )

    if request.method == "POST":
        if form.is_valid():
            try:
                form.save()

            except (BotoCoreError, ClientError, OSError):
                logger.exception(
                    "Profile storage operation failed for user ID %s",
                    request.user.pk,
                )

                request.user.refresh_from_db()

                form.add_error(
                    "profile_photo",
                    "Unable to upload your profile photo. "
                    "Please try again later.",
                )

                messages.error(
                    request,
                    "Profile update failed. Your changes were not saved.",
                )

            else:
                messages.success(request, "Profile updated.")
                return redirect("profile")

        else:
            messages.error(
                request,
                "Please fix the errors below.",
            )

    return render(
        request,
        "accounts/profile_edit.html",
        {"form": form},
    )