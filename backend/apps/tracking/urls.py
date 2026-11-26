from django.urls import path

from .views import (
    LiveTrainStatusView,
    LiveTrackingHeartbeatView,
    LiveTrackingStopView,
)


urlpatterns = [
    path("trains/<str:train_number>/live/", LiveTrainStatusView.as_view(), name="live-train-status"),
    path("trains/<str:train_number>/heartbeat/", LiveTrackingHeartbeatView.as_view(), name="live-train-heartbeat"),
    path("trains/<str:train_number>/stop-viewing/", LiveTrackingStopView.as_view(), name="live-train-stop"),
]
