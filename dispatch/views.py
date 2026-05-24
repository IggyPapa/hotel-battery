from django.shortcuts import render
from dispatch.models import DispatchInterval


def weekly_report(request):
    intervals = list(DispatchInterval.objects.all())

    if not intervals:
        return render(request, 'dispatch/weekly_report.html', {'no_data': True})

    # --- Summary numbers ---
    total_cost = sum(i.cost for i in intervals)
    total_cost_no_battery = sum(i.cost_no_battery for i in intervals)
    total_saving = total_cost_no_battery - total_cost

    total_charged_kwh = sum(
        i.battery_power * 0.25
        for i in intervals if i.battery_power > 0
    )
    total_discharged_kwh = sum(
        abs(i.battery_power) * 0.25
        for i in intervals if i.battery_power < 0
    )

    total_solar_kwh = sum(i.solar_power * 0.25 for i in intervals)
    total_curtailed_kwh = sum(i.curtailed_power * 0.25 for i in intervals)
    solar_used_kwh = total_solar_kwh - total_curtailed_kwh
    self_consumption_pct = (
        (solar_used_kwh / total_solar_kwh * 100) if total_solar_kwh > 0 else 0
    )

    # --- SoC chart data ---
    timestamps = [i.timestamp.strftime('%a %d %b %H:%M') for i in intervals]
    soc_values = [round(i.soc_pct, 1) for i in intervals]

    context = {
        'total_cost': round(total_cost, 2),
        'total_cost_no_battery': round(total_cost_no_battery, 2),
        'total_saving': round(total_saving, 2),
        'total_charged_kwh': round(total_charged_kwh, 1),
        'total_discharged_kwh': round(total_discharged_kwh, 1),
        'total_solar_kwh': round(total_solar_kwh, 1),
        'total_curtailed_kwh': round(total_curtailed_kwh, 1),
        'self_consumption_pct': round(self_consumption_pct, 1),
        'timestamps': timestamps,
        'soc_values': soc_values,
    }

    return render(request, 'dispatch/weekly_report.html', context)