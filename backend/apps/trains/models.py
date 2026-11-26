from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


class Train(models.Model):
    train_number = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("train_number",)
        indexes = [models.Index(fields=("name",), name="train_name_idx")]

    def __str__(self):
        return f"{self.train_number} — {self.name}"


class Station(models.Model):
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=(MinValueValidator(-90), MaxValueValidator(90)),
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=(MinValueValidator(-180), MaxValueValidator(180)),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "code")
        indexes = [models.Index(fields=("name",), name="station_name_idx")]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Route(models.Model):
    name = models.CharField(max_length=150)
    origin = models.ForeignKey(Station, on_delete=models.PROTECT, related_name="origin_routes")
    destination = models.ForeignKey(Station, on_delete=models.PROTECT, related_name="destination_routes")
    stations = models.ManyToManyField(Station, through="RouteStation", related_name="routes")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(fields=("name", "origin", "destination"), name="unique_route_endpoints")
        ]

    def __str__(self):
        return f"{self.name}: {self.origin.code} → {self.destination.code}"


class RouteStation(models.Model):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="route_stations")
    station = models.ForeignKey(Station, on_delete=models.PROTECT, related_name="route_visits")
    sequence = models.PositiveSmallIntegerField(validators=(MinValueValidator(1),))
    distance_from_previous_km = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
        validators=(MinValueValidator(0),),
        help_text="Rail distance from the preceding route station, when known.",
    )

    class Meta:
        ordering = ("route_id", "sequence")
        constraints = [
            models.UniqueConstraint(fields=("route", "sequence"), name="unique_route_station_sequence"),
            models.UniqueConstraint(fields=("route", "station"), name="unique_station_per_route"),
        ]

    def __str__(self):
        return f"{self.route.name} · {self.sequence}. {self.station.code}"


class TrainSchedule(models.Model):
    train = models.ForeignKey(Train, on_delete=models.PROTECT, related_name="schedules")
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="schedules")
    # Seven characters Monday through Sunday; 1 means the train runs that day.
    operating_days = models.CharField(
        max_length=7,
        default="1111111",
        validators=(RegexValidator(r"^[01]{7}$", "Enter exactly seven 0/1 digits, Monday through Sunday."),),
        help_text="Seven digits, Monday to Sunday; use 1 for runs and 0 for no run.",
    )
    effective_from = models.DateField(null=True, blank=True)
    effective_until = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("train__train_number", "route__name")
        indexes = [models.Index(fields=("train", "is_active"), name="schedule_train_active_idx")]

    def __str__(self):
        return f"{self.train.train_number} · {self.route.name}"


class ScheduleStop(models.Model):
    schedule = models.ForeignKey(TrainSchedule, on_delete=models.CASCADE, related_name="stops")
    route_station = models.ForeignKey(RouteStation, on_delete=models.PROTECT, related_name="schedule_stops")
    scheduled_arrival = models.TimeField(null=True, blank=True)
    scheduled_departure = models.TimeField(null=True, blank=True)
    arrival_day_offset = models.PositiveSmallIntegerField(default=0)
    departure_day_offset = models.PositiveSmallIntegerField(default=0)
    is_stop = models.BooleanField(default=True)

    class Meta:
        ordering = ("route_station__sequence",)
        constraints = [
            models.UniqueConstraint(fields=("schedule", "route_station"), name="unique_schedule_route_stop")
        ]

    def __str__(self):
        return f"{self.schedule.train.train_number} · {self.route_station.station.code}"


class RecentSearch(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recent_searches",
    )
    query = models.CharField(max_length=100)
    train = models.ForeignKey(
        Train,
        on_delete=models.SET_NULL,
        related_name="recent_searches",
        null=True,
        blank=True,
    )
    train_number = models.CharField(max_length=10, blank=True)
    searched_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ("-searched_at",)
        indexes = [
            models.Index(fields=("user", "-searched_at"), name="recent_search_user_idx"),
        ]

    def __str__(self):
        return f"{self.user_id}: {self.query}"
