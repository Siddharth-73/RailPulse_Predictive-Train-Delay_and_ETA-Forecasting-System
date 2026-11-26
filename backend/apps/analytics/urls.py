from django.urls import path

from .views import (
    AdminAnalyticsSummaryView,
    AdminImportTrainView,
    AdminSeedTrainsView,
    AdminToggleTrainActiveView,
    AdminToggleUserActiveView,
)


urlpatterns = [
    path("admin-summary/", AdminAnalyticsSummaryView.as_view(), name="admin-analytics-summary"),
    path("seed-trains/", AdminSeedTrainsView.as_view(), name="admin-seed-trains"),
    path("import-train/", AdminImportTrainView.as_view(), name="admin-import-train"),
    path("trains/<int:train_id>/toggle-active/", AdminToggleTrainActiveView.as_view(), name="admin-toggle-train"),
    path("users/<int:user_id>/toggle-active/", AdminToggleUserActiveView.as_view(), name="admin-toggle-user"),
]
