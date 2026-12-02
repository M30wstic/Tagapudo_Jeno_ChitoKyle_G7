from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import CustomUser


@override_settings(DEBUG=False)
class ErrorPageTests(TestCase):

    def setUp(self):
        self.buyer = CustomUser.objects.create_user(
            username="errorbuyer",
            email="errorbuyer@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.BUYER,
        )

    def test_custom_403_page(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse("listings:listing_create")
        )

        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "403.html")
        self.assertContains(
            response,
            "Access forbidden",
            status_code=403,
        )

    def test_custom_404_page_invalid_url(self):
        response = self.client.get(
            "/nonexistent-page/"
        )

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(
            response,
            "Page not found",
            status_code=404,
        )

    def test_custom_404_page_invalid_listing(self):
        self.client.force_login(self.buyer)

        response = self.client.get(
            reverse(
                "listings:listing_detail",
                args=[999999],
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")

    @override_settings(ROOT_URLCONF="Tagapudo.test_urls")
    def test_custom_500_page(self):
        client = Client(raise_request_exception=False)

        response = client.get(
            "/__test__/server-error/"
        )

        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, "500.html")
        self.assertContains(
            response,
            "Something went wrong",
            status_code=500,
        )
        self.assertNotContains(
            response,
            "Simulated server error for testing.",
            status_code=500,
        )