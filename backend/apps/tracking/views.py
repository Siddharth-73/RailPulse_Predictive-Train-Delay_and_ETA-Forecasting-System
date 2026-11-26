from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LiveTrackingQuerySerializer, validate_train_number
from .services import (
    TrackingError,
    get_live_train_status,
    stop_active_tracking,
    touch_active_tracking,
)


class LiveTrainStatusView(APIView):
    """Fetch live information on demand, using cache before RailRadar."""

    def get(self, request, train_number):
        train_number = validate_train_number(train_number)
        query = LiveTrackingQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        journey_date = query.validated_data.get("date")
        try:
            data = get_live_train_status(train_number, journey_date=journey_date)
        except TrackingError as exc:
            return Response(
                {"detail": str(exc), "code": exc.code},
                status=exc.status_code,
                headers={"Retry-After": "2"} if exc.code == "refresh_in_progress" else None,
            )
        touch_active_tracking(train_number, journey_date=journey_date)
        return Response(data)


class LiveTrackingHeartbeatView(APIView):
    """Mark a train as actively viewed so background refresh stays enabled."""

    def post(self, request, train_number):
        train_number = validate_train_number(train_number)
        query = LiveTrackingQuerySerializer(data=request.data)
        query.is_valid(raise_exception=True)
        touch_active_tracking(train_number, journey_date=query.validated_data.get("date"))
        return Response({"status": "active", "train_number": train_number})


class LiveTrackingStopView(APIView):
    """Stop active viewing session so background refresh stops for this train."""

    def post(self, request, train_number):
        train_number = validate_train_number(train_number)
        query = LiveTrackingQuerySerializer(data=request.data)
        query.is_valid(raise_exception=True)
        stop_active_tracking(train_number, journey_date=query.validated_data.get("date"))
        return Response({"status": "stopped", "train_number": train_number})
