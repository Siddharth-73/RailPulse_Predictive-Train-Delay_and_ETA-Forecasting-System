from django.conf import settings
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsConfiguredAdmin
from apps.predictions.models import ETAPrediction, ModelVersion
from apps.simulation.models import SimulationObservation, SimulationSession
from apps.tracking.models import APIRequestLog, ActiveTrackingSession, LiveTrainObservation
from apps.tracking.serializers import validate_train_number
from apps.tracking.services import TrackingError, get_live_train_status
from apps.trains.models import Route, Station, Train, TrainSchedule
from apps.trains.services import seed_trains_from_parquet


class AdminAnalyticsSummaryView(APIView):
    """Protected admin analytics: API usage, system activity, and prediction metrics."""

    permission_classes = (IsConfiguredAdmin,)

    def get(self, request):
        today = timezone.localdate()
        month_start = today.replace(day=1)
        next_month = (
            month_start.replace(year=month_start.year + 1, month=1)
            if month_start.month == 12
            else month_start.replace(month=month_start.month + 1)
        )
        monthly_logs = APIRequestLog.objects.filter(
            requested_at__date__gte=month_start,
            requested_at__date__lt=next_month,
        )
        monthly_used = monthly_logs.count()
        safety_limit = min(settings.RAILRADAR_MONTHLY_QUOTA, settings.RAILRADAR_QUOTA_SAFETY_LIMIT)

        daily_api_usage = list(
            monthly_logs.annotate(day=TruncDate("requested_at"))
            .values("day", "result")
            .annotate(count=Count("id"))
            .order_by("day")
        )
        daily_usage_map = {}
        for row in daily_api_usage:
            day_str = row["day"].isoformat()
            entry = daily_usage_map.setdefault(day_str, {"date": day_str, "success": 0, "error": 0, "pending": 0})
            entry[row["result"].lower()] = row["count"]

        recent_api_logs = [
            {
                "id": log.id,
                "endpoint": log.endpoint,
                "train_number": log.train_number,
                "result": log.result,
                "http_status": log.http_status,
                "response_time_ms": log.response_time_ms,
                "remaining_month": log.remaining_month,
                "provider_error_code": log.provider_error_code,
                "requested_at": log.requested_at.isoformat(),
            }
            for log in APIRequestLog.objects.all()[:20]
        ]

        active_model = ModelVersion.objects.filter(is_active=True).first()
        recent_predictions = [
            {
                "id": pred.id,
                "train_number": pred.train_number,
                "station_code": pred.station_code,
                "source": pred.source,
                "predicted_delay_min": pred.predicted_delay_min,
                "lower_delay_min": pred.lower_delay_min,
                "upper_delay_min": pred.upper_delay_min,
                "model_version": pred.model_version,
                "predicted_at": pred.predicted_at.isoformat(),
            }
            for pred in ETAPrediction.objects.all()[:15]
        ]

        return Response(
            {
                "api_usage": {
                    "month": f"{month_start:%Y-%m}",
                    "used": monthly_used,
                    "safety_limit": safety_limit,
                    "monthly_quota": settings.RAILRADAR_MONTHLY_QUOTA,
                    "remaining": max(safety_limit - monthly_used, 0),
                    "success_count": monthly_logs.filter(result=APIRequestLog.Result.SUCCESS).count(),
                    "error_count": monthly_logs.filter(result=APIRequestLog.Result.ERROR).count(),
                    "daily_series": list(daily_usage_map.values()),
                    "recent_logs": recent_api_logs,
                },
                "counts": {
                    "trains": Train.objects.filter(is_active=True).count(),
                    "stations": Station.objects.count(),
                    "routes": Route.objects.filter(is_active=True).count(),
                    "schedules": TrainSchedule.objects.filter(is_active=True).count(),
                    "users": User.objects.count(),
                    "active_users": User.objects.filter(is_active=True).count(),
                    "live_observations": LiveTrainObservation.objects.count(),
                    "active_tracking_sessions": ActiveTrackingSession.objects.filter(is_active=True).count(),
                    "simulation_sessions": SimulationSession.objects.count(),
                    "simulation_observations": SimulationObservation.objects.count(),
                    "eta_predictions": ETAPrediction.objects.count(),
                    "live_predictions": ETAPrediction.objects.filter(source=ETAPrediction.Source.LIVE).count(),
                    "simulation_predictions": ETAPrediction.objects.filter(source=ETAPrediction.Source.SIMULATION).count(),
                },
                "active_model": (
                    {
                        "version": active_model.version,
                        "model_type": active_model.model_type,
                        "metrics": active_model.metrics,
                        "conformal_intervals": active_model.conformal_intervals,
                        "created_at": active_model.created_at.isoformat(),
                    }
                    if active_model
                    else None
                ),
                "recent_predictions": recent_predictions,
                "trains": [
                    {
                        "id": t.id,
                        "train_number": t.train_number,
                        "name": t.name,
                        "category": t.category,
                        "is_active": t.is_active,
                    }
                    for t in Train.objects.all().order_by("train_number")[:50]
                ],
                "users": [
                    {
                        "id": u.id,
                        "email": u.email,
                        "role": u.role,
                        "is_active": u.is_active,
                        "date_joined": u.date_joined.isoformat(),
                    }
                    for u in User.objects.all().order_by("-date_joined")[:50]
                ],
            }
        )


class AdminSeedTrainsView(APIView):
    """Seed up to 50 real trains from local Parquet files (0 RailRadar API calls)."""

    permission_classes = (IsConfiguredAdmin,)

    def post(self, request):
        try:
            limit = int(request.data.get("limit", 50))
        except (TypeError, ValueError):
            limit = 50
        limit = max(1, min(limit, 200))
        try:
            result = seed_trains_from_parquet(limit=limit)
        except FileNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        return Response(result)


class AdminImportTrainView(APIView):
    """Import or refresh a single train from RailRadar by train number."""

    permission_classes = (IsConfiguredAdmin,)

    def post(self, request):
        raw = str(request.data.get("train_number", "")).strip()
        train_number = validate_train_number(raw)
        try:
            data = get_live_train_status(train_number)
        except TrackingError as exc:
            return Response({"detail": str(exc), "code": exc.code}, status=exc.status_code)
        return Response(data)


class AdminToggleTrainActiveView(APIView):
    permission_classes = (IsConfiguredAdmin,)

    def post(self, request, train_id):
        train = get_object_or_404(Train, pk=train_id)
        train.is_active = not train.is_active
        train.save(update_fields=("is_active", "updated_at"))
        return Response({"id": train.id, "is_active": train.is_active})


class AdminToggleUserActiveView(APIView):
    permission_classes = (IsConfiguredAdmin,)

    def post(self, request, user_id):
        user = get_object_or_404(User, pk=user_id)
        if settings.ADMIN_EMAIL and user.email.lower() == settings.ADMIN_EMAIL:
            return Response(
                {"detail": "The configured administrator account cannot be deactivated."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.is_active = not user.is_active
        user.save(update_fields=("is_active",))
        return Response({"id": user.id, "is_active": user.is_active})
