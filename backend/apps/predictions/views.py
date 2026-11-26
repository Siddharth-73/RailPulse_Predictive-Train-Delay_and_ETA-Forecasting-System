from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import NextStationDelayInputSerializer
from .services import ModelUnavailableError, predict_next_station_delay


class NextStationDelayPredictionView(APIView):
    """Predict next-station arrival delay from current, point-in-time features."""

    def post(self, request):
        serializer = NextStationDelayInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = predict_next_station_delay(serializer.validated_data)
        except ModelUnavailableError as exc:
            return Response(
                {"detail": str(exc), "code": "eta_model_unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(result)
