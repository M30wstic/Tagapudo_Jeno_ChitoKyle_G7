from django.urls import path

from . import views


app_name = "contracts"

urlpatterns = [
    path(
        "",
        views.ContractListView.as_view(),
        name="contract_list"
    ),

    path(
        "<int:pk>/",
        views.ContractDetailView.as_view(),
        name="contract_detail"
    ),

    path(
        "<int:pk>/fulfill/",
        views.ContractFulfillView.as_view(),
        name="contract_fulfill"
    ),
]