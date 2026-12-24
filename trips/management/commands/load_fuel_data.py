"""Django management command that loads the US cities and Spotter's fuel prices."""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from trips.dependencies import get_fuel_data_importer


class Command(BaseCommand):
    help = "Load the US city list and the fuel prices, replacing what is there."

    def add_arguments(self, parser):
        data = settings.BASE_DIR / "data"
        parser.add_argument("--cities", default=data / "us_cities.csv")
        parser.add_argument("--prices", default=data / "fuel-prices-for-be-assessment.csv")

    @transaction.atomic
    def handle(self, *args, **options):
        result = get_fuel_data_importer().load(options["cities"], options["prices"])

        self.stdout.write(
            self.style.SUCCESS(f"Loaded {result.cities} cities and {result.stations} stations.")
        )
        if result.unplaced:
            self.stdout.write(
                f"Left out {len(result.unplaced)} stations whose city is not in the city list:"
            )
            for town in sorted({f"{row['city']}, {row['state']}" for row in result.unplaced}):
                self.stdout.write(f"  {town}")
