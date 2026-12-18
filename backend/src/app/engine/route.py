"""Route Guard: resample a road route and scan departure times for the lowest fog/frost risk.

For each candidate departure we estimate when the vehicle passes each sample point (linear in
distance), look up that point's forecast hour, and score the road risk there. A route's risk
blends its worst stretches (p90) with the average, so one bad patch counts but doesn't dominate.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta, timezone
from statistics import mean

from app import replay
from app.clients import openmeteo, osrm
from app.engine import risk, timeline
from app.errors import ApiError
from app.models import RouteRequest
from app.store import Store

DURATION_MULT = {"car": 1.0, "two_wheeler": 1.1, "truck": 1.25, "bus": 1.2}
MAX_SAMPLES = 20
MIN_SPACING_KM = 5.0
MAX_ROUTE_KM = 1500.0

LatLon = tuple[float, float]


# --------------------------------------------------------------------------- geometry


def resample(geometry: list[list[float]], distance_km: float | None = None) -> list[dict]:
    """Points at equal along-track spacing: spacing = max(total/15, 5 km), at most 20, endpoints included.

    Each sample has `km` (scaled to the route's reported distance) and `gi`, the index of the last
    geometry vertex at or before it, so the map can cut the polyline into per-sample segments.
    """
    if len(geometry) < 2:
        raise ValueError("route geometry needs at least two points")
    cum = [0.0]
    for a, b in zip(geometry, geometry[1:], strict=False):
        cum.append(cum[-1] + osrm.haversine_km((a[0], a[1]), (b[0], b[1])))
    poly_km = cum[-1]
    total_km = distance_km if distance_km else poly_km
    if poly_km <= 0:
        p = geometry[0]
        return [{"lat": p[0], "lon": p[1], "km": 0.0, "gi": 0}, {"lat": p[0], "lon": p[1], "km": 0.0, "gi": 0}]

    spacing = max(total_km / 15.0, MIN_SPACING_KM)
    n_segments = min(MAX_SAMPLES - 1, max(1, math.ceil(total_km / spacing - 1e-9)))
    samples: list[dict] = []
    j = 0
    for k in range(n_segments + 1):
        target = poly_km * k / n_segments
        while j < len(cum) - 2 and cum[j + 1] < target:
            j += 1
        seg = cum[j + 1] - cum[j]
        f = 0.0 if seg <= 0 else min(1.0, max(0.0, (target - cum[j]) / seg))
        a, b = geometry[j], geometry[j + 1]
        if k == n_segments:  # exact endpoint, no float drift
            lat, lon, gi = geometry[-1][0], geometry[-1][1], len(geometry) - 1
        else:
            lat, lon, gi = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, j
        samples.append({"lat": round(lat, 5), "lon": round(lon, 5), "km": round(total_km * k / n_segments, 1), "gi": gi})
    return samples


# --------------------------------------------------------------------------- scoring


def p90(values: list[float]) -> float:
    """90th percentile with linear interpolation (numpy's default method)."""
    s = sorted(values)
    if not s:
        return 0.0
    pos = 0.9 * (len(s) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _row_at(rows: list[dict], t: int) -> dict:
    """The hourly row containing time t (clamped to the forecast range)."""
    if not rows:
        raise ApiError(502, "upstream_unavailable", "No forecast data for this route.")
    idx = math.floor((t - rows[0]["t"]) / 3600)
    return rows[max(0, min(len(rows) - 1, idx))]


def evaluate(depart: int, samples: list[dict], sample_rows: list[list[dict]], duration_s: float) -> dict:
    """Risk of leaving at `depart` (unix seconds). Returns per-sample risks too."""
    total_km = samples[-1]["km"] or 1.0
    risks: list[int] = []
    causes: list[str] = []
    etas: list[int] = []
    for s, rows in zip(samples, sample_rows, strict=True):
        eta = int(depart + (s["km"] / total_km) * duration_s)
        row = _row_at(rows, eta)
        risks.append(row["road"])
        causes.append("ice" if row["ice"] > row["fog"] else "fog")
        etas.append(eta)
    worst = max(range(len(risks)), key=lambda i: risks[i])
    route_risk = round(0.6 * p90(risks) + 0.4 * mean(risks))
    return {
        "t": depart,
        "route_risk": route_risk,
        "max_risk": risks[worst],
        "level": risk.level(route_risk),
        "worst_segment_km": samples[worst]["km"],
        "dominant_cause": causes[worst],
        "arrive_t": int(depart + duration_s),
        "_risks": risks,
        "_etas": etas,
    }


def segments(risks: list[int]) -> list[dict]:
    """Segment i runs from sample i to i+1 and takes the worse of its two ends."""
    out = []
    for i in range(len(risks) - 1):
        r = max(risks[i], risks[i + 1])
        out.append({"i": i, "risk": r, "level": risk.level(r)})
    return out


# --------------------------------------------------------------------------- drivers


def _stretches(flags: list[bool]) -> list[tuple[int, int]]:
    """Index ranges [start, end] of consecutive True values."""
    out, start = [], None
    for i, f in enumerate([*flags, False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append((start, i - 1))
            start = None
    return out


def route_drivers(ev: dict, samples: list[dict], sample_rows: list[list[dict]], offset: int) -> list[str]:
    hhmm = lambda t: timeline.local_hhmm(t, offset)  # noqa: E731
    rows_at = [_row_at(rows, eta) for rows, eta in zip(sample_rows, ev["_etas"], strict=True)]
    out: list[str] = []
    for key, threshold, phrase in (("fog", 75, "Dense fog likely"), ("fog", 50, "Fog likely"),
                                   ("ice", 50, "Frost / slippery road risk")):
        flags = [r[key] >= threshold for r in rows_at]
        if key == "fog" and threshold == 50:  # don't repeat stretches already reported as dense
            flags = [f and r["fog"] < 75 for f, r in zip(flags, rows_at, strict=True)]
        for a, b in _stretches(flags):
            km_a, km_b = samples[a]["km"], samples[b]["km"]
            where = f"around km {km_a:.0f}" if a == b else f"between km {km_a:.0f} and {km_b:.0f}"
            when = (f"at {hhmm(ev['_etas'][a])}" if a == b
                    else f"from {hhmm(ev['_etas'][a])} to {hhmm(ev['_etas'][b])}")
            out.append(f"{phrase} {where} {when}.")
    worst_vis = min((r["visibility_m"] for r in rows_at if r["visibility_m"] is not None), default=None)
    if worst_vis is not None and worst_vis < 500:
        out.append(f"Forecast visibility drops to {worst_vis:.0f} m on the way.")
    if not out:
        out.append(f"No significant fog or frost expected along the route when leaving at {hhmm(ev['t'])}.")
    return out[:4]


# --------------------------------------------------------------------------- orchestration


def _iso(t: int, offset: int) -> str:
    return datetime.fromtimestamp(t, timezone(timedelta(seconds=offset))).isoformat()


def _public(ev: dict, offset: int, with_segments: bool) -> dict:
    out = {k: v for k, v in ev.items() if not k.startswith("_")}
    out["sample_risks"] = ev["_risks"]  # lets the map recolor the route for any departure
    out["depart_at"] = _iso(ev["t"], offset)
    out["arrive_at"] = _iso(ev["arrive_t"], offset)
    if with_segments:
        out["segments"] = segments(ev["_risks"])
    return out


def _round_up(t: int, minutes: int) -> int:
    step = minutes * 60
    return -(-t // step) * step


async def analyze_route(req: RouteRequest, store: Store, now: int | None = None) -> dict:
    now = replay.now() if now is None else now
    if replay.current():  # client times are relative to today; move them onto the capture date
        req = req.model_copy(update={"earliest_departure": replay.shift(req.earliest_departure),
                                     "preferred_departure": replay.shift(req.preferred_departure)})
    origin: LatLon = (req.origin.lat, req.origin.lon)
    dest: LatLon = (req.destination.lat, req.destination.lon)
    if osrm.haversine_km(origin, dest) < 1.0:
        raise ApiError(422, "invalid_request", "Origin and destination are the same place.")
    if osrm.haversine_km(origin, dest) * osrm.FALLBACK_DETOUR > MAX_ROUTE_KM * 1.2:
        raise ApiError(422, "route_too_long", f"Routes up to {MAX_ROUTE_KM:.0f} km are supported.")

    earliest = int(req.earliest_departure.timestamp()) if req.earliest_departure else _round_up(now, 30)
    horizon_end = now + 46 * 3600  # 3-day forecast minus the trip itself
    if earliest < now - 3600 or earliest > horizon_end:
        raise ApiError(422, "out_of_forecast_range", "Departure must be between now and the next 46 hours.")
    preferred = int(req.preferred_departure.timestamp()) if req.preferred_departure else None
    if preferred is not None and not (now - 3600 <= preferred <= horizon_end):
        raise ApiError(422, "out_of_forecast_range", "Your usual departure must be within the next 46 hours.")

    route = await osrm.get_route(origin, dest, store)
    if route["distance_km"] > MAX_ROUTE_KM:
        raise ApiError(422, "route_too_long", f"Routes up to {MAX_ROUTE_KM:.0f} km are supported.")

    samples = resample(route["geometry"], route["distance_km"])
    points = await openmeteo.get_point_data([(s["lat"], s["lon"]) for s in samples], store)
    # Full hourly series per sample (now=0 keeps past hours too, so early departures still resolve).
    sample_rows = [timeline.build_rows(p, mode=req.mode, now=0, hours=10_000) for p in points]
    offset = int(points[0]["utc_offset_seconds"])
    duration_s = route["duration_min"] * 60 * DURATION_MULT[req.mode]

    n = req.window_hours * 60 // req.step_minutes + 1  # 12 h / 30 min → 25 candidates
    candidates = [evaluate(earliest + i * req.step_minutes * 60, samples, sample_rows, duration_s) for i in range(n)]
    best = min(candidates, key=lambda c: (c["route_risk"], c["t"]))  # ties → earliest

    requested = evaluate(preferred, samples, sample_rows, duration_s) if preferred is not None else None
    if requested is not None and requested["route_risk"] <= best["route_risk"]:
        best = requested  # your usual time is already the safest option
    reduction = None
    if requested is not None and requested["route_risk"] > 0:
        reduction = max(0, round(100 * (requested["route_risk"] - best["route_risk"]) / requested["route_risk"]))

    baseline = requested or candidates[0]
    return {
        "origin": req.origin.model_dump(),
        "destination": req.destination.model_dump(),
        "mode": req.mode,
        "utc_offset_seconds": offset,
        "generated_at": datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "replay": replay.info(),
        "route": route,
        "samples": samples,
        "departures": [_public(c, offset, with_segments=False) for c in candidates],
        "recommended": _public(best, offset, with_segments=True),
        "requested": _public(requested, offset, with_segments=True) if requested else None,
        "risk_reduction_pct": reduction,
        "drivers": route_drivers(baseline, samples, sample_rows, offset),
        "drivers_for": "requested" if requested else "earliest",
    }
