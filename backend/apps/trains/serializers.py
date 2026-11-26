from rest_framework import serializers

from .models import Train


class TrainSearchSerializer(serializers.ModelSerializer):
    schedules = serializers.SerializerMethodField()

    class Meta:
        model = Train
        fields = ("id", "train_number", "name", "category", "schedules")

    def get_schedules(self, train):
        results = []
        for schedule in train.schedules.all():
            route = schedule.route
            route_stations = list(route.route_stations.all())
            results.append(
                {
                    "id": schedule.id,
                    "route": {
                        "id": route.id,
                        "name": route.name,
                        "origin": {
                            "code": route.origin.code,
                            "name": route.origin.name,
                        },
                        "destination": {
                            "code": route.destination.code,
                            "name": route.destination.name,
                        },
                        "station_count": len(route_stations),
                    },
                    "operating_days": schedule.operating_days,
                    "effective_from": schedule.effective_from,
                    "effective_until": schedule.effective_until,
                }
            )
        return results
