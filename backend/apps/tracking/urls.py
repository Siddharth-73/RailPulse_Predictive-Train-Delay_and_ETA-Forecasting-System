from django.urls import path

from .views import LiveTrainStatusView


urlpatterns = [
    path("trains/<str:train_number>/live/", LiveTrainStatusView.as_view(), name="live-train-status"),
]
