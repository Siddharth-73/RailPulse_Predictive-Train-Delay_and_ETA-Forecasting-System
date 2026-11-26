from django.contrib import admin

from .models import ETAPrediction, ModelVersion


@admin.register(ModelVersion)
class ModelVersionAdmin(admin.ModelAdmin):
    list_display = ("version", "model_type", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("version", "model_type")
    readonly_fields = ("created_at",)


@admin.register(ETAPrediction)
class ETAPredictionAdmin(admin.ModelAdmin):
    list_display = (
        "train_number",
        "station_code",
        "source",
        "predicted_delay_min",
        "lower_delay_min",
        "upper_delay_min",
        "model_version",
        "predicted_at",
    )
    list_filter = ("source", "model_version", "predicted_at")
    search_fields = ("train_number", "station_code", "station_name")
    readonly_fields = tuple(field.name for field in ETAPrediction._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
