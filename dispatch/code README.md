## Setup

```bash
git clone 
cd hotel-battery
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Add your renewables.ninja API token to `dispatch/management/commands/load_data.py`:
```python
NINJA_TOKEN = 'your_token_here'
```

Then run:
```bash
python manage.py migrate
python manage.py load_data
python manage.py run_dispatch
python manage.py runserver
```

Open `http://127.0.0.1:8000/reports/weekly/` or localhost_ip/reports/weekly

---

## Data Sources

Fetched Data from the renewables.ninja MERRA-2 dataset for Limassol (lat 34.684, lon 33.037). Parameters: 200 kWp system 
10% system loss, 30° tilt, south-facing (azimuth 180°).

The API returns hourly data. We resample to 15-minute intervals using line interpolation

I chose the week 10-17 of July, mainly because juy is usualy the hottest month and all of the data from 2024 have been uploaded to the dataset

## Hotel load

I didn't find a clean 15-minute dataset for any hotel in Limassol, nor in Cyprus is general, so the load curve was synthesized with the following assumptions

- **Overnight base (00:00–07:00):** 60 kW — always-on systems (fridges,
  servers, pool pumps, security lighting).
- **Morning ramp (07:00–10:00):** Linear ramp from 60 kW to 140 kW as
  kitchen, laundry, and guest activity begins.
- **Midday peak (10:00–18:00):** Sinusoidal curve peaking at 180 kW
  (weekdays) or 200 kW (weekends) driven by air conditioning. Cyprus in
  July regularly exceeds 35°C; AC dominates commercial load.
- **Evening wind-down (18:00–23:00):** Linear drop from 140 kW to 80 kW
  as outside temperature falls.
- **Late night (23:00–00:00):** 80 kW plateau.
- **Noise:** ±5% random variation per interval (fixed seed 42 for
  reproducibility).

The weekly peak hits about 200 kW on weekend afternoons, which is consistent with the brief. Shape validated qualitatively against Department of Energy Commercial Reference Building large hotel profiles.

### Grid prices — EAC-style TOU tariff
Two-rate tariff modelled on EAC Code 02:
- Day 09:00–23:00: €0.30/kWh
- Night 23:00–09:00: €0.15/kWh

## Dispatch policy

Greedy rule-based policy, evaluated at each 15-minute interval:

1. Solar covers load directly (free energy, always preferred).
2. Surplus solar charges the battery (up to 95% SoC, capped at 200 kW).
3. During day rate (€0.30): discharge battery to avoid expensive grid draw.
4. During night rate (€0.15): charge from grid at up to 50 kW to prepare
   for next day's peak.
5. Grid covers any remaining unmet load.
6. Surplus solar the battery cannot absorb is curtailed (Cyprus commercial
   net metering is restricted — no grid export).

Round-trip efficiency: 88% applied on the charge side.
SoC bounds: 10% minimum (protects battery health), 95% maximum (reduces
degradation from sustained full charge).


## Results (July 2024)

| Metric | Value |
|---|---|
| Weekly saving | €408 |
| Annualised saving (est.) | ~€21,000 |
| Solar self-consumption | 92.7% |
| Total charged | 2,572 kWh |
| Total discharged | 2,380 kWh |


## Tests

```bash
python manage.py test dispatch
```

8 unit tests covering: solar covers load, surplus charges battery,
full battery curtails, day-rate discharge, night-rate grid charge,
SoC bounds, and positive saving.

## What I'd build next

- **Real EAC commercial tariff:** The brief mentions EAC's PDFs are partly
  in Greek and sometimes geo-blocked. With more time I'd parse the PDF and
  model the actual commercial rate structure, which likely has demand charges
  on top of energy charges — this would significantly change the dispatch
  strategy.
- **LP optimiser:** The greedy policy is fast and explainable but suboptimal.
  A linear programme (PuLP or scipy) with a day-ahead solar and load forecast
  would find the globally optimal dispatch schedule.

## What surprised me

To be fully honest, I've never used Django before so this was my first interaction with it but I found it to be very easy to understand. About the project, I found everything to be very interesting especially because it was about a hotel based in limassol, which is where i grew. 

In all honesty this was never something i would think about doing on my own, but I loved the fact that this was a sort of real world application of the things they teach us at university

Overall I found this to be a very interesting and even fun expirience, and it made me want to work at your company even more, mainly because of the fact that this project (and the energy fiels in general) have peaked my interest.


## How I used AI

I used Claude and gave it the following prompt at the beginning of the conversation 

"
a company send me a take home problem as part of my internship application. The project is in Django (Python), ive never worked with django but I have worked with python (Qiskit mainly), I want you to act like a senior dev who was tasked with both advising me as well as helping and training me, the result will impact your job. Your task is to work along side me and walk me through solving it explaining things along the way (in a way that maximizes learning efficiency).
"

Claude helped me gain an understanding of how django works, and while I still dont fully understand everything about it this project made me want to learn more.

## Time taken

About 3.5 hours spread accross 2 days, due to exam preperations

