from django.db import models

from apps.trains.models import Train


class LiveTrainObservation(models.Model):
    """A normalized snapshot received from the live RailRadar endpoint."""

    train = models.ForeignKey(
        Train,
        on_delete=models.SET_NULL,
        related_name="live_observations",
        null=True,
        blank=True,
    )
    train_number = models.CharField(max_length=20, db_index=True)
    journey_date = models.DateField()
    provider_updated_at = models.DateTimeField(null=True, blank=True)
    fetched_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=40, blank=True)
    is_live = models.BooleanField(default=False)
    delay_minutes = models.IntegerField(null=True, blank=True)
    current_station_code = models.CharField(max_length=20, blank=True)
    current_station_name = models.CharField(max_length=120, blank=True)
    next_station_code = models.CharField(max_length=20, blank=True)
    next_station_name = models.CharField(max_length=120, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    speed_kmh = models.FloatField(null=True, blank=True)
    normalized_payload = models.JSONField(default=dict)
    provider_payload = models.JSONField(default=dict)

    class Meta:
        ordering = ("-fetched_at",)
        indexes = [
            models.Index(
                fields=("train_number", "journey_date", "-fetched_at"),
                name="live_obs_train_date_idx",
            ),
        ]

    def __str__(self):
        return f"{self.train_number} live observation · {self.fetched_at:%Y-%m-%d %H:%M}"


class APIRequestLog(models.Model):
    class Result(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SUCCESS = "SUCCESS", "Success"
        ERROR = "ERROR", "Error"

    endpoint = models.CharField(max_length=200)
    train_number = models.CharField(max_length=20, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    result = models.CharField(max_length=10, choices=Result.choices, default=Result.PENDING)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    response_time_ms = models.PositiveIntegerField(null=True, blank=True)
    remaining_month = models.PositiveIntegerField(null=True, blank=True)
    remaining_minute = models.PositiveIntegerField(null=True, blank=True)
    provider_error_code = models.CharField(max_length=80, blank=True)
    provider_trace_id = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ("-requested_at",)
        indexes = [
            models.Index(fields=("requested_at", "result"), name="api_log_month_result_idx"),
        ]

    def __str__(self):
        return f"{self.endpoint} · {self.result} · {self.requested_at:%Y-%m-%d %H:%M}"


class ActiveTrackingSession(models.Model):
    """Tracks trains currently open in a user's browser for search-triggered refresh."""

    train_number = models.CharField(max_length=20)
    journey_date = models.DateField(null=True, blank=True)
    last_viewed_at = models.DateTimeField(auto_now=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ("-last_viewed_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("train_number", "journey_date"),
                name="unique_active_tracking_train_date",
            )
        ]

    def __str__(self):
        return f"{self.train_number} ({'active' if self.is_active else 'idle'})"
