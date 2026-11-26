from django.contrib import admin

from .models import SimulationEvent, SimulationObservation, SimulationSession, SimulationState


class SimulationStateInline(admin.StackedInline):
    model = SimulationState
    can_delete = False
    extra = 0


@admin.register(SimulationSession)
class SimulationSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "schedule", "user", "status", "playback_speed", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("schedule__train__train_number", "schedule__train__name")
    readonly_fields = ("id", "schedule_snapshot", "created_at", "updated_at")
    inlines = (SimulationStateInline,)


@admin.register(SimulationObservation)
class SimulationObservationAdmin(admin.ModelAdmin):
    list_display = ("session", "station_code", "observed_at", "delay_minutes")
    list_filter = ("observed_at",)
    search_fields = ("station_code", "station_name", "session__schedule__train__train_number")
    readonly_fields = tuple(field.name for field in SimulationObservation._meta.fields)


@admin.register(SimulationEvent)
class SimulationEventAdmin(admin.ModelAdmin):
    list_display = ("session", "event_type", "occurred_at")
    list_filter = ("event_type", "occurred_at")
    search_fields = ("session__schedule__train__train_number",)
    readonly_fields = tuple(field.name for field in SimulationEvent._meta.fields)
