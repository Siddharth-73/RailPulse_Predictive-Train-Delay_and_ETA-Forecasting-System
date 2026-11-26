from django.db.models import Prefetch, Q
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import RouteStation, Train, TrainSchedule
from .serializers import TrainSearchSerializer


class TrainSearchView(APIView):
    """Search active trains by train number, name, route, or station code."""

    page_limit = 20

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response(
                {"detail": "Enter a train number, train name, route, or station code."},
                status=400,
            )
        if len(query) > 100:
            return Response({"detail": "Search text must be 100 characters or fewer."}, status=400)

        active_schedules = (
            TrainSchedule.objects.filter(is_active=True, route__is_active=True)
            .select_related("route__origin", "route__destination")
            .prefetch_related(
                Prefetch(
                    "route__route_stations",
                    queryset=RouteStation.objects.select_related("station").order_by("sequence"),
                )
            )
        )
        matching_trains = (
            Train.objects.filter(is_active=True)
            .filter(
                Q(train_number__icontains=query)
                | Q(name__icontains=query)
                | Q(
                    schedules__is_active=True,
                    schedules__route__is_active=True,
                    schedules__route__name__icontains=query,
                )
                | Q(
                    schedules__is_active=True,
                    schedules__route__is_active=True,
                    schedules__route__origin__code__iexact=query,
                )
                | Q(
                    schedules__is_active=True,
                    schedules__route__is_active=True,
                    schedules__route__destination__code__iexact=query,
                )
                | Q(
                    schedules__is_active=True,
                    schedules__route__is_active=True,
                    schedules__route__route_stations__station__code__iexact=query,
                )
            )
            .distinct()
            .order_by("train_number")
            .prefetch_related(Prefetch("schedules", queryset=active_schedules))
        )

        total = matching_trains.count()
        trains = matching_trains[: self.page_limit]
        return Response(
            {
                "query": query,
                "count": total,
                "results": TrainSearchSerializer(trains, many=True).data,
            }
        )
