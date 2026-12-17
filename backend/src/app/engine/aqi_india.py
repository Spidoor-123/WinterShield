"""Indian National Air Quality Index (CPCB) from PM2.5 and PM10.

The official NAQI uses 24-hour averages; we apply the same breakpoints to hourly *forecast*
concentrations, so the UI labels it "Indicative AQI (CPCB scale)".
"""

from __future__ import annotations

from typing import TypedDict

# (C_lo, C_hi, I_lo, I_hi) segments, continuous so there are no gaps between bands.
PM25_SEGMENTS = [(0, 30, 0, 50), (30, 60, 50, 100), (60, 90, 100, 200), (90, 120, 200, 300),
                 (120, 250, 300, 400), (250, 380, 400, 500)]
PM10_SEGMENTS = [(0, 50, 0, 50), (50, 100, 50, 100), (100, 250, 100, 200), (250, 350, 200, 300),
                 (350, 430, 300, 400), (430, 510, 400, 500)]

CATEGORIES = [(50, "Good"), (100, "Satisfactory"), (200, "Moderate"), (300, "Poor"),
              (400, "Very Poor"), (500, "Severe")]


class Naqi(TypedDict):
    naqi: int | None
    category: str | None
    dominant: str | None


def sub_index(conc: float | None, segments: list[tuple[int, int, int, int]]) -> float | None:
    """Linear interpolation I = (Ihi-Ilo)/(Chi-Clo)*(C-Clo)+Ilo, capped at 500."""
    if conc is None or conc < 0:
        return None
    for c_lo, c_hi, i_lo, i_hi in segments:
        if conc <= c_hi:
            return (i_hi - i_lo) / (c_hi - c_lo) * (conc - c_lo) + i_lo
    return 500.0


def category(naqi: int | None) -> str | None:
    if naqi is None:
        return None
    for upper, name in CATEGORIES:
        if naqi <= upper:
            return name
    return "Severe"


def naqi(pm25: float | None, pm10: float | None) -> Naqi:
    s25 = sub_index(pm25, PM25_SEGMENTS)
    s10 = sub_index(pm10, PM10_SEGMENTS)
    if s25 is None and s10 is None:
        return {"naqi": None, "category": None, "dominant": None}
    if s10 is None or (s25 is not None and s25 >= s10):
        value, dominant = s25, "pm2_5"
    else:
        value, dominant = s10, "pm10"
    idx = min(500, round(value))  # type: ignore[arg-type]
    return {"naqi": idx, "category": category(idx), "dominant": dominant}


def air_score(naqi_value: int | None) -> int:
    """Map NAQI 0–500 onto the 0–100 risk scale (AQI 200 → 50 'high', 300 → 75 'severe')."""
    if naqi_value is None:
        return 0
    return min(100, round(naqi_value / 4))
