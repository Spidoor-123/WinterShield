"""Clear-air window and worst window over the next 24 hours of timeline rows."""

from __future__ import annotations

from statistics import mean


def _contiguous(rows: list[dict], start: int, length: int) -> list[dict] | None:
    """`length` consecutive hourly rows starting at index `start`, or None if there is a gap."""
    chunk = rows[start : start + length]
    if len(chunk) < length:
        return None
    for a, b in zip(chunk, chunk[1:], strict=False):
        if b["t"] - a["t"] != 3600:
            return None
    return chunk


def _avg(values: list[float | int | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(mean(vals), 1) if vals else None


def clear_air_window(rows: list[dict], horizon: int = 24) -> dict | None:
    """Best 2-hour daytime (06–20 local) slot, with fog < 50 in both hours.

    Minimizes mean(0.6 * air + 0.4 * cold). Returns None when no hour pair qualifies.
    """
    rows = rows[:horizon]
    best: tuple[float, list[dict]] | None = None
    for i in range(len(rows)):
        pair = _contiguous(rows, i, 2)
        if not pair:
            continue
        if any(not (6 <= r["local_hour"] <= 20) or r["fog"] >= 50 for r in pair):
            continue
        score = mean(0.6 * r["air"] + 0.4 * r["cold"] for r in pair)
        if best is None or score < best[0]:  # strict '<' keeps the earliest on ties
            best = (score, pair)
    if best is None:
        return None
    score, pair = best
    return {
        "start_t": pair[0]["t"],
        "end_t": pair[-1]["t"] + 3600,
        "avg_naqi": _avg([r["naqi"] for r in pair]),
        "avg_apparent_c": _avg([r["apparent_c"] for r in pair]),
        "score": round(score),
    }


def worst_window(rows: list[dict], horizon: int = 24, length: int = 3, key: str = "overall") -> dict | None:
    """Contiguous 3-hour window with the highest mean risk (`overall` by default, or e.g. `road`)."""
    rows = rows[:horizon]
    best: tuple[float, list[dict]] | None = None
    for i in range(len(rows)):
        chunk = _contiguous(rows, i, length)
        if not chunk:
            continue
        avg = mean(r[key] for r in chunk)
        if best is None or avg > best[0]:
            best = (avg, chunk)
    if best is None:
        return None
    avg, chunk = best
    return {"start_t": chunk[0]["t"], "end_t": chunk[-1]["t"] + 3600, f"avg_{key}": round(avg)}
