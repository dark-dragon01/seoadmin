import csv
import os
from django.core.management.base import BaseCommand
from apps.seo.models import Location

class Command(BaseCommand):
    help = 'Import locations from CSV'

    def handle(self, *args, **kwargs):
        csv_path = os.path.join('seo_page_generation_script', 'locations.csv')

        if not os.path.exists(csv_path):
            self.stdout.write(self.style.ERROR(f'CSV not found at {csv_path}'))
            return

        locations = []
        with open(csv_path, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f)
            count = 0
            for row in reader:
                city = row.get('city', '').strip()
                state_abbr = row.get('state_abbr', '').strip()
                state = row.get('state', '').strip()
                county = row.get('county', '').strip()

                if city and state_abbr and state and county:
                    locations.append(Location(
                        city=city,
                        state=state,
                        state_abbr=state_abbr,
                        county=county
                    ))
                    count += 1

                if len(locations) >= 1000:
                    Location.objects.bulk_create(locations, ignore_conflicts=True)
                    locations = []
                    self.stdout.write(f'Processed {count} rows...')

            if locations:
                 Location.objects.bulk_create(locations, ignore_conflicts=True)

        self.stdout.write(self.style.SUCCESS('Successfully imported locations.'))
