import numpy as np
import pandas as pd
import requests
from django.core.management.base import BaseCommand
from datetime import datetime
import pytz

from dispatch.models import SolarReading, LoadReading, GridPrice

NINJA_TOKEN = 'your_token_here'


class Command(BaseCommand):
    help = 'Load one week of solar, load and price data into the database'

    def handle(self, *args, **options):
        self.stdout.write('Clearing old data...')
        SolarReading.objects.all().delete()
        LoadReading.objects.all().delete()
        GridPrice.objects.all().delete()

        tz = pytz.UTC
        week_start = datetime(2024, 7, 10, 0, 0, tzinfo=tz)
        week_end = datetime(2024, 7, 17, 0, 0, tzinfo=tz)
        timestamps = pd.date_range(week_start, week_end, freq='15min', inclusive='left')

        self.stdout.write('Fetching solar data from renewables.ninja...')
        solar_15 = self._fetch_solar(week_start, week_end, timestamps)

        self.stdout.write('Generating hotel load...')
        load_15 = self._generate_load(timestamps)

        self.stdout.write('Generating grid prices...')
        prices_15 = self._generate_prices(timestamps)

        self.stdout.write('Saving to database...')
        SolarReading.objects.bulk_create([
            SolarReading(timestamp=ts.to_pydatetime(), solar_power=float(kw))
            for ts, kw in zip(timestamps, solar_15)
        ])
        LoadReading.objects.bulk_create([
            LoadReading(timestamp=ts.to_pydatetime(), load_power=float(kw))
            for ts, kw in zip(timestamps, load_15)
        ])
        GridPrice.objects.bulk_create([
            GridPrice(timestamp=ts.to_pydatetime(), price=float(p))
            for ts, p in zip(timestamps, prices_15)
        ])

        self.stdout.write(self.style.SUCCESS(
            f'Done. {len(timestamps)} intervals loaded.'
        ))

    def _fetch_solar(self, week_start, week_end, timestamps):
        params = {
            'lat': 34.684,
            'lon': 33.037,
            'date_from': '2024-07-01',
            'date_to': '2024-07-31',
            'dataset': 'merra2',
            'capacity': 200,
            'system_loss': 0.1,
            'tracking': 0,
            'tilt': 30,
            'azim': 180,
            'format': 'json',
            'local_time': 'false',
            'raw': 'false',
        }
        r = requests.get(
            'https://www.renewables.ninja/api/data/pv',
            params=params,
            headers={'Authorization': f'Token  5050c31e1ef93ebbab0f5fdd9dcb7025765253ea '},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()['data']

        hourly = pd.Series(
            {datetime.fromtimestamp(int(k) / 1000, tz=pytz.UTC): v['electricity']
             for k, v in data.items()}
        ).sort_index()

        hourly = hourly[week_start:week_end]
        hourly = hourly.reindex(hourly.index.union(timestamps))
        solar_15 = hourly.interpolate(method='time').reindex(timestamps)
        return solar_15.clip(lower=0).values

    def _generate_load(self, timestamps):
        load = []
        rng = np.random.default_rng(42)
        for ts in timestamps:
            hour = ts.hour + ts.minute / 60
            is_weekend = ts.dayofweek >= 5
            if hour < 7:
                base = 60
            elif hour < 10:
                base = 60 + (hour - 7) / 3 * 80
            elif hour < 18:
                peak = 200 if is_weekend else 180
                base = 140 + (peak - 140) * np.sin(np.pi * (hour - 10) / 8)
            elif hour < 23:
                base = 140 - (hour - 18) / 5 * 60
            else:
                base = 80
            noise = rng.uniform(0.95, 1.05)
            load.append(base * noise)
        return np.array(load)

    def _generate_prices(self, timestamps):
        prices = []
        for ts in timestamps:
            if 9 <= ts.hour < 23:
                prices.append(0.30)
            else:
                prices.append(0.15)
        return prices