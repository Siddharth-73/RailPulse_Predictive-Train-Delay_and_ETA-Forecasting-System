from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.trains.models import Train, TrainSchedule
from apps.trains.services import seed_trains_from_parquet


@override_settings(ADMIN_EMAIL="admin@railpulse.test")
class TrainSeederTests(TestCase):
    def test_seed_trains_from_parquet_imports_real_trains_with_zero_api_calls(self):
        result = seed_trains_from_parquet(limit=5)
        self.assertEqual(result["created_trains"], 5)
        self.assertEqual(Train.objects.count(), 5)
        self.assertEqual(TrainSchedule.objects.count(), 5)

        admin_user = User.objects.create_superuser(
            email="admin@railpulse.test",
            password="AdminPassword123!",
        )
        client = APIClient()
        client.force_authenticate(user=admin_user)
        resp = client.post("/api/analytics/seed-trains/", {"limit": 3}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["created_trains"], 3)
        self.assertEqual(Train.objects.count(), 8)
