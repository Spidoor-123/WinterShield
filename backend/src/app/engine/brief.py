"""Point brief: the full risk picture for one location. Shared by the API, AI layer and alerts."""

from __future__ import annotations

from datetime import UTC, datetime

from app import replay
from app.clients import openmeteo
from app.engine import risk, timeline, windows
from app.store import Store


async def point_brief(lat: float, lon: float, mode: str, store: Store, now: int | None = None) -> dict:
    now = replay.now() if now is None else now
    (point,) = await openmeteo.get_point_data([(lat, lon)], store)
    rows = timeline.build_rows(point, mode=mode, now=now)
    offset = int(point["utc_offset_seconds"])
    return assemble(lat, lon, offset, rows, now)


def assemble(lat: float, lon: float, offset: int, rows: list[dict], now: int) -> dict:
    """Turn timeline rows into the /api/risk/point response body."""
    next24 = rows[:24]
    peak = max(next24, key=lambda r: r["overall"]) if next24 else None
    driver_row = peak if peak and peak["overall"] >= 25 else (rows[0] if rows else None)
    driver_list = (
        risk.drivers(driver_row, timeline.local_hhmm(driver_row["t"], offset)) if driver_row else []
    )
    return {
        "location": {"lat": round(lat, 4), "lon": round(lon, 4), "utc_offset_seconds": offset},
        "generated_at": datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "replay": replay.info(),
        "now": rows[0] if rows else None,
        "peak_next_24h": (
            {"overall": peak["overall"], "level": peak["level"], "t": peak["t"], "dominant": peak["dominant"]}
            if peak
            else None
        ),
        "hourly": rows,
        "drivers": driver_list,
        "clear_air_window": windows.clear_air_window(rows),
        "worst_window": windows.worst_window(rows),
    }
