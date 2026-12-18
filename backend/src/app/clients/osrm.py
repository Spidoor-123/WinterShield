"""Road routing via the public OSRM demo server, with a straight-line fallback.

OSRM wants lon,lat; the rest of the app (and Leaflet) uses lat,lon. We convert exactly once,
here. The demo server is for light use only, so routes are cached for 24 h.
"""

from __future__ import annotations

import logging
import math

import httpx

from app import replay
from app.store import Store

log = logging.getLogger("wintershield.osrm")

OSRM_BASE = "https://router.project-osrm.org/route/v1/driving/"
ROUTE_TTL = 24 * 3600
MAX_GEOMETRY_POINTS = 400  # enough for a smooth polyline; keeps cache items and responses small
FALLBACK_DETOUR = 1.25  # roads are ~25% longer than the straight line
FALLBACK_SPEED_KMH = 50.0
USER_AGENT = "WinterShield/1.0 (hackathon project)"

LatLon = tuple[float, float]


def haversine_km(a: LatLon, b: LatLon) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def thin(points: list[list[float]], max_points: int = MAX_GEOMETRY_POINTS) -> list[list[float]]:
    """Keep every k-th vertex (always the first and last) so the polyline stays ≤ max_points."""
    if len(points) <= max_points:
        return points
    step = math.ceil((len(points) - 1) / (max_points - 1))
    out = points[::step]
    if out[-1] != points[-1]:
        out.append(points[-1])
    return out


def straight_line(origin: LatLon, dest: LatLon, n: int = 20) -> dict:
    geometry = [
        [round(origin[0] + (dest[0] - origin[0]) * i / (n - 1), 5), round(origin[1] + (dest[1] - origin[1]) * i / (n - 1), 5)]
        for i in range(n)
    ]
    distance_km = haversine_km(origin, dest) * FALLBACK_DETOUR
    return {
        "geometry": geometry,
        "distance_km": round(distance_km, 1),
        "duration_min": round(distance_km / FALLBACK_SPEED_KMH * 60),
        "source": "straight_line_fallback",
    }


def route_key(origin: LatLon, dest: LatLon) -> str:
    return f"{origin[0]:.3f},{origin[1]:.3f}>{dest[0]:.3f},{dest[1]:.3f}"


async def get_route(origin: LatLon, dest: LatLon, store: Store) -> dict:
    """Driving route as {geometry: [[lat, lon], ...], distance_km, duration_min, source}."""
    key = route_key(origin, dest)
    replayed = replay.route(key)
    if replayed:
        return replayed
    cached = store.get("ROUTE", key)
    if cached:
        return cached

    url = f"{OSRM_BASE}{origin[1]:.5f},{origin[0]:.5f};{dest[1]:.5f},{dest[0]:.5f}"
    try:
        async with httpx.AsyncClient(timeout=10.0, headers={"User-Agent": USER_AGENT}) as client:
            resp = await client.get(url, params={"overview": "full", "geometries": "geojson"})
            resp.raise_for_status()
            data = resp.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            raise ValueError(f"OSRM returned {data.get('code')}")
        r = data["routes"][0]
        coords = r["geometry"]["coordinates"]  # [lon, lat] pairs
        geometry = thin([[round(lat, 5), round(lon, 5)] for lon, lat in coords])
        route = {
            "geometry": geometry,
            "distance_km": round(r["distance"] / 1000, 1),
            "duration_min": round(r["duration"] / 60),
            "source": "osrm",
        }
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        log.warning("OSRM unavailable (%s); using straight-line fallback", exc)
        return straight_line(origin, dest)  # not cached: try OSRM again next time

    store.put("ROUTE", key, route, ttl_seconds=ROUTE_TTL)
    return route
