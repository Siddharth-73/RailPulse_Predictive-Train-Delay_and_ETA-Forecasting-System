import re

from django.db.models import Prefetch, Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tracking.services import TrackingError, get_live_train_status
from apps.tracking.throttles import RailRadarLookupThrottle

from .models import RecentSearch, RouteStation, Train, TrainSchedule
from .serializers import TrainSearchSerializer


class TrainSearchView(APIView):
    """Search active trains by train number, name, route, or station code."""

    page_limit = 20
    throttle_classes = (RailRadarLookupThrottle,)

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
        trains = list(matching_trains[: self.page_limit])
        imported_live_status = None
        railradar_notice = ""

        # If a train number is searched and not in DB yet, auto-import it from RailRadar.
        if total == 0 and re.fullmatch(r"\d{4,5}", query):
            try:
                imported_live_status = get_live_train_status(query)
                total = matching_trains.count()
                trains = list(matching_trains[: self.page_limit])
            except TrackingError as exc:
                railradar_notice = str(exc)

        if request.user.is_authenticated and trains:
            first_train = trains[0]
            RecentSearch.objects.update_or_create(
                user=request.user,
                query=query,
                defaults={"train": first_train, "train_number": first_train.train_number},
            )
        return Response(
            {
                "query": query,
                "count": total,
                "results": TrainSearchSerializer(trains, many=True).data,
                "imported_from_railradar": imported_live_status is not None,
                "live_status": imported_live_status,
                "railradar_notice": railradar_notice,
            }
        )


class RecentSearchView(APIView):
    """Return the latest 3 recent searches for the authenticated user."""

    permission_classes = (IsAuthenticated,)
    limit = 3

    def get(self, request):
        recents = (
            RecentSearch.objects.filter(user=request.user)
            .select_related("train")
            .order_by("-searched_at")[: self.limit]
        )
        return Response(
            {
                "results": [
                    {
                        "id": item.id,
                        "query": item.query,
                        "train_number": item.train_number,
                        "train_name": item.train.name if item.train else "",
                        "searched_at": item.searched_at.isoformat(),
                    }
                    for item in recents
                ]
            }
        )
