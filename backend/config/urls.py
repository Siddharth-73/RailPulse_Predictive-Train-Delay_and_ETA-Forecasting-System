from django.contrib import admin
from django.contrib.admin import AdminSite
from django.conf import settings
from django.http import JsonResponse
from django.urls import include, path

from apps.trains.views import RecentSearchView, TrainSearchView
from apps.simulation.views import (
    SimulationActionView,
    SimulationDetailView,
    SimulationOptionsView,
    SimulationStartView,
)
from apps.predictions.views import NextStationDelayPredictionView


class RailPulseAdminSite(AdminSite):
    site_header = "रेलPulse administration"
    site_title = "रेलPulse admin"
    index_title = "Manage railway data and tracking"

    def has_permission(self, request):
        user = request.user
        return bool(
            settings.ADMIN_EMAIL
            and user.is_active
            and user.is_staff
            and user.is_superuser
            and user.email.lower() == settings.ADMIN_EMAIL
            and getattr(user, "role", None) == "ADMIN"
        )


# Django app autodiscovery registers models on the default site. Re-register
# those same admin classes on this email-restricted site for the project URL.
railpulse_admin_site = RailPulseAdminSite(name="admin")
for model, model_admin in admin.site._registry.items():
    railpulse_admin_site.register(model, model_admin.__class__)


def health(request):
    return JsonResponse({"status": "ok", "service": "railpulse-api"})


urlpatterns = [
    path("admin/", railpulse_admin_site.urls),
    path("api/health/", health, name="health"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/trains/", TrainSearchView.as_view(), name="train-search"),
    path("api/trains/recent/", RecentSearchView.as_view(), name="recent-searches"),
    path("api/tracking/", include("apps.tracking.urls")),
    path("api/analytics/", include("apps.analytics.urls")),
    path(
        "api/predictions/next-station-delay/",
        NextStationDelayPredictionView.as_view(),
        name="next-station-delay-prediction",
    ),
    path("api/simulations/options/", SimulationOptionsView.as_view(), name="simulation-options"),
    path("api/simulations/", SimulationStartView.as_view(), name="simulation-start"),
    path("api/simulations/<uuid:session_id>/", SimulationDetailView.as_view(), name="simulation-detail"),
    path(
        "api/simulations/<uuid:session_id>/actions/",
        SimulationActionView.as_view(),
        name="simulation-action",
    ),
]
