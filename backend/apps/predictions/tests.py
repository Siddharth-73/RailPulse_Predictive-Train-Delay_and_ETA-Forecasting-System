from datetime import time

from django.test import TestCase
from rest_framework.test import APIClient

from apps.predictions.models import ETAPrediction
from apps.predictions.services import build_delay_recovery, predict_next_station_delay
from apps.trains.models import Route, RouteStation, ScheduleStop, Station, Train, TrainSchedule


class PredictionAndSimulationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.st1 = Station.objects.create(code="NDLS", name="New Delhi", latitude=28.6419, longitude=77.2194)
        self.st2 = Station.objects.create(code="AGC", name="Agra Cantt", latitude=27.1578, longitude=77.9899)
        self.st3 = Station.objects.create(code="GWL", name="Gwalior", latitude=26.2183, longitude=78.1828)
        self.route = Route.objects.create(name="NDLS-GWL", origin=self.st1, destination=self.st3)
        self.rs1 = RouteStation.objects.create(route=self.route, station=self.st1, sequence=1)
        self.rs2 = RouteStation.objects.create(route=self.route, station=self.st2, sequence=2)
        self.rs3 = RouteStation.objects.create(route=self.route, station=self.st3, sequence=3)
        self.train = Train.objects.create(train_number="12002", name="Shatabdi Express", category="SHATABDI")
        self.schedule = TrainSchedule.objects.create(train=self.train, route=self.route)
        ScheduleStop.objects.create(schedule=self.schedule, route_station=self.rs1, scheduled_departure=time(6, 0))
        ScheduleStop.objects.create(schedule=self.schedule, route_station=self.rs2, scheduled_arrival=time(8, 0), scheduled_departure=time(8, 5))
        ScheduleStop.objects.create(schedule=self.schedule, route_station=self.rs3, scheduled_arrival=time(9, 30))

    def test_delay_recovery_helper(self):
        rec = build_delay_recovery(22, 14)
        self.assertEqual(rec["minutes"], 8.0)
        self.assertEqual(rec["direction"], "recovery")

        acc = build_delay_recovery(10, 15)
        self.assertEqual(acc["minutes"], -5.0)
        self.assertEqual(acc["direction"], "additional_delay")

    def test_prediction_includes_conformal_interval(self):
        result = predict_next_station_delay(
            {
                "train_category": "SHATABDI",
                "current_departure_delay_min": 20.0,
                "scheduled_segment_minutes": 120.0,
                "next_scheduled_hour": 8,
                "day_of_week": 2,
            }
        )
        self.assertIn("predicted_arrival_delay_min", result)
        ci = result["confidence_interval"]
        self.assertIsNotNone(ci)
        self.assertEqual(ci["method"], "split_conformal")
        self.assertLess(ci["lower_delay_min"], result["predicted_arrival_delay_min"])
        self.assertGreater(ci["upper_delay_min"], result["predicted_arrival_delay_min"])

    def test_simulation_returns_prediction_recovery_and_propagation(self):
        resp = self.client.post("/api/simulations/", {"schedule_id": self.schedule.id}, format="json")
        self.assertEqual(resp.status_code, 201)
        data = resp.data
        self.assertTrue(data["prediction"]["available"])
        self.assertIsNotNone(data["prediction"]["confidence_interval"])
        self.assertIsNotNone(data["delay_recovery"])
        self.assertEqual(len(data["delay_propagation"]), 3)
        self.assertEqual(data["delay_propagation"][0]["status"], "CURRENT")
        self.assertEqual(data["delay_propagation"][1]["status"], "UPCOMING")
        self.assertIsNotNone(data["delay_propagation"][1]["predicted_delay_min"])
        self.assertTrue(ETAPrediction.objects.filter(source=ETAPrediction.Source.SIMULATION).exists())
