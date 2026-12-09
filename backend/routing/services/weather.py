"""Hourly forecasts from Open-Meteo (free, no key), in mph and inches.

Many points are fetched per request (Open-Meteo accepts comma-separated coordinate lists).
Points are snapped to a 0.1 degree grid (about 7 miles) so nearby checkpoints share one
forecast, and results are cached for 20 minutes.
"""
import datetime as dt
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

FORECAST_URL = os.environ.get("OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")
UA = {"User-Agent": "spotter-truck-routing/1.0 (take-home assessment)"}
VARS = "wind_speed_10m,wind_gusts_10m,rain,snowfall"
FORECAST_DAYS = 7
CHUNK = 100
TTL_S = 20 * 60

_cache: dict = {}
_lock = threading.Lock()


class WeatherError(Exception):
    pass


def snap(lat: float, lon: float):
    return (round(lat, 1), round(lon, 1))


class Forecast:
    """Hourly series for one grid point; times are UTC hours."""

    def __init__(self, raw):
        h = raw["hourly"]
        self.start = dt.datetime.fromisoformat(h["time"][0]).replace(tzinfo=dt.timezone.utc)
        self.wind = h["wind_speed_10m"]
        self.gust = h["wind_gusts_10m"]
        self.rain = h["rain"]
        self.snow = h["snowfall"]

    def index_for(self, when: dt.datetime) -> int | None:
        i = round((when - self.start).total_seconds() / 3600)
        return i if 0 <= i < len(self.wind) else None

    def at(self, i: int) -> dict:
        v = lambda arr: float(arr[i]) if arr[i] is not None else 0.0
        return {"wind_mph": v(self.wind), "gust_mph": v(self.gust), "rain_in": v(self.rain), "snow_in": v(self.snow)}


def _fetch_chunk(keys):
    params = {
        "latitude": ",".join(f"{k[0]:.1f}" for k in keys),
        "longitude": ",".join(f"{k[1]:.1f}" for k in keys),
        "hourly": VARS,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "forecast_days": FORECAST_DAYS,
    }
    reason = "rate limited"
    for attempt in range(3):
        try:
            r = requests.get(FORECAST_URL, params=params, headers=UA, timeout=25)
            if r.status_code == 429:
                time.sleep(4 * (attempt + 1))
                continue
            r.raise_for_status()
            data = r.json()
            data = data if isinstance(data, list) else [data]
            return {k: Forecast(d) for k, d in zip(keys, data)}
        except requests.RequestException as e:
            reason = str(e)
            time.sleep(0.8 * (attempt + 1))
    raise WeatherError(f"Weather service unavailable ({reason}).")


def forecasts(points) -> dict:
    """{snapped (lat, lon): Forecast} for every point given."""
    keys = list(dict.fromkeys(snap(*p) for p in points))
    now = time.time()
    out, missing = {}, []
    with _lock:
        for k in keys:
            hit = _cache.get(k)
            if hit and now - hit[0] < TTL_S:
                out[k] = hit[1]
            else:
                missing.append(k)
    chunks = [missing[i : i + CHUNK] for i in range(0, len(missing), CHUNK)]
    if chunks:
        with ThreadPoolExecutor(max_workers=2) as pool:
            for got in pool.map(_fetch_chunk, chunks):
                out.update(got)
                with _lock:
                    for k, f in got.items():
                        _cache[k] = (now, f)
    return out
