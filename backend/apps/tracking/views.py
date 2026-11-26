from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LiveTrackingQuerySerializer, validate_train_number
from .services import TrackingError, get_live_train_status


class LiveTrainStatusView(APIView):
    """Fetch live information on demand, using cache before RailRadar."""

    def get(self, request, train_number):
        train_number = validate_train_number(train_number)
        query = LiveTrackingQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        try:
            data = get_live_train_status(
                train_number,
                journey_date=query.validated_data.get("date"),
            )
        except TrackingError as exc:
            return Response(
                {"detail": str(exc), "code": exc.code},
                status=exc.status_code,
                headers={"Retry-After": "2"} if exc.code == "refresh_in_progress" else None,
            )
        return Response(data)
