import datetime as dt
import json

import requests
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .services import geocode, planner
from .services.routing_api import RoutingError
from .services.weather import FORECAST_DAYS, WeatherError

INTERVALS = (10, 25, 50)
MAX_LOAD_LB = 120_000


def _bad(msg, status=400):
    return JsonResponse({"error": msg}, status=status)


def _place(v):
    try:
        return float(v["lat"]), float(v["lon"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Pick the place from the suggestions list.")


def _departure(v):
    try:
        d = dt.datetime.fromisoformat(v)
    except (TypeError, ValueError):
        raise ValueError("Departure must be a date and time.")
    if d.tzinfo is None:
        raise ValueError("Departure needs a time zone offset.")
    now = dt.datetime.now(dt.timezone.utc)
    if d < now - dt.timedelta(hours=1):
        raise ValueError("Departure is in the past.")
    if d > now + dt.timedelta(days=FORECAST_DAYS - 2):
        raise ValueError(f"Forecasts reach {FORECAST_DAYS} days ahead; pick a departure within {FORECAST_DAYS - 2} days.")
    return d.astimezone(dt.timezone.utc)


@require_GET
def health(request):
    return JsonResponse({"ok": True})


@require_GET
def places(request):
    q = request.GET.get("q", "").strip()
    if len(q) < 2:
        return JsonResponse({"results": []})
    try:
        return JsonResponse({"results": geocode.search(q)})
    except requests.RequestException:
        return _bad("Place search is unavailable right now.", 502)


@csrf_exempt
@require_POST
def plan(request):
    try:
        body = json.loads(request.body or "{}")
        origin, dest = _place(body.get("origin")), _place(body.get("destination"))
        departure = _departure(body.get("departure"))
        load = float(body.get("load_lb", 0))
        if not 0 < load <= MAX_LOAD_LB:
            raise ValueError(f"Load must be between 1 and {MAX_LOAD_LB:,} lb.")
        interval = float(body.get("interval_mi", 25))
        if interval not in INTERVALS:
            raise ValueError("Checkpoint spacing must be 10, 25 or 50 miles.")
    except (ValueError, json.JSONDecodeError) as e:
        return _bad(str(e))

    try:
        result = planner.plan(origin, dest, departure, load, interval)
    except RoutingError as e:
        return _bad(str(e), 422)
    except WeatherError as e:
        return _bad(str(e), 502)
    except requests.RequestException:
        return _bad("The routing service did not answer. Try again in a moment.", 502)
    return JsonResponse(result)


@csrf_exempt
@require_POST
def heatmap(request):
    try:
        body = json.loads(request.body or "{}")
        b = {k: float(body["bounds"][k]) for k in ("south", "west", "north", "east")}
        start = _departure(body.get("start"))
        load = float(body.get("load_lb", 0))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as e:
        return _bad(f"Bad heatmap request: {e}")
    try:
        return JsonResponse(planner.heatmap(b, start, load))
    except WeatherError as e:
        return _bad(str(e), 502)
