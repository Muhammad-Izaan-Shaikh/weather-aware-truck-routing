"""Place search. Open-Meteo's geocoder (fast, place names) answers first; Photon (OpenStreetMap,
handles street addresses) is tried for queries with numbers or when the first finds nothing."""
import os
import re
from functools import lru_cache

import requests

OPEN_METEO_GEO = os.environ.get("OPEN_METEO_GEO_URL", "https://geocoding-api.open-meteo.com/v1/search")
PHOTON_URL = os.environ.get("PHOTON_URL", "https://photon.komoot.io/api/")
UA = {"User-Agent": "spotter-truck-routing/1.0 (take-home assessment)"}

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming",
}
ABBR = {v: k for k, v in US_STATES.items()}


def _open_meteo(q: str, limit: int) -> list[dict]:
    name, _, region = q.partition(",")
    region = region.strip()
    want = US_STATES.get(region.upper(), region).lower()
    r = requests.get(OPEN_METEO_GEO, params={"name": name.strip(), "count": 20, "language": "en"}, headers=UA, timeout=6)
    r.raise_for_status()
    out = []
    for p in r.json().get("results", []) or []:
        admin = p.get("admin1", "")
        if want and want not in admin.lower() and want not in p.get("country", "").lower() and want != p.get("country_code", "").lower():
            continue
        state = ABBR.get(admin, admin) if p.get("country_code") == "US" else admin
        label = ", ".join(x for x in (p["name"], state, p.get("country_code")) if x)
        out.append({"label": label, "lat": p["latitude"], "lon": p["longitude"]})
        if len(out) >= limit:
            break
    return out


def _photon_label(p: dict) -> str:
    name = p.get("name") or " ".join(x for x in (p.get("housenumber"), p.get("street")) if x)
    parts = [name, p.get("city") if p.get("city") != name else None, p.get("state"), p.get("countrycode")]
    return ", ".join(x for x in parts if x)


def _photon(q: str, limit: int) -> list[dict]:
    r = requests.get(PHOTON_URL, params={"q": q, "limit": limit, "lang": "en"}, headers=UA, timeout=6)
    r.raise_for_status()
    out = []
    for f in r.json().get("features", []):
        lon, lat = f["geometry"]["coordinates"]
        label = _photon_label(f["properties"])
        if label:
            out.append({"label": label, "lat": lat, "lon": lon})
    return out


@lru_cache(maxsize=512)
def _search(q: str, limit: int) -> tuple:
    results, failures = [], 0
    order = (_photon, _open_meteo) if re.search(r"\d", q) else (_open_meteo, _photon)
    for source in order:
        try:
            results = source(q, limit)
        except requests.RequestException:
            failures += 1
            continue
        if results:
            break
    if failures == len(order):
        raise requests.ConnectionError("No place search service answered.")
    seen, out = set(), []
    for r in results:
        if r["label"] not in seen:
            seen.add(r["label"])
            out.append(r)
    return tuple(out)


def search(q: str, limit: int = 6) -> list[dict]:
    return list(_search(q.strip(), limit))
