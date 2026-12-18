"""Open-Meteo clients: forecast + air quality (multi-location, cached) and geocoding.

Free tier = 10,000 calls/day, one call per *location*, so everything is cached (30 min) and a
429 / outage falls back to the last cached value even if it is past its TTL.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from app import replay
from app.errors import ApiError
from app.store import Store

log = logging.getLogger("wintershield.openmeteo")

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

HOURLY_WX = (
    "temperature_2m,relative_humidity_2m,dew_point_2m,apparent_temperature,"
    "precipitation,cloud_cover,visibility,wind_speed_10m,weather_code"
)
HOURLY_AQ = "pm2_5,pm10"
CHUNK = 50  # max locations per multi-location call
WX_TTL = 30 * 60
USER_AGENT = "WinterShield/1.0 (hackathon project)"

Point = tuple[float, float]


def key_for(lat: float, lon: float) -> str:
    return f"{lat:.2f},{lon:.2f}"


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=10.0, headers={"User-Agent": USER_AGENT})


async def _get_json(client: httpx.AsyncClient, url: str, params: dict[str, Any]) -> Any:
    """GET with one retry on network errors / 5xx. 429 is not retried (daily limit)."""
    last: Exception | None = None
    for attempt in range(2):
        try:
            resp = await client.get(url, params=params)
            if resp.status_code == 429:
                raise ApiError(503, "rate_limited", "The weather data provider is rate limiting us. Try again shortly.")
            if resp.status_code >= 500:
                raise httpx.HTTPStatusError("server error", request=resp.request, response=resp)
            resp.raise_for_status()
            return resp.json()
        except ApiError:
            raise
        except (httpx.HTTPError, ValueError) as exc:
            last = exc
            if attempt == 0:
                await asyncio.sleep(0.3)
    raise ApiError(502, "upstream_unavailable", "Weather data is temporarily unavailable.") from last


def _as_list(payload: Any) -> list[dict]:
    """Open-Meteo returns an object for one location and an array for several. Normalize."""
    return payload if isinstance(payload, list) else [payload]


async def fetch_chunk(client: httpx.AsyncClient, pts: list[Point], tz: str = "auto") -> list[dict]:
    """One multi-location forecast + air-quality fetch (≤ CHUNK points), without caching.

    `tz="auto"` gives each point its own timezone, so hourly times fall on *local* hour
    boundaries (India :30 UTC, Nepal :15 UTC). The grid scan passes "GMT" so every point
    shares the same UTC hour boundaries.
    """
    common = {
        "latitude": ",".join(f"{p[0]:.2f}" for p in pts),
        "longitude": ",".join(f"{p[1]:.2f}" for p in pts),
        "forecast_days": 3,
        "timezone": tz,
        "timeformat": "unixtime",
    }
    wx_res, aq_res = await asyncio.gather(
        _get_json(client, FORECAST_URL, {**common, "hourly": HOURLY_WX}),
        _get_json(client, AIR_QUALITY_URL, {**common, "hourly": HOURLY_AQ}),
        return_exceptions=True,
    )
    if isinstance(wx_res, BaseException):
        raise wx_res
    wx_list = _as_list(wx_res)
    # Air quality is optional: if it fails we still return weather (PM values become null).
    aq_list: list[dict] = [{} for _ in pts]
    if isinstance(aq_res, BaseException):
        log.warning("Air quality fetch failed: %s", aq_res)
    else:
        aq_list = _as_list(aq_res)

    now = int(time.time())
    out: list[dict] = []
    for i, (lat, lon) in enumerate(pts):
        wx = wx_list[i] if i < len(wx_list) else {}
        aq = aq_list[i] if i < len(aq_list) else {}
        out.append(
            {
                "lat": lat,
                "lon": lon,
                "utc_offset_seconds": int(wx.get("utc_offset_seconds", 0)),
                "wx": wx.get("hourly", {}),
                "aq": aq.get("hourly", {}),
                "fetched_at": now,
            }
        )
    return out


async def get_point_data(points: list[Point], store: Store) -> list[dict]:
    """Forecast + air quality for each point (rounded to 2 dp), in the order requested.

    Cache hit → no network. On upstream failure, stale cache is served; if there is none the
    request fails with a 502/503 ApiError.
    """
    rounded = [(round(lat, 2), round(lon, 2)) for lat, lon in points]
    if replay.current():  # captured data, never cached and never mixed with live data
        return [replay.point(*pt) for pt in rounded]
    result: dict[str, dict] = {}
    missing: list[Point] = []
    for pt in dict.fromkeys(rounded):  # unique, order-preserving
        cached = store.get("WX", key_for(*pt))
        if cached:
            result[key_for(*pt)] = cached
        else:
            missing.append(pt)

    if missing:
        async with make_client() as client:
            for start in range(0, len(missing), CHUNK):
                chunk = missing[start : start + CHUNK]
                is_stale = False
                try:
                    fetched = await fetch_chunk(client, chunk)
                except ApiError:
                    stale = [store.get("WX", key_for(*pt), allow_expired=True) for pt in chunk]
                    if not all(stale):
                        raise
                    log.warning("Serving stale weather data for %d points", len(chunk))
                    fetched = [s for s in stale if s]
                    is_stale = True
                for item in fetched:
                    k = key_for(item["lat"], item["lon"])
                    result[k] = item
                    if not is_stale:  # never refresh the TTL of data we only served as a fallback
                        store.put("WX", k, item, ttl_seconds=WX_TTL)
    return [result[key_for(*pt)] for pt in rounded]


async def geocode(query: str, count: int = 6) -> list[dict]:
    """Place search. Indian results first (stable order otherwise)."""
    async with make_client() as client:
        data = await _get_json(
            client, GEOCODING_URL, {"name": query, "count": count, "language": "en", "format": "json"}
        )
    results = data.get("results") or []
    places = [
        {
            "name": r.get("name", ""),
            "admin1": r.get("admin1"),
            "country": r.get("country"),
            "country_code": r.get("country_code"),
            "lat": r["latitude"],
            "lon": r["longitude"],
        }
        for r in results
        if "latitude" in r and "longitude" in r
    ]
    places.sort(key=lambda p: 0 if p.get("country_code") == "IN" else 1)
    return places[:count]
