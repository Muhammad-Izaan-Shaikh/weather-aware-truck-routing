"""Small geometry helpers. Coordinates are (lat, lon) tuples in degrees."""
import math

EARTH_MI = 3958.7613
METERS_PER_MILE = 1609.344


def haversine_mi(a, b) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_MI * math.asin(math.sqrt(h))


def offset_point(origin, dest, frac_along: float, frac_side: float):
    """A point frac_along of the way from origin to dest, pushed sideways by frac_side of the
    straight-line distance (positive = left of travel). Used to coax alternative routes."""
    lat = origin[0] + (dest[0] - origin[0]) * frac_along
    lon = origin[1] + (dest[1] - origin[1]) * frac_along
    # Work in a local equirectangular frame so "sideways" is perpendicular on the ground.
    k = math.cos(math.radians(lat))
    dx, dy = (dest[1] - origin[1]) * k, dest[0] - origin[0]
    return (lat + dx * frac_side, lon - dy * frac_side / k)


def interpolate(a, b, t: float):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def downsample(coords, max_points: int):
    """Keep the first and last point and an even stride in between (for the map payload)."""
    if len(coords) <= max_points:
        return list(coords)
    step = (len(coords) - 1) / (max_points - 1)
    return [coords[round(i * step)] for i in range(max_points)]


def bbox(points, pad: float = 0.25):
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    s, n, w, e = min(lats), max(lats), min(lons), max(lons)
    dl, dn = (n - s) * pad + 0.2, (e - w) * pad + 0.2
    return {"south": s - dl, "west": w - dn, "north": n + dl, "east": e + dn}
