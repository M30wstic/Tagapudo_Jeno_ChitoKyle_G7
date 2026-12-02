from io import BytesIO

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.files.storage import default_storage
from django.test import TestCase
from django.urls import reverse

from django.db import IntegrityError, transaction

from .models import CustomUser


class AccountTests(TestCase):

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="testbuyer",
            email="buyer@example.com",
            password="TestPassword123!",
            first_name="Test",
            last_name="Buyer",
            phone="09123456789",
            role=CustomUser.Role.BUYER,
        )

        self.registration_data = {
            "username": "newbuyer",
            "first_name": "New",
            "last_name": "Buyer",
            "email": "newbuyer@example.com",
            "phone": "09987654321",
            "role": CustomUser.Role.BUYER,
            "password1": "SecurePassword456!",
            "password2": "SecurePassword456!",
        }

    def test_valid_registration(self):
        response = self.client.post(
            reverse("signup"),
            self.registration_data,
        )

        self.assertRedirects(response, reverse("login"))

        self.assertTrue(
            CustomUser.objects.filter(
                username="newbuyer"
            ).exists()
        )

    def test_duplicate_username_rejected(self):
        data = self.registration_data.copy()
        data["username"] = self.user.username

        response = self.client.post(reverse("signup"), data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("username", response.context["form"].errors)
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_duplicate_email_rejected(self):
        data = self.registration_data.copy()
        data["email"] = self.user.email

        response = self.client.post(reverse("signup"), data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_case_insensitive_duplicate_email_rejected(self):
        data = self.registration_data.copy()
        data["email"] = self.user.email.upper()

        response = self.client.post(reverse("signup"), data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_invalid_email_rejected(self):
        data = self.registration_data.copy()
        data["email"] = "invalid-email"

        response = self.client.post(reverse("signup"), data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_invalid_role_rejected(self):
        data = self.registration_data.copy()
        data["role"] = "ADMIN"

        response = self.client.post(reverse("signup"), data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("role", response.context["form"].errors)
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_valid_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "testbuyer",
                "password": "TestPassword123!",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))

    def test_invalid_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "testbuyer",
                "password": "WrongPassword",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_profile_requires_login(self):
        response = self.client.get(reverse("profile"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('profile')}",
        )

    def test_profile_edit_requires_login(self):
        response = self.client.get(reverse("profile_edit"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('profile_edit')}",
        )

    def test_valid_profile_update(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("profile_edit"),
            {
                "first_name": "Updated",
                "last_name": "Buyer",
                "email": self.user.email,
                "phone": "09999999999",
                "organization": "Test Business",
                "address": "Cebu City",
                "credential_number": "",
            },
        )

        self.assertRedirects(response, reverse("profile"))

        self.user.refresh_from_db()

        self.assertEqual(self.user.first_name, "Updated")
        self.assertEqual(self.user.phone, "09999999999")
        self.assertEqual(self.user.organization, "Test Business")

    def test_profile_role_manipulation_prevented(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("profile_edit"),
            {
                "first_name": self.user.first_name,
                "last_name": self.user.last_name,
                "email": self.user.email,
                "phone": self.user.phone,
                "role": "COOPERATIVE",
                "is_superuser": True,
            },
        )

        self.assertRedirects(response, reverse("profile"))

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.role,
            CustomUser.Role.BUYER,
        )

        self.assertFalse(self.user.is_superuser)
class ProfilePhotoTests(TestCase):

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="photouser",
            email="photo@example.com",
            password="TestPassword123!",
            first_name="Photo",
            last_name="User",
            phone="09123456789",
            role=CustomUser.Role.BUYER,
        )

        self.client.force_login(self.user)

        self.profile_data = {
            "first_name": self.user.first_name,
            "last_name": self.user.last_name,
            "email": self.user.email,
            "phone": self.user.phone,
            "organization": "",
            "address": "",
            "credential_number": "",
        }

    def create_image(self, image_format, filename, content_type):
        buffer = BytesIO()

        image = Image.new("RGB", (100, 100), color="green")
        image.save(buffer, format=image_format)

        return SimpleUploadedFile(
            filename,
            buffer.getvalue(),
            content_type=content_type,
        )

    def submit_photo(self, photo):
        data = self.profile_data.copy()
        data["profile_photo"] = photo

        return self.client.post(
            reverse("profile_edit"),
            data,
        )

    def assert_valid_photo(self, photo):
        response = self.submit_photo(photo)

        self.assertRedirects(response, reverse("profile"))

        self.user.refresh_from_db()

        self.assertTrue(self.user.profile_photo)
        self.assertTrue(
            default_storage.exists(self.user.profile_photo.name)
        )

        self.addCleanup(
            default_storage.delete,
            self.user.profile_photo.name,
        )

    def assert_invalid_photo(self, photo):
        response = self.submit_photo(photo)

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "profile_photo",
            response.context["form"].errors,
        )

        self.user.refresh_from_db()
        self.assertFalse(self.user.profile_photo)

    def test_valid_jpeg_upload(self):
        photo = self.create_image(
            "JPEG", "profile.jpg", "image/jpeg"
        )

        self.assert_valid_photo(photo)

    def test_valid_png_upload(self):
        photo = self.create_image(
            "PNG", "profile.png", "image/png"
        )

        self.assert_valid_photo(photo)

    def test_valid_webp_upload(self):
        photo = self.create_image(
            "WEBP", "profile.webp", "image/webp"
        )

        self.assert_valid_photo(photo)

    def test_gif_upload_rejected(self):
        photo = self.create_image(
            "GIF", "profile.gif", "image/gif"
        )

        self.assert_invalid_photo(photo)

    def test_non_image_upload_rejected(self):
        photo = SimpleUploadedFile(
            "document.txt",
            b"This is not an image.",
            content_type="text/plain",
        )

        self.assert_invalid_photo(photo)

    def test_fake_image_upload_rejected(self):
        photo = SimpleUploadedFile(
            "fake.jpg",
            b"This is not a JPEG image.",
            content_type="image/jpeg",
        )

        self.assert_invalid_photo(photo)

    def test_oversized_image_rejected(self):
        image = self.create_image(
            "PNG", "large.png", "image/png"
        )

        content = image.read()
        content += b"\x00" * (5 * 1024 * 1024)

        photo = SimpleUploadedFile(
            "large.png",
            content,
            content_type="image/png",
        )

        self.assert_invalid_photo(photo)

    def test_profile_update_preserves_existing_photo(self):
        photo = self.create_image(
            "PNG", "profile.png", "image/png"
        )

        self.assert_valid_photo(photo)

        original_photo = self.user.profile_photo.name

        data = self.profile_data.copy()
        data["first_name"] = "Updated"

        response = self.client.post(
            reverse("profile_edit"),
            data,
        )

        self.assertRedirects(response, reverse("profile"))

        self.user.refresh_from_db()

        self.assertEqual(self.user.first_name, "Updated")
        self.assertEqual(
            self.user.profile_photo.name,
            original_photo,
        )

        self.assertTrue(
            default_storage.exists(original_photo)
        )
class AccountConstraintTests(TestCase):

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="constraintuser",
            email="constraint@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.BUYER,
        )

    def test_database_rejects_invalid_role(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomUser.objects.filter(
                    pk=self.user.pk
                ).update(role="INVALID")

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.role,
            CustomUser.Role.BUYER,
        )

    def test_database_rejects_duplicate_email(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomUser.objects.create_user(
                    username="duplicateuser",
                    email=self.user.email,
                    password="TestPassword123!",
                )

        self.assertEqual(CustomUser.objects.count(), 1)

    def test_database_rejects_case_insensitive_duplicate_email(self):
        other_user = CustomUser.objects.create_user(
            username="otheruser",
            email="other@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomUser.objects.filter(
                    pk=other_user.pk
                ).update(email=self.user.email.upper())

        other_user.refresh_from_db()

        self.assertEqual(
            other_user.email,
            "other@example.com",
        )