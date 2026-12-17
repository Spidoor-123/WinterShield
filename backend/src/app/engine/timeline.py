"""Merge forecast + air-quality arrays into hourly risk rows."""

from __future__ import annotations

import time
from typing import Any

from app.engine import aqi_india, risk


def local_hour(t: int, utc_offset_seconds: int) -> int:
    return ((t + utc_offset_seconds) // 3600) % 24


def local_hhmm(t: int, utc_offset_seconds: int) -> str:
    secs = (t + utc_offset_seconds) % 86400
    return f"{secs // 3600:02d}:{(secs % 3600) // 60:02d}"


def _at(series: list | None, i: int) -> Any:
    if not series or i >= len(series):
        return None
    return series[i]


def _r(x: float | None, nd: int = 1) -> float | None:
    return None if x is None else round(x, nd)


def build_rows(point: dict, mode: str = "car", now: int | None = None, hours: int = 48) -> list[dict]:
    """Hourly risk rows starting from the hour containing `now`, up to `hours` rows.

    `point` is the cached structure from `openmeteo.get_point_data`.
    """
    now = int(time.time()) if now is None else now
    offset = int(point.get("utc_offset_seconds", 0))
    wx = point.get("wx") or {}
    aq = point.get("aq") or {}
    times: list[int] = wx.get("time") or []

    aq_index = {t: i for i, t in enumerate(aq.get("time") or [])}
    rows: list[dict] = []
    for i, t in enumerate(times):
        if t + 3600 <= now:  # that hour is already over
            continue
        lh = local_hour(t, offset)
        temp, dew = _at(wx.get("temperature_2m"), i), _at(wx.get("dew_point_2m"), i)
        rh, wind = _at(wx.get("relative_humidity_2m"), i), _at(wx.get("wind_speed_10m"), i)
        vis, cloud = _at(wx.get("visibility"), i), _at(wx.get("cloud_cover"), i)
        precip, app = _at(wx.get("precipitation"), i), _at(wx.get("apparent_temperature"), i)
        j = aq_index.get(t)
        pm25 = _at(aq.get("pm2_5"), j) if j is not None else None
        pm10 = _at(aq.get("pm10"), j) if j is not None else None

        n = aqi_india.naqi(pm25, pm10)
        fog = risk.fog_score(temp, dew, rh, wind, vis, lh, cloud)
        ice = risk.ice_score(temp, precip, rh)
        road = risk.road_score(fog, ice, lh, mode)
        air = aqi_india.air_score(n["naqi"])
        cold = risk.cold_score(app)
        score, dominant = risk.overall(fog, road, air, cold)

        rows.append(
            {
                "t": t,
                "local_hour": lh,
                "temp_c": _r(temp),
                "apparent_c": _r(app),
                "dew_c": _r(dew),
                "rh": _r(rh, 0),
                "wind_kmh": _r(wind),
                "visibility_m": _r(vis, 0),
                "precip_mm": _r(precip),
                "cloud_pct": _r(cloud, 0),
                "pm25": _r(pm25),
                "pm10": _r(pm10),
                "naqi": n["naqi"],
                "aqi_category": n["category"],
                "fog": fog,
                "ice": ice,
                "road": road,
                "air": air,
                "cold": cold,
                "overall": score,
                "level": risk.level(score),
                "dominant": dominant,
            }
        )
        if len(rows) >= hours:
            break
    return rows
