"""Replay mode: serve a captured forecast instead of live data (demo insurance, plan §6.6).

A request with `?replay=fog-morning` or header `X-Replay: fog-morning` reads Open-Meteo data
(and the preset routes) from `fixtures/replay_fog_morning.json`, written by
`scripts/capture_replay.py`. Inside a replay request, "now" is the capture time, and departure
times the client asks for are shifted by whole days onto the capture date, so "06:00 tomorrow"
means 06:00 the day after capture.

Every response built from replay data carries `replay: {name, captured_at}` and the UI shows a
banner. Replay data is never presented as live, never cached and never emailed.
"""

from __future__ import annotations

import json
import time
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from app.errors import ApiError

FIXTURES = Path(__file__).resolve().parent / "fixtures"
REPLAYS = {"fog-morning": "replay_fog_morning.json"}
MAX_SNAP_KM = 60.0  # a request snaps to the nearest captured point within this distance
IST = timezone(timedelta(hours=5, minutes=30))

_active: ContextVar[dict | None] = ContextVar("replay", default=None)


@lru_cache
def load(name: str) -> dict | None:
    path = FIXTURES / REPLAYS[name]
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def activate(name: str):
    """Make `name` the replay for the current request. Returns a token for `deactivate`."""
    if name not in REPLAYS:
        raise ApiError(422, "unknown_replay", f"Unknown replay '{name}'. Available: {', '.join(REPLAYS)}.")
    data = load(name)
    if data is None:
        raise ApiError(404, "replay_unavailable", "This replay has not been captured on this server.")
    return _active.set(data)


def deactivate(token) -> None:
    _active.reset(token)


def current() -> dict | None:
    return _active.get()


def info() -> dict | None:
    data = current()
    return {"name": data["name"], "captured_at": data["captured_at"]} if data else None


def now() -> int:
    data = current()
    return int(data["captured_t"]) if data else int(time.time())


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    from app.clients.osrm import haversine_km  # local import: osrm imports this module

    return haversine_km(a, b)


def point(lat: float, lon: float) -> dict:
    """Captured forecast for the nearest captured point, relabelled with the requested position."""
    data = current()
    assert data is not None
    best, best_km = None, float("inf")
    for p in data["points"].values():
        d = _km((lat, lon), (p["lat"], p["lon"]))
        if d < best_km:
            best, best_km = p, d
    if best is None or best_km > MAX_SNAP_KM:
        raise ApiError(
            422,
            "outside_replay",
            "Replay data covers only the preset cities and routes. Remove ?replay=… to see live data.",
        )
    return {**best, "lat": lat, "lon": lon}


def route(key: str) -> dict | None:
    data = current()
    return (data or {}).get("routes", {}).get(key)


def grid() -> dict | None:
    data = current()
    return (data or {}).get("grid")


def shift(dt: datetime | None) -> datetime | None:
    """Move a client time onto the capture date (whole days, India time)."""
    data = current()
    if dt is None or data is None:
        return dt
    captured_day = datetime.fromtimestamp(data["captured_t"], IST).date()
    today = datetime.fromtimestamp(time.time(), IST).date()
    return dt + timedelta(days=(captured_day - today).days)
