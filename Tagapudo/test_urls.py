from django.urls import path

from .urls import urlpatterns as application_urlpatterns


def simulated_server_error(request):
    raise RuntimeError("Simulated server error for testing.")


urlpatterns = [
    *application_urlpatterns,
    path(
        "__test__/server-error/",
        simulated_server_error,
    ),
]