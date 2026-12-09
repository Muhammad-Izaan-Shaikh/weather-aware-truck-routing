"""Turns route options + forecasts into scored, ranked trips and the corridor heatmap."""
import bisect
import datetime as dt
import math

from . import risk, weather
from .geo import bbox, downsample, interpolate
from .routing_api import Route, route_options

ROUTE_LABELS = "ABC"
MAX_MAP_POINTS = 1200
HEAT_HOURS = 48


def checkpoint_miles(total_mi: float, interval_mi: float) -> list[float]:
    """Mile 0, every interval, and the destination."""
    miles = [i * interval_mi for i in range(int(total_mi // interval_mi) + 1)]
    if total_mi - miles[-1] > 0.05:
        miles.append(total_mi)
    return miles


def coverage(miles: list[float], total_mi: float) -> list[float]:
    """Miles of road each checkpoint stands for: halfway to each neighbour. Sums to total_mi."""
    out = []
    for i, m in enumerate(miles):
        lo = 0.0 if i == 0 else (miles[i - 1] + m) / 2
        hi = total_mi if i == len(miles) - 1 else (m + miles[i + 1]) / 2
        out.append(hi - lo)
    return out


def point_at(route: Route, mile: float):
    """(lat, lon, seconds from departure) at a given mile along the route."""
    i = bisect.bisect_left(route.cum_mi, mile)
    if i <= 0:
        return (*route.coords[0], 0.0)
    if i >= len(route.cum_mi):
        return (*route.coords[-1], route.cum_s[-1])
    m0, m1 = route.cum_mi[i - 1], route.cum_mi[i]
    t = 0.0 if m1 == m0 else (mile - m0) / (m1 - m0)
    lat, lon = interpolate(route.coords[i - 1], route.coords[i], t)
    return lat, lon, route.cum_s[i - 1] + (route.cum_s[i] - route.cum_s[i - 1]) * t


def score_route(route: Route, departure: dt.datetime, load_lb: float, interval_mi: float, fc: dict) -> dict:
    miles = checkpoint_miles(route.distance_mi, interval_mi)
    cover = coverage(miles, route.distance_mi)
    checkpoints, by_level, weighted, gaps = [], [0.0] * 5, 0.0, 0
    for m, w in zip(miles, cover):
        lat, lon, secs = point_at(route, m)
        eta = departure + dt.timedelta(seconds=secs)
        f = fc.get(weather.snap(lat, lon))
        i = f.index_for(eta) if f else None
        cp = {"mile": round(m, 1), "lat": round(lat, 5), "lon": round(lon, 5), "eta": eta.isoformat(), "miles_covered": round(w, 2)}
        if i is None:
            gaps += 1
            cp.update(level=None, label="No forecast")
        else:
            wx = f.at(i)
            a = risk.assess(wx["wind_mph"], wx["rain_in"], wx["snow_in"], load_lb)
            cp.update(wx, level=a.level, label=a.label, causes=a.causes)
            by_level[a.level] += w
            weighted += a.level * w
        checkpoints.append(cp)

    scored = sum(by_level)
    worst = max((c for c in checkpoints if c["level"] is not None), key=lambda c: c["level"], default=None)
    pts = list(zip(route.coords, route.cum_s))
    pts = downsample(pts, MAX_MAP_POINTS)
    return {
        "summary": route.summary,
        "distance_mi": round(route.distance_mi, 1),
        "duration_h": round(route.duration_s / 3600, 2),
        "departure": departure.isoformat(),
        "arrival": (departure + dt.timedelta(seconds=route.duration_s)).isoformat(),
        "geometry": [[round(c[0], 5), round(c[1], 5)] for c, _ in pts],
        "geometry_t": [round(s) for _, s in pts],
        "checkpoints": checkpoints,
        "miles_by_level": {risk.LEVELS[k]: round(v, 1) for k, v in enumerate(by_level)},
        "avg_risk": round(weighted / scored, 3) if scored else None,
        "max_level": worst["level"] if worst else None,
        "worst_checkpoint": worst,
        "forecast_gaps": gaps,
    }


def rank_key(r: dict):
    """The brief's order: fewest Severe miles, fewest High miles, lowest average risk,
    shortest time. No Travel miles are worse than Severe ones, so they are compared first."""
    m = r["miles_by_level"]
    return (
        round(m["No Travel"], 1),
        round(m["Severe"], 1),
        round(m["High"], 1),
        r["avg_risk"] if r["avg_risk"] is not None else math.inf,
        r["duration_h"],
    )


def explain(best: dict, runner: dict | None) -> str:
    if runner is None:
        return "Only one route was available between these places."
    b, o = best["miles_by_level"], runner["miles_by_level"]
    name = f"Route {runner['id']}"
    if round(b["No Travel"], 1) < round(o["No Travel"], 1):
        return f"Avoids {o['No Travel'] - b['No Travel']:.0f} miles of No Travel conditions on {name}."
    if round(b["Severe"], 1) < round(o["Severe"], 1):
        return f"{o['Severe'] - b['Severe']:.0f} fewer Severe miles than {name}."
    if round(b["High"], 1) < round(o["High"], 1):
        return f"{o['High'] - b['High']:.0f} fewer High-risk miles than {name}."
    if best["avg_risk"] is not None and runner["avg_risk"] is not None and best["avg_risk"] < runner["avg_risk"]:
        return f"Same Severe and High mileage as {name}, but lower average risk ({best['avg_risk']:.2f} vs {runner['avg_risk']:.2f})."
    mins = round((runner["duration_h"] - best["duration_h"]) * 60)
    faster = f"{mins // 60}h {mins % 60:02d}m" if mins >= 60 else f"{mins} min"
    return f"Weather risk ties with {name}; this one is {faster} faster."


def plan(origin, dest, departure: dt.datetime, load_lb: float, interval_mi: float) -> dict:
    routes = route_options(origin, dest)
    sample_points = []
    for r in routes:
        for m in checkpoint_miles(r.distance_mi, interval_mi):
            lat, lon, _ = point_at(r, m)
            sample_points.append((lat, lon))
    fc = weather.forecasts(sample_points)

    scored = [score_route(r, departure, load_lb, interval_mi, fc) for r in routes]
    order = sorted(range(len(scored)), key=lambda i: rank_key(scored[i]))
    for label, i in zip(ROUTE_LABELS, range(len(scored))):
        scored[i]["id"] = label  # labels follow speed: A is the fastest
    for rank, i in enumerate(order, 1):
        scored[i]["rank"] = rank
        scored[i]["recommended"] = rank == 1
    best = scored[order[0]]
    runner = scored[order[1]] if len(order) > 1 else None
    all_pts = [tuple(p) for r in scored for p in r["geometry"]]
    return {
        "routes": scored,
        "recommendation": {"route": best["id"], "reason": explain(best, runner)},
        "bounds": bbox(all_pts),
        "inputs": {"departure": departure.isoformat(), "load_lb": load_lb, "interval_mi": interval_mi},
    }


def _mercator_y(lat):
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def _inverse_mercator(y):
    return math.degrees(2 * math.atan(math.exp(y)) - math.pi / 2)


def heatmap(bounds: dict, start: dt.datetime, load_lb: float, size: int = 14) -> dict:
    """Risk, wind, rain and snow on a size x size grid over the corridor for hours 0..48 after
    `start`. Rows are evenly spaced in Web Mercator so the image lines up with the map."""
    y0, y1 = _mercator_y(bounds["south"]), _mercator_y(bounds["north"])
    lats = [_inverse_mercator(y1 - (y1 - y0) * (r + 0.5) / size) for r in range(size)]  # north to south
    lons = [bounds["west"] + (bounds["east"] - bounds["west"]) * (c + 0.5) / size for c in range(size)]
    cells = [(lat, lon) for lat in lats for lon in lons]
    fc = weather.forecasts(cells)
    start = start.replace(minute=0, second=0, microsecond=0)
    layers = {"risk": [], "wind": [], "rain": [], "snow": []}
    for h in range(HEAT_HOURS + 1):
        when = start + dt.timedelta(hours=h)
        row = {k: [] for k in layers}
        for lat, lon in cells:
            f = fc.get(weather.snap(lat, lon))
            i = f.index_for(when) if f else None
            if i is None:
                for k in row:
                    row[k].append(None)
                continue
            wx = f.at(i)
            row["risk"].append(risk.risk_index(wx["wind_mph"], wx["rain_in"], wx["snow_in"], load_lb))
            row["wind"].append(round(wx["wind_mph"], 1))
            row["rain"].append(round(wx["rain_in"], 3))
            row["snow"].append(round(wx["snow_in"], 3))
        for k in layers:
            layers[k].append(row[k])
    return {"bounds": bounds, "rows": size, "cols": size, "start": start.isoformat(), "hours": HEAT_HOURS, "layers": layers}
