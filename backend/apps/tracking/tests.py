from datetime import date

from django.test import TestCase

from apps.tracking.services import _upsert_railway_records_from_railradar
from apps.trains.models import Route, Station, Train, TrainSchedule


class RailRadarAutoImportTests(TestCase):
    def test_upsert_railway_records_from_railradar_creates_train_route_stations_schedule(self):
        payload = {
            "trainNumber": "12951",
            "trainName": "Mumbai Central - New Delhi Tejas Rajdhani",
            "train": {"name": "Mumbai Central - New Delhi Tejas Rajdhani", "category": "RAJDHANI"},
            "route": [
                {
                    "sequence": 1,
                    "stationCode": "MMCT",
                    "stationName": "Mumbai Central",
                    "scheduledDeparture": "2026-11-26T17:00:00+05:30",
                    "distanceFromOriginKm": 0,
                    "latitude": 18.9696,
                    "longitude": 72.8193,
                },
                {
                    "sequence": 2,
                    "stationCode": "BRC",
                    "stationName": "Vadodara Jn",
                    "scheduledArrival": "2026-11-26T21:05:00+05:30",
                    "scheduledDeparture": "2026-11-26T21:15:00+05:30",
                    "distanceFromOriginKm": 392,
                    "latitude": 22.3106,
                    "longitude": 73.1812,
                },
                {
                    "sequence": 3,
                    "stationCode": "NDLS",
                    "stationName": "New Delhi",
                    "scheduledArrival": "2026-11-27T08:32:00+05:30",
                    "distanceFromOriginKm": 1384,
                    "latitude": 28.6419,
                    "longitude": 77.2194,
                },
            ],
        }
        train = _upsert_railway_records_from_railradar("12951", payload, date(2026, 11, 26))
        self.assertEqual(train.train_number, "12951")
        self.assertEqual(train.category, "RAJDHANI")
        self.assertEqual(Station.objects.count(), 3)
        self.assertEqual(Route.objects.count(), 1)
        schedule = TrainSchedule.objects.get(train=train)
        self.assertEqual(schedule.stops.count(), 3)
        last_stop = schedule.stops.order_by("route_station__sequence").last()
        self.assertEqual(last_stop.arrival_day_offset, 1)
