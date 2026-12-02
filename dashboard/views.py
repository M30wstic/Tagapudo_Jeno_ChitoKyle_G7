from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    UserPassesTestMixin,
)
from django.views.generic import TemplateView


class DashboardView(
    LoginRequiredMixin,
    UserPassesTestMixin,
    TemplateView
):
    http_method_names = ["get", "head", "options"]

    ROLE_TEMPLATES = {
        "COOPERATIVE": "dashboard/cooperative.html",
        "BUYER": "dashboard/buyer.html",
    }

    def test_func(self):
        return self.request.user.role in self.ROLE_TEMPLATES

    def get_template_names(self):
        return [
            self.ROLE_TEMPLATES[self.request.user.role]
        ]