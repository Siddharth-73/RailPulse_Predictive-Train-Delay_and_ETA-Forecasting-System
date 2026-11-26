from django.contrib import admin

from .models import RecentSearch, Route, RouteStation, ScheduleStop, Station, Train, TrainSchedule


class RouteStationInline(admin.TabularInline):
    model = RouteStation
    extra = 1
    autocomplete_fields = ("station",)


class ScheduleStopInline(admin.TabularInline):
    model = ScheduleStop
    extra = 1
    autocomplete_fields = ("route_station",)


@admin.register(RouteStation)
class RouteStationAdmin(admin.ModelAdmin):
    list_display = ("route", "sequence", "station", "distance_from_previous_km")
    list_filter = ("route",)
    search_fields = ("route__name", "station__code", "station__name")
    autocomplete_fields = ("route", "station")


@admin.register(Train)
class TrainAdmin(admin.ModelAdmin):
    list_display = ("train_number", "name", "category", "is_active")
    list_filter = ("is_active", "category")
    search_fields = ("train_number", "name")


@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "state")
    search_fields = ("code", "name", "city", "state")


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("name", "origin", "destination", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "origin__code", "destination__code")
    autocomplete_fields = ("origin", "destination")
    inlines = (RouteStationInline,)


@admin.register(TrainSchedule)
class TrainScheduleAdmin(admin.ModelAdmin):
    list_display = ("train", "route", "operating_days", "effective_from", "effective_until", "is_active")
    list_filter = ("is_active",)
    search_fields = ("train__train_number", "train__name", "route__name")
    autocomplete_fields = ("train", "route")
    inlines = (ScheduleStopInline,)


@admin.register(RecentSearch)
class RecentSearchAdmin(admin.ModelAdmin):
    list_display = ("user", "query", "train_number", "searched_at")
    list_filter = ("searched_at",)
    search_fields = ("user__email", "query", "train_number")
    readonly_fields = ("searched_at",)
