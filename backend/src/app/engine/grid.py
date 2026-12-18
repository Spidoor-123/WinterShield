"""North India risk grid: fog score and Indian AQI for the next 24 hours on a 1° grid.

Run every 3 hours by the GridScanFunction Lambda (EventBridge Scheduler) and stored at
`GRID#latest`; the Risk Map page only ever reads that one item.

Budget: 144 points × 2 Open-Meteo APIs = 288 location-calls per scan, ≈ 2,300 per day at one
scan every 3 hours (free tier: 10,000/day).
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime

from app.clients import openmeteo
from app.engine import timeline
from app.errors import ApiError
from app.store import Store

log = logging.getLogger("wintershield.grid")

BBOX = {"lat_min": 24.0, "lat_max": 32.0, "lon_min": 73.0, "lon_max": 88.0}
STEP = 1.0
HOURS = 24
# The grid is fetched in GMT so all points share UTC hour boundaries. Fog physics needs a
# *local* hour for its night factor; IST is used for every cell (the map is shown in IST, and
# the ±30 min error at the Pakistan/Nepal edges does not move a cell in or out of 22:00–09:00).
DISPLAY_OFFSET = 19800
GRID_PK, GRID_SK = "GRID", "latest"


def grid_points() -> list[tuple[float, float]]:
    """Cell centres, south→north then west→east: 9 latitudes × 16 longitudes = 144 points."""
    n_lat = round((BBOX["lat_max"] - BBOX["lat_min"]) / STEP) + 1
    n_lon = round((BBOX["lon_max"] - BBOX["lon_min"]) / STEP) + 1
    return [
        (BBOX["lat_min"] + i * STEP, BBOX["lon_min"] + j * STEP)
        for i in range(n_lat)
        for j in range(n_lon)
    ]


def _series(rows: list[dict], times: list[int], key: str) -> list[int | None]:
    by_t = {r["t"]: r[key] for r in rows}
    return [by_t.get(t) for t in times]


def build_grid(points: list[dict], now: int) -> dict:
    """Turn fetched point data into the compact grid document (~30 KB of JSON)."""
    per_point: list[tuple[dict, list[dict]]] = []
    for p in points:
        p = {**p, "utc_offset_seconds": DISPLAY_OFFSET}
        per_point.append((p, timeline.build_rows(p, now=now, hours=HOURS)))

    # Shared time axis: the next 24 UTC hours starting with the hour that contains `now`.
    start = now // 3600 * 3600
    times = [start + 3600 * i for i in range(HOURS)]
    out_points = []
    has_aq = False
    for p, rows in per_point:
        naqi = _series(rows, times, "naqi")
        has_aq = has_aq or any(v is not None for v in naqi)
        out_points.append({"lat": p["lat"], "lon": p["lon"], "fog": _series(rows, times, "fog"), "naqi": naqi})

    return {
        "generated_at": datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_t": now,
        "step": STEP,
        "bbox": BBOX,
        "utc_offset_seconds": DISPLAY_OFFSET,
        "times": times,
        "aq_available": has_aq,
        "points": out_points,
    }


async def scan(now: int | None = None) -> dict:
    """Fetch all grid points (3 chunks of ≤ 50, in parallel) and build the grid. Raises ApiError."""
    now = int(time.time()) if now is None else now
    pts = grid_points()
    chunks = [pts[i : i + openmeteo.CHUNK] for i in range(0, len(pts), openmeteo.CHUNK)]
    async with openmeteo.make_client() as client:
        results = await asyncio.gather(*(openmeteo.fetch_chunk(client, c, tz="GMT") for c in chunks))
    fetched = [p for chunk in results for p in chunk]
    if not any((p.get("wx") or {}).get("time") for p in fetched):
        raise ApiError(502, "upstream_unavailable", "The weather provider returned no data for the grid.")
    return build_grid(fetched, now)


async def run_grid_scan(store: Store, now: int | None = None) -> dict:
    """Scan and store at GRID#latest. On failure the previous grid stays untouched."""
    started = time.monotonic()
    try:
        grid = await scan(now)
    except ApiError as exc:
        log.warning("Grid scan failed (%s); keeping the previous grid", exc.message)
        return {"ok": False, "error": exc.code, "kept_previous": store.get(GRID_PK, GRID_SK) is not None}
    store.put(GRID_PK, GRID_SK, grid)
    took = round(time.monotonic() - started, 1)
    log.info("Grid scan stored %d points in %.1f s", len(grid["points"]), took)
    return {"ok": True, "points": len(grid["points"]), "generated_at": grid["generated_at"], "seconds": took}


async def latest_grid(store: Store, max_age_s: int, now: int | None = None) -> dict:
    """The stored grid; computed on demand if missing or older than `max_age_s` (scheduler down,
    or local dev where there is no scheduler). A failed refresh serves the old grid instead."""
    now = int(time.time()) if now is None else now
    grid = store.get(GRID_PK, GRID_SK)
    if grid and now - int(grid.get("generated_t", 0)) <= max_age_s:
        return grid
    try:
        fresh = await scan(now)
    except ApiError:
        if grid:
            log.warning("Grid refresh failed; serving the grid from %s", grid.get("generated_at"))
            return grid
        raise
    store.put(GRID_PK, GRID_SK, fresh)
    return fresh
