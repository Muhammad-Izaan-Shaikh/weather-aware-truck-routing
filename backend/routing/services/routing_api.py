"""Route options from OSRM (open-source routing; the public demo server by default).

OSRM often returns one or two alternatives. The brief asks for three, so when it falls short
we ask for routes forced through a point offset to either side of the straight line between
origin and destination, and keep the ones that are genuinely different and not absurdly long.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import requests

from .geo import METERS_PER_MILE, haversine_mi, offset_point

OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org")
UA = {"User-Agent": "spotter-truck-routing/1.0 (take-home assessment)"}

# Trucks do not drive at car speeds. OSRM's car profile is used for geometry, and each
# segment's time is recomputed at no more than this speed.
TRUCK_MAX_MPH = float(os.environ.get("TRUCK_MAX_MPH", "62"))
MAX_DETOUR = 1.45  # drop alternatives slower than this multiple of the fastest
MIN_DIFFERENCE = 0.25  # an alternative must have at least this share of its points away from the others


class RoutingError(Exception):
    pass


@dataclass
class Route:
    coords: list  # [(lat, lon)]
    cum_mi: list  # cumulative miles at each coordinate
    cum_s: list  # cumulative truck seconds at each coordinate
    summary: str
    via: tuple | None = None
    tags: list = field(default_factory=list)

    @property
    def distance_mi(self) -> float:
        return self.cum_mi[-1]

    @property
    def duration_s(self) -> float:
        return self.cum_s[-1]


def _fetch(points, alternatives: bool):
    path = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
    params = {
        "overview": "full",
        "geometries": "geojson",
        "annotations": "distance,duration",
        "steps": "true",
        "alternatives": "3" if alternatives else "false",
    }
    r = requests.get(f"{OSRM_URL}/route/v1/driving/{path}", params=params, headers=UA, timeout=20)
    if r.status_code == 400:
        raise RoutingError(r.json().get("message", "No route between these places."))
    r.raise_for_status()
    data = r.json()
    if data.get("code") != "Ok":
        raise RoutingError(data.get("message", "No route between these places."))
    return data["routes"]


def _to_route(raw, via=None) -> Route:
    coords = [(lat, lon) for lon, lat in raw["geometry"]["coordinates"]]
    cum_mi, cum_s = [0.0], [0.0]
    for leg in raw["legs"]:
        ann = leg["annotation"]
        for d_m, t_s in zip(ann["distance"], ann["duration"]):
            miles = d_m / METERS_PER_MILE
            truck_s = max(t_s, miles / TRUCK_MAX_MPH * 3600) if miles > 0 else t_s
            cum_mi.append(cum_mi[-1] + miles)
            cum_s.append(cum_s[-1] + truck_s)
    # Multi-leg routes repeat the via point in the geometry but not in the annotations.
    if len(cum_mi) != len(coords):
        coords = _dedupe_consecutive(coords)
    n = min(len(coords), len(cum_mi))
    return Route(coords[:n], cum_mi[:n], cum_s[:n], _road_names(raw["legs"]), via)


def _road_names(legs, keep: int = 3) -> str:
    """OSRM leg summaries look like "I 90, I 90; US 395"; keep the first few distinct roads."""
    names = []
    for leg in legs:
        for part in leg.get("summary", "").replace(";", ",").split(","):
            part = part.strip()
            if part and part not in names:
                names.append(part)
    return ", ".join(names[:keep])


def _dedupe_consecutive(coords):
    out = [coords[0]]
    for c in coords[1:]:
        if c != out[-1]:
            out.append(c)
    return out


def _share_away(route: Route, others: list[Route], tol_mi: float = 2.0) -> float:
    """Share of this route's sampled points that are more than tol_mi from every other route."""
    sample = route.coords[:: max(1, len(route.coords) // 60)]
    away = 0
    for p in sample:
        near = False
        for o in others:
            pts = o.coords[:: max(1, len(o.coords) // 400)]
            if any(abs(p[0] - q[0]) < 0.05 and haversine_mi(p, q) < tol_mi for q in pts):
                near = True
                break
        away += not near
    return away / len(sample)


def route_options(origin, dest, want: int = 3) -> list[Route]:
    """Up to `want` distinct routes, fastest first."""
    if haversine_mi(origin, dest) < 1:
        raise RoutingError("Origin and destination are the same place.")
    routes = [_to_route(r) for r in _fetch([origin, dest], alternatives=True)]
    if len(routes) < want:
        candidates = [offset_point(origin, dest, 0.5, s) for s in (0.18, -0.18, 0.32, -0.32)]
        candidates += [offset_point(origin, dest, f, s) for f, s in ((0.33, 0.22), (0.66, -0.22))]
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda v: _safe_fetch(origin, v, dest), candidates))
        fastest = min(r.duration_s for r in routes)
        for raw, via in zip(results, candidates):
            if len(routes) >= want:
                break
            if not raw:
                continue
            cand = _to_route(raw[0], via)
            if cand.duration_s > fastest * MAX_DETOUR:
                continue
            if _share_away(cand, routes) < MIN_DIFFERENCE:
                continue
            routes.append(cand)
    routes.sort(key=lambda r: r.duration_s)
    return routes[:want]


def _safe_fetch(origin, via, dest):
    try:
        return _fetch([origin, via, dest], alternatives=False)
    except (requests.RequestException, RoutingError):
        return None
