"""
dispatch/engine.py

Battery dispatch simulation for the Limassol hotel.

Greedy policy:
  1. Solar covers load first (free energy).
  2. Surplus solar charges the battery (up to 95% SoC).
  3. During day rate: discharge battery to avoid expensive grid electricity.
  4. During night rate: charge from cheap grid electricity ready for tomorrow.
  5. Grid covers whatever remains.
  6. If battery is full and solar still surplus — curtail it.

Constraints:
  - SoC between 10% and 95%.
  - Charge/discharge power capped at 200 kW.
  - Round-trip efficiency 88% applied on charge side.
  - No grid export.
"""

from dispatch.models import SolarReading, LoadReading, GridPrice, DispatchInterval

# Battery specifications
BATTERY_CAPACITY_KWH = 400.0   # total usable capacity
BATTERY_MAX_POWER_KW = 200.0   # max charge or discharge rate
SOC_MIN = 0.10                 # never drain below 10%
SOC_MAX = 0.95                 # never charge above 95%
ROUNDTRIP_EFF = 0.88           # 88% round trip efficiency
INTERVAL_H = 0.25              # 15 minutes = 0.25 hours


def run_dispatch(initial_soc: float = 0.50) -> None:
    """
    Run the dispatch simulation over all intervals in the database.
    Clears existing DispatchInterval rows first, then writes one row
    per interval with all power flows and costs.

    Args:
        initial_soc: Starting state of charge as a fraction (0.0 to 1.0).
    """
    DispatchInterval.objects.all().delete()

    solar_qs = list(SolarReading.objects.all())
    load_qs = list(LoadReading.objects.all())
    price_qs = list(GridPrice.objects.all())

    if not solar_qs:
        raise ValueError("No solar data found. Run load_data first.")

    soc = initial_soc
    results = []

    for solar, load, price in zip(solar_qs, load_qs, price_qs):
        solar_kw = solar.solar_power
        load_kw = load.load_power
        price_eur = price.price

        battery_kw = 0.0
        curtailed_kw = 0.0

        # How much solar is left after covering load directly?
        solar_surplus_kw = max(0.0, solar_kw - load_kw)
        # How much load is still unmet after solar?
        load_unmet_kw = max(0.0, load_kw - solar_kw)

        if solar_surplus_kw > 0:
            # Step 2: Charge battery with surplus solar
            soc_headroom = SOC_MAX - soc
            max_charge_kwh = soc_headroom * BATTERY_CAPACITY_KWH
            max_charge_kw = min(
                BATTERY_MAX_POWER_KW,
                max_charge_kwh / (INTERVAL_H * ROUNDTRIP_EFF)
            )
            charge_kw = min(solar_surplus_kw, max_charge_kw)
            battery_kw = charge_kw
            soc += (charge_kw * INTERVAL_H * ROUNDTRIP_EFF) / BATTERY_CAPACITY_KWH
            soc = min(soc, SOC_MAX)
            curtailed_kw = max(0.0, solar_surplus_kw - charge_kw)

        elif load_unmet_kw > 0 and price_eur == 0.30:
            # Step 3: Day rate — discharge battery to avoid expensive grid
            soc_available = soc - SOC_MIN
            max_discharge_kwh = soc_available * BATTERY_CAPACITY_KWH
            max_discharge_kw = min(
                BATTERY_MAX_POWER_KW,
                max_discharge_kwh / INTERVAL_H
            )
            discharge_kw = min(load_unmet_kw, max_discharge_kw)
            battery_kw = -discharge_kw
            soc -= (discharge_kw * INTERVAL_H) / BATTERY_CAPACITY_KWH
            soc = max(soc, SOC_MIN)
            load_unmet_kw -= discharge_kw

        elif price_eur == 0.15 and soc < (SOC_MAX - 0.05):
            # Step 4: Night rate — charge from cheap grid ready for tomorrow
            soc_headroom = SOC_MAX - soc
            max_charge_kwh = soc_headroom * BATTERY_CAPACITY_KWH
            max_charge_kw = min(
                50.0,  # cap at 50 kW overnight — conservative
                max_charge_kwh / (INTERVAL_H * ROUNDTRIP_EFF)
            )
            battery_kw = max_charge_kw
            soc += (max_charge_kw * INTERVAL_H * ROUNDTRIP_EFF) / BATTERY_CAPACITY_KWH
            soc = min(soc, SOC_MAX)
            load_unmet_kw += max_charge_kw  # grid covers load + charging

        # Step 5: Grid covers whatever remains
        grid_kw = max(0.0, load_unmet_kw)

        # Economics
        cost_eur = grid_kw * INTERVAL_H * price_eur
        grid_no_battery_kw = max(0.0, load_kw - solar_kw)
        cost_no_battery_eur = grid_no_battery_kw * INTERVAL_H * price_eur

        results.append(DispatchInterval(
            timestamp=solar.timestamp,
            solar_power=solar_kw,
            load_power=load_kw,
            grid_power=grid_kw,
            battery_power=battery_kw,
            curtailed_power=curtailed_kw,
            soc_pct=soc * 100,
            price=price_eur,
            cost=cost_eur,
            cost_no_battery=cost_no_battery_eur,
        ))

    DispatchInterval.objects.bulk_create(results)