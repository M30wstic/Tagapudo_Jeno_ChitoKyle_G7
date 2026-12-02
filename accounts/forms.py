from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.files.uploadedfile import UploadedFile
from .models import CustomUser


class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name in ("first_name", "last_name", "email", "phone"):
            self.fields[name].required = True

        self.fields["phone"].label = "Contact number"
        self.fields["role"].label = "I am a"
        self.fields["role"].choices = CustomUser.Role.choices

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )

        return email


class ProfileForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = (
            "first_name",
            "last_name",
            "email",
            "phone",
            "organization",
            "address",
            "credential_number",
            "profile_photo",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["phone"].label = "Contact number"
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True
        self.fields["phone"].required = True

        if self.instance.role == CustomUser.Role.COOPERATIVE:
            self.fields["organization"].label = "Cooperative name"
            self.fields["address"].label = "Cooperative address"
            self.fields["credential_number"].label = (
                "CDA registration number (optional)"
            )

        elif self.instance.role == CustomUser.Role.BUYER:
            self.fields["organization"].label = "Business name"
            self.fields["address"].label = "Business address"
            self.fields["credential_number"].label = (
                "DTI / SEC registration number (optional)"
            )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if CustomUser.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )

        return email

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")

        if isinstance(photo, UploadedFile):
            max_size = 5 * 1024 * 1024

            if photo.size > max_size:
                raise forms.ValidationError(
                    "Profile photo must not exceed 5 MB."
                )

            allowed_formats = {"JPEG", "PNG", "WEBP"}
            image = getattr(photo, "image", None)

            if image is None or image.format not in allowed_formats:
                raise forms.ValidationError(
                    "Only JPEG, PNG, and WebP images are allowed."
                )

        return photo