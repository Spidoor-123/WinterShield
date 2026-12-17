"""Physics-based winter risk scores (0–100) and plain-language drivers.

These formulas are the core of WinterShield. They are deterministic and explainable; the LLM
never computes risk, it only turns these numbers into actions.
"""

from __future__ import annotations

LEVELS = [(24, "low"), (49, "moderate"), (74, "high"), (100, "severe")]
LEVEL_COLORS = {"low": "#22c55e", "moderate": "#eab308", "high": "#f97316", "severe": "#ef4444"}

MODE_MULT = {"car": 1.0, "two_wheeler": 1.15, "truck": 1.10, "bus": 1.10}
MODES = tuple(MODE_MULT)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def level(score: int | float) -> str:
    for upper, name in LEVELS:
        if score <= upper:
            return name
    return "severe"


def visibility_factor(vis_m: float | None) -> float:
    """Model visibility → 0..1. None means unknown (not zero visibility)."""
    if vis_m is None:
        return 0.0
    if vis_m < 50:
        return 1.0
    if vis_m < 200:
        return 0.85
    if vis_m < 500:
        return 0.6
    if vis_m < 1000:
        return 0.35
    if vis_m < 2000:
        return 0.15
    return 0.0


def fog_score(
    temp_c: float | None,
    dew_c: float | None,
    rh: float | None,
    wind_kmh: float | None,
    vis_m: float | None,
    local_hour: int,
    cloud_pct: float | None,
) -> int:
    """Radiation-fog risk: calm, humid, clear winter nights where air cools to its dew point.

    Combines the model's visibility forecast with physical fog signals, because model
    visibility alone is often wrong in the Indo-Gangetic plain.
    """
    have_spread = temp_c is not None and dew_c is not None
    spread = (temp_c - dew_c) if have_spread else None  # dew-point depression, °C
    f_spread = clamp((3.0 - spread) / 3.0) if spread is not None else 0.0  # 1 when saturated
    f_rh = clamp((rh - 85.0) / 15.0) if rh is not None else 0.0  # 85% → 0, 100% → 1
    # calm air lets fog settle
    f_wind = 0.0 if wind_kmh is None else (1.0 if wind_kmh <= 10 else clamp((25.0 - wind_kmh) / 15.0))
    f_night = 1.0 if (local_hour >= 22 or local_hour <= 9) else 0.4  # fog peaks late night–morning
    f_clear = clamp((80.0 - cloud_pct) / 80.0) if cloud_pct is not None else 0.0  # clear sky → cooling

    if spread is None and rh is None:
        physics = 0.0  # no moisture data at all: rely on the visibility forecast alone
    else:
        physics = 0.40 * f_spread + 0.25 * f_rh + 0.15 * f_wind + 0.12 * f_night + 0.08 * f_clear
        if (spread is not None and spread > 5.0) or (rh is not None and rh < 75.0):
            physics *= 0.3  # dry air: fog unlikely
    return round(100 * max(visibility_factor(vis_m), 0.9 * physics))


def ice_score(temp_c: float | None, precip_mm: float | None, rh: float | None) -> int:
    """Frost / slippery-road risk. Starts at +2 °C air temperature (road surfaces run colder than
    air on clear nights), full at −2 °C. Wet roads (rain or near-saturated air) double it."""
    if temp_c is None:
        return 0
    wet = 1.0 if (precip_mm is not None and precip_mm > 0.1) or (rh is not None and rh >= 95) else 0.5
    return round(100 * clamp((2.0 - temp_c) / 4.0) * wet)


def road_score(fog: int, ice: int, local_hour: int, mode: str = "car") -> int:
    """Driving risk: the worse of fog and ice, scaled by vehicle vulnerability, plus a night bonus."""
    night = local_hour >= 20 or local_hour <= 6
    base = max(fog, ice) * MODE_MULT.get(mode, 1.0)
    if night and fog >= 40:
        base += 10  # dark + fog: headlights scatter, hazards seen late
    return min(100, round(base))


def cold_score(apparent_c: float | None) -> int:
    """Cold exposure from feels-like temperature: 10 °C → 0, −4 °C → 100."""
    if apparent_c is None:
        return 0
    return round(100 * clamp((10.0 - apparent_c) / 14.0))


def overall(fog: int, road: int, air: int, cold: int) -> tuple[int, str]:
    """Overall = the worst component. Ties prefer the order road > fog > air > cold."""
    parts = {"road": road, "fog": fog, "air": air, "cold": cold}
    dominant = max(parts, key=lambda k: parts[k])
    return parts[dominant], dominant


def _fmt_temp(c: float) -> str:
    return f"{c:.0f} °C"


def drivers(row: dict, hour_label: str | None = None) -> list[str]:
    """Up to 4 short deterministic sentences explaining why a row is risky.

    Only emits a driver when its component is ≥ 25. `hour_label` like "06:00" adds timing.
    """
    out: list[tuple[int, str]] = []
    at = f" at {hour_label}" if hour_label else ""

    fog = row.get("fog", 0)
    if fog >= 25:
        temp, dew, wind, vis = row.get("temp_c"), row.get("dew_c"), row.get("wind_kmh"), row.get("visibility_m")
        if temp is not None and dew is not None and wind is not None and temp - dew <= 2.0 and wind <= 10:
            out.append((fog, f"Air is within {temp - dew:.1f} °C of its dew point and wind is only "
                             f"{wind:.0f} km/h{at} — classic radiation-fog setup."))
        if vis is not None and vis < 1000:
            out.append((fog - 1, f"Forecast visibility {vis:.0f} m{at}."))
        elif not out:
            out.append((fog, f"Humidity {row.get('rh', 0):.0f}% with light wind{at} — fog can form quickly."))

    road, ice = row.get("road", 0), row.get("ice", 0)
    if ice >= 25 and ice >= fog:
        out.append((road, f"Temperature {_fmt_temp(row.get('temp_c', 0))}{at} on wet roads — watch for frost "
                          "on bridges and flyovers."))

    air = row.get("air", 0)
    if air >= 25 and row.get("naqi") is not None:
        pm = row.get("pm25")
        pm_txt = f"PM2.5 around {pm:.0f} µg/m³ → " if pm is not None else ""
        out.append((air, f"{pm_txt}AQI {row['naqi']} ({row.get('aqi_category')}){at}."))

    cold = row.get("cold", 0)
    if cold >= 25 and row.get("apparent_c") is not None:
        out.append((cold, f"Feels like {_fmt_temp(row['apparent_c'])}{at} — cold-exposure risk for elderly "
                          "and outdoor workers."))

    out.sort(key=lambda x: -x[0])
    seen: list[str] = []
    for _, text in out:
        if text not in seen:
            seen.append(text)
    return seen[:4]
