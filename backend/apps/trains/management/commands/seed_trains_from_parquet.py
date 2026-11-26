from django.core.management.base import BaseCommand

from apps.trains.services import seed_trains_from_parquet


class Command(BaseCommand):
    help = "Import real train schedules from local ml/data/raw/*.parquet without using RailRadar API quota."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50, help="Maximum number of new trains to import")

    def handle(self, *args, **options):
        result = seed_trains_from_parquet(limit=options["limit"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {result['created_trains']} trains from {result['source_file']} "
                f"(skipped {result['skipped_trains']} incomplete schedules)."
            )
        )
