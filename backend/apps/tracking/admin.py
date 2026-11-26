from django.contrib import admin

from .models import APIRequestLog, ActiveTrackingSession, LiveTrainObservation


@admin.register(LiveTrainObservation)
class LiveTrainObservationAdmin(admin.ModelAdmin):
    list_display = (
        "train_number",
        "journey_date",
        "status",
        "delay_minutes",
        "current_station_code",
        "next_station_code",
        "fetched_at",
    )
    list_filter = ("status", "is_live", "journey_date")
    search_fields = ("train_number", "current_station_code", "next_station_code")
    readonly_fields = ("fetched_at", "provider_updated_at")


@admin.register(APIRequestLog)
class APIRequestLogAdmin(admin.ModelAdmin):
    list_display = (
        "requested_at",
        "endpoint",
        "train_number",
        "result",
        "http_status",
        "remaining_month",
        "response_time_ms",
    )
    list_filter = ("result", "http_status", "requested_at")
    search_fields = ("endpoint", "train_number", "provider_error_code", "provider_trace_id")
    readonly_fields = tuple(field.name for field in APIRequestLog._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ActiveTrackingSession)
class ActiveTrackingSessionAdmin(admin.ModelAdmin):
    list_display = ("train_number", "journey_date", "is_active", "last_viewed_at")
    list_filter = ("is_active", "journey_date")
    search_fields = ("train_number",)
