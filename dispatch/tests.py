"""
dispatch/tests.py

Unit tests for the battery dispatch engine logic.
We test the engine's behaviour in isolation by creating minimal
input data and checking the output makes physical sense.
"""

from django.test import TestCase
from datetime import datetime
import pytz

from dispatch.models import SolarReading, LoadReading, GridPrice, DispatchInterval
from dispatch.engine import run_dispatch


def make_interval(timestamp, solar_kw, load_kw, price):
    """Helper to create one row of input data."""
    tz = pytz.UTC
    ts = datetime(*timestamp, tzinfo=tz)
    SolarReading.objects.create(timestamp=ts, solar_power=solar_kw)
    LoadReading.objects.create(timestamp=ts, load_power=load_kw)
    GridPrice.objects.create(timestamp=ts, price=price)


class DispatchEngineTests(TestCase):

    def setUp(self):
        """Clear all data before each test."""
        SolarReading.objects.all().delete()
        LoadReading.objects.all().delete()
        GridPrice.objects.all().delete()
        DispatchInterval.objects.all().delete()

    def test_solar_covers_load_no_grid_needed(self):
        """When solar exceeds load, no grid draw should occur."""
        make_interval((2023, 7, 10, 12, 0), solar_kw=150.0, load_kw=100.0, price=0.30)
        run_dispatch(initial_soc=0.50)
        result = DispatchInterval.objects.first()
        self.assertEqual(result.grid_power, 0.0)
        self.assertEqual(result.cost, 0.0)

    def test_surplus_solar_charges_battery(self):
        """Surplus solar should charge the battery, not be curtailed."""
        make_interval((2023, 7, 10, 12, 0), solar_kw=150.0, load_kw=100.0, price=0.30)
        run_dispatch(initial_soc=0.50)
        result = DispatchInterval.objects.first()
        self.assertGreater(result.battery_power, 0)   # positive = charging
        self.assertEqual(result.curtailed_power, 0.0)

    def test_full_battery_causes_curtailment(self):
        """When battery is full and solar surplus exists, solar should be curtailed."""
        make_interval((2023, 7, 10, 12, 0), solar_kw=150.0, load_kw=100.0, price=0.30)
        run_dispatch(initial_soc=0.95)  # battery already full
        result = DispatchInterval.objects.first()
        self.assertGreater(result.curtailed_power, 0)
        self.assertEqual(result.battery_power, 0.0)

    def test_battery_discharges_during_day_rate(self):
        """During day rate with no solar, battery should discharge to cover load."""
        make_interval((2023, 7, 10, 20, 0), solar_kw=0.0, load_kw=100.0, price=0.30)
        run_dispatch(initial_soc=0.80)
        result = DispatchInterval.objects.first()
        self.assertLess(result.battery_power, 0)  # negative = discharging

    def test_battery_charges_from_grid_at_night(self):
        """During night rate, battery should charge from cheap grid electricity."""
        make_interval((2023, 7, 10, 2, 0), solar_kw=0.0, load_kw=60.0, price=0.15)
        run_dispatch(initial_soc=0.10)  # battery nearly empty
        result = DispatchInterval.objects.first()
        self.assertGreater(result.battery_power, 0)  # positive = charging

    def test_soc_never_exceeds_max(self):
        """SoC should never go above 95%."""
        make_interval((2023, 7, 10, 12, 0), solar_kw=200.0, load_kw=10.0, price=0.30)
        run_dispatch(initial_soc=0.94)
        result = DispatchInterval.objects.first()
        self.assertLessEqual(result.soc_pct, 95.0)

    def test_soc_never_below_min(self):
        """SoC should never go below 10%."""
        make_interval((2023, 7, 10, 20, 0), solar_kw=0.0, load_kw=200.0, price=0.30)
        run_dispatch(initial_soc=0.11)  # barely above minimum
        result = DispatchInterval.objects.first()
        self.assertGreaterEqual(result.soc_pct, 10.0)

    def test_saving_is_positive(self):
        """Battery should always save money compared to no-battery counterfactual."""
        make_interval((2023, 7, 10, 20, 0), solar_kw=0.0, load_kw=100.0, price=0.30)
        run_dispatch(initial_soc=0.80)
        result = DispatchInterval.objects.first()
        saving = result.cost_no_battery - result.cost
        self.assertGreaterEqual(saving, 0.0)