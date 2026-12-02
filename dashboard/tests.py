from django.test import TestCase

from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser


class DashboardTests(TestCase):

    def setUp(self):
        self.cooperative = CustomUser.objects.create_user(
            username="testcoop",
            email="coop@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.COOPERATIVE,
        )

        self.buyer = CustomUser.objects.create_user(
            username="testbuyer",
            email="buyer@example.com",
            password="TestPassword123!",
            role=CustomUser.Role.BUYER,
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('dashboard')}",
        )

    def test_cooperative_dashboard(self):
        self.client.force_login(self.cooperative)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "dashboard/cooperative.html",
        )

    def test_buyer_dashboard(self):
        self.client.force_login(self.buyer)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "dashboard/buyer.html",
        )

    def test_dashboard_post_rejected(self):
        self.client.force_login(self.buyer)

        response = self.client.post(reverse("dashboard"))

        self.assertEqual(response.status_code, 405)

    def test_dashboard_put_rejected(self):
        self.client.force_login(self.buyer)

        response = self.client.put(reverse("dashboard"))

        self.assertEqual(response.status_code, 405)

    def test_dashboard_delete_rejected(self):
        self.client.force_login(self.buyer)

        response = self.client.delete(reverse("dashboard"))

        self.assertEqual(response.status_code, 405)