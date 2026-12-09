# Weather-Aware Truck Routing

A React + Django app that compares three truck routes by forecast weather at the time the truck reaches each checkpoint, and recommends the safest one.

**Live:** https://truck-routing.13-140-148-105.sslip.io

## What it does

1. You enter origin, destination, departure time, load weight, and a checkpoint spacing (10, 25 or 50 miles).
2. The backend gets up to three distinct routes, places a checkpoint every N miles on each, works out the truck's arrival time at each checkpoint, and reads the hourly forecast for that place at that hour.
3. Each checkpoint gets a risk level from the brief's wind, rain and snow table plus the load rules. Each checkpoint stands for the road halfway to its neighbours, so a route's "miles by level" add up to its length.
4. Routes are ranked and the best one is recommended with a one-line reason.
5. The map shows all routes, the selected route coloured by risk, every checkpoint (hover for ETA, wind, gusts, rain, snow and the cause of its level), and a corridor heatmap with a 0–48 hour slider (plus play). A blue marker shows where the truck would be at the slider time.

## Risk and ranking logic

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind (mph) | < 25 | 25–34 | 35–44 | 45–54 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | > 3.0 |

- Load rules: ≥ 55 mph is No Travel for any load; 45–54 mph with > 30,000 lb is No Travel; 35–44 mph with > 40,000 lb is Severe.
- A checkpoint's level is the worst of its wind, rain and snow levels.
- Band edges: a value on a shared edge goes to the higher band (0.25 in/hr rain is High), except the top edge for rain and snow, where the brief writes "> 1.00" and "> 3.0".
- Wind uses sustained 10 m wind speed. Gusts are shown but not scored, because the brief's table gives one wind number.

**Ranking** (from the brief): fewest Severe miles, then fewest High miles, then lowest average risk, then shortest time. No Travel miles are compared before Severe miles, since they are strictly worse. The average risk is the mileage-weighted mean of levels on a 0–4 scale.

All of this lives in `backend/routing/services/risk.py` and `planner.py` and is covered by tests (`backend/routing/tests`).

## Design decisions

- **Routing:** OSRM (open source, OpenStreetMap data). OSRM's alternatives often give fewer than three routes, so the backend also asks for routes forced through a point offset to either side of the straight line, and keeps only ones that differ from the others by at least 25% of their length and take at most 1.45× the fastest time. OSRM's car profile gives the road geometry; segment times are recomputed at no more than 62 mph (`TRUCK_MAX_MPH`) so ETAs reflect a loaded truck.
- **Weather:** Open-Meteo hourly forecast (wind in mph, rain and snowfall in inches per hour). Checkpoints are snapped to a 0.1° grid (about 7 miles) so nearby checkpoints share one request, many points go in one call, and results are cached for 20 minutes.
- **Heatmap:** a 14 × 14 forecast grid over the corridor for hours 0–48 after departure, fetched once. The browser paints it into a tiny canvas that Leaflet stretches over the map, so moving the slider repaints 196 pixels instead of making network calls. Rows are spaced in Web Mercator so the grid lines up with the map. Layers: overall risk (with the load rules applied), wind, rain, snow.
- **Geocoding:** Open-Meteo's geocoder for place names (fast), Photon for street addresses. You must pick a suggestion, so a typo never routes to the wrong town.
- **Forecast horizon:** departures up to 5 days ahead; checkpoints past the forecast are marked "No forecast" and excluded from the scores.

## Run locally

```bash
# backend
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
.venv/bin/python backend/manage.py test routing
.venv/bin/python backend/manage.py runserver 8000

# frontend (dev server proxies /api to :8000)
cd frontend && npm install && npm run dev
```

Or build one container that serves both:

```bash
docker build -t truck-routing . && docker run -p 8000:8000 -e DJANGO_ALLOWED_HOSTS=localhost truck-routing
```

No API keys are needed. Optional environment variables: `OSRM_URL`, `OPEN_METEO_URL`, `TRUCK_MAX_MPH`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`.

## API

- `GET /api/places?q=Denver` – place suggestions.
- `POST /api/plan` – `{origin:{lat,lon}, destination:{lat,lon}, departure:"ISO time", load_lb, interval_mi}` → routes with checkpoints, miles by level, ranking and recommendation.
- `POST /api/heatmap` – `{bounds, start, load_lb}` → 49 hourly grids for risk, wind, rain and snow.

## Layout

```
backend/routing/services/  risk.py (rules), routing_api.py (OSRM + alternatives),
                           weather.py (Open-Meteo + cache), planner.py (checkpoints, scoring,
                           ranking, heatmap), geocode.py
backend/routing/views.py   input validation and JSON endpoints
frontend/src/components/   TripForm, PlaceInput, RouteCards, MapView, HeatControls
```
