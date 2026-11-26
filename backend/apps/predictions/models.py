from django.db import models

from apps.trains.models import Train


class ModelVersion(models.Model):
    version = models.CharField(max_length=100, unique=True)
    model_type = models.CharField(max_length=80, default="RandomForestRegressor")
    metrics = models.JSONField(default=dict, blank=True)
    conformal_intervals = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.version


class ETAPrediction(models.Model):
    class Source(models.TextChoices):
        LIVE = "LIVE", "Live"
        SIMULATION = "SIMULATION", "Simulation"

    train = models.ForeignKey(
        Train,
        on_delete=models.SET_NULL,
        related_name="eta_predictions",
        null=True,
        blank=True,
    )
    train_number = models.CharField(max_length=20, db_index=True)
    station_code = models.CharField(max_length=20)
    station_name = models.CharField(max_length=120, blank=True)
    source = models.CharField(max_length=12, choices=Source.choices, db_index=True)
    simulation_session = models.ForeignKey(
        "simulation.SimulationSession",
        on_delete=models.CASCADE,
        related_name="eta_predictions",
        null=True,
        blank=True,
    )
    predicted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    predicted_delay_min = models.FloatField()
    lower_delay_min = models.FloatField(null=True, blank=True)
    upper_delay_min = models.FloatField(null=True, blank=True)
    coverage_target = models.FloatField(null=True, blank=True)
    predicted_arrival_time = models.DateTimeField(null=True, blank=True)
    actual_arrival_time = models.DateTimeField(null=True, blank=True)
    actual_delay_min = models.FloatField(null=True, blank=True)
    model_version = models.CharField(max_length=100)
    input_features = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-predicted_at",)
        indexes = [
            models.Index(fields=("train_number", "source", "-predicted_at"), name="eta_pred_train_src_idx"),
        ]

    def __str__(self):
        return f"{self.train_number} -> {self.station_code} ({self.source}): {self.predicted_delay_min}m"
