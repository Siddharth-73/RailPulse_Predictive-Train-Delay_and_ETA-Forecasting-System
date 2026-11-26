import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.trains.models import ScheduleStop, TrainSchedule


class SimulationSession(models.Model):
    class Status(models.TextChoices):
        RUNNING = "RUNNING", "Running"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schedule = models.ForeignKey(TrainSchedule, on_delete=models.PROTECT, related_name="simulations")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="simulation_sessions",
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    # A copy keeps an in-progress simulation stable if an admin edits the timetable.
    schedule_snapshot = models.JSONField()
    playback_speed = models.PositiveSmallIntegerField(
        default=1,
        validators=(MinValueValidator(1), MaxValueValidator(5)),
        help_text="Simulation clock multiplier. Supported controls are 1x, 2x, and 5x.",
    )
    train_speed_multiplier = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=1,
        validators=(MinValueValidator(0.5), MaxValueValidator(2)),
        help_text="Scales progress through the timetable independently of playback speed.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.schedule.train.train_number} simulation {self.pk}"


class SimulationState(models.Model):
    session = models.OneToOneField(SimulationSession, on_delete=models.CASCADE, related_name="state")
    simulation_start_time = models.DateTimeField()
    simulation_time = models.DateTimeField()
    last_advanced_at = models.DateTimeField()
    elapsed_simulated_seconds = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    route_progress_seconds = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    current_stop_index = models.PositiveSmallIntegerField(default=0)
    current_delay_minutes = models.PositiveSmallIntegerField(
        default=0,
        validators=(MinValueValidator(0), MaxValueValidator(360)),
    )
    is_halted = models.BooleanField(default=False)
    halt_remaining_seconds = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"State for simulation {self.session_id}"


class SimulationObservation(models.Model):
    """Synthetic station observation. Kept separate from all live observations."""

    session = models.ForeignKey(SimulationSession, on_delete=models.CASCADE, related_name="observations")
    schedule_stop = models.ForeignKey(
        ScheduleStop,
        on_delete=models.SET_NULL,
        related_name="simulation_observations",
        null=True,
        blank=True,
    )
    station_code = models.CharField(max_length=10)
    station_name = models.CharField(max_length=120)
    observed_at = models.DateTimeField()
    delay_minutes = models.IntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("observed_at", "id")
        indexes = [models.Index(fields=("session", "observed_at"), name="sim_obs_session_time_idx")]
        constraints = [
            models.UniqueConstraint(fields=("session", "schedule_stop"), name="unique_sim_station_observation")
        ]

    @property
    def source(self):
        return "SIMULATION"

    def as_normalized(self):
        return {
            "source": self.source,
            "train_number": self.session.schedule.train.train_number,
            "station": {"code": self.station_code, "name": self.station_name},
            "observed_at": self.observed_at.isoformat(),
            "delay_minutes": self.delay_minutes,
            "simulation_id": str(self.session_id),
            "metadata": self.metadata,
        }


class SimulationEvent(models.Model):
    class EventType(models.TextChoices):
        STARTED = "STARTED", "Started"
        ARRIVAL = "ARRIVAL", "Station reached"
        PAUSED = "PAUSED", "Paused"
        RESUMED = "RESUMED", "Resumed"
        RESET = "RESET", "Reset"
        SPEED_CHANGED = "SPEED_CHANGED", "Train speed changed"
        PLAYBACK_CHANGED = "PLAYBACK_CHANGED", "Playback speed changed"
        DELAY_CHANGED = "DELAY_CHANGED", "Delay changed"
        HALT_STARTED = "HALT_STARTED", "Unexpected halt started or changed"
        HALT_ENDED = "HALT_ENDED", "Unexpected halt ended"
        MANUAL_ADVANCE = "MANUAL_ADVANCE", "Manually advanced"
        COMPLETED = "COMPLETED", "Completed"

    session = models.ForeignKey(SimulationSession, on_delete=models.CASCADE, related_name="events")
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    details = models.JSONField(default=dict, blank=True)
    occurred_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-occurred_at", "-id")
        indexes = [models.Index(fields=("session", "occurred_at"), name="sim_event_session_time_idx")]

    def __str__(self):
        return f"{self.get_event_type_display()} · {self.session_id}"
