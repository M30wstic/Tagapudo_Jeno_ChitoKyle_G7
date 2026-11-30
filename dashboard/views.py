
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    ROLE_TEMPLATES = {
        "COOPERATIVE": "dashboard/cooperative.html",
        "BUYER": "dashboard/buyer.html",
    }

    def get_template_names(self):
        return [
            self.ROLE_TEMPLATES.get(
                self.request.user.role,
                self.template_name
            )
        ]
