"""Prompts for the action-plan model, and compact report builders.

Reports are deliberately compact (no 48 raw rows) to keep tokens and latency low. Everything
the model may cite is in the report; the system prompt forbids inventing anything else.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.engine.timeline import local_hhmm

PROMPT_VERSION = "v1"  # bump to invalidate the AI cache when prompts change

PERSONAS: dict[str, dict[str, str]] = {
    "commuter": {
        "label": "Daily commuter (car)",
        "description": "Drives to work daily; wants a safe departure time and to know about fog on the way.",
    },
    "two_wheeler_rider": {
        "label": "Two-wheeler rider",
        "description": "Rides a scooter or motorcycle; most exposed to fog, cold wind and smog.",
    },
    "truck_driver": {
        "label": "Truck / bus driver",
        "description": "Drives long highway stretches; needs fog-segment timing and when to rest instead of driving.",
    },
    "school_admin": {
        "label": "School / office admin",
        "description": "Decides whether to delay start times or move activities indoors for many people.",
    },
    "parent": {
        "label": "Parent / caregiver",
        "description": "Wants to know if it is safe for children outside and the best time for outdoor play or school runs.",
    },
    "elderly_sensitive": {
        "label": "Elderly / health-sensitive",
        "description": "Has asthma, heart or lung conditions or is elderly; sensitive to smog and cold exposure.",
    },
    "outdoor_worker": {
        "label": "Outdoor worker",
        "description": "Works outside for long hours; needs cold protection, breaks and mask advice.",
    },
}

SYSTEM_PROMPT = """You are WinterShield, a winter safety advisor for people in India. You turn a verified
risk report into a short, practical action plan.

GROUNDING RULES
1. Use ONLY the numbers, times and places in the RISK REPORT. Never invent a reading,
   a forecast, a place, a road closure or a statistic.
2. Every "why" must cite at least one specific value from the report (a time, a
   visibility in metres, an AQI, a temperature, or a risk score).
3. Copy overall_level exactly from the report.
4. If the report says data is from REPLAY, do not describe it as live.
5. If risk is low, say so plainly and keep actions light. Do not create alarm.

ACTION RULES
- Write for the PERSONA given. A truck driver, a parent and a school admin need
  different actions.
- Actions are concrete, imperative and time-bound ("Leave at 10:30 AM instead of
  6:00 AM", not "Be careful").
- Order by impact: the action that removes the most risk is priority 1.
- 4 to 7 actions. 2 to 4 "avoid" items.
- For a route report, best_time must be the recommended departure time from the report,
  with the risk reduction percentage if one is given.
- For a place report, best_time is the clear-air window if one exists, else
  "No safe outdoor window in the next 24 hours".

SAFETY FACTS YOU MAY USE (only when relevant to the report)
- Fog driving: use low beam and fog lamps, never high beam; slow down and keep a long
  following distance; follow the left edge line; use hazard lights only when stopped,
  and never stop on the carriageway; keep windscreen demisted; avoid overtaking.
- Two-wheelers: wear reflective gear; avoid highways in dense fog.
- Highway help: NHAI helpline 1033. Any emergency: 112.
- Air quality (AQI above 200): wear a well-fitted N95 outdoors; avoid outdoor exercise;
  keep children, elderly and people with asthma or heart disease indoors; keep
  inhalers handy.
- Cold: dress in layers, cover head, hands and feet; check on elderly neighbours;
  warm drinks; watch for shivering, confusion or slurred speech (hypothermia) and call 112.
- Heating: never use a coal angithi, charcoal or a gas heater in a closed room — carbon
  monoxide kills silently. Keep a window slightly open and switch off before sleeping.
- Do not give medical diagnoses or dosages.

LANGUAGE
- If language is "hi", write every text field in simple, natural Hindi (Devanagari).
  Keep numbers, times and units as digits. Keep "AQI", "N95" and "NHAI" in Latin script.
- If language is "en", use simple Indian English.

OUTPUT
Return only JSON that matches the provided schema. No markdown."""


def fmt12(t: int, offset: int) -> str:
    """Unix seconds → "6:30 AM" in the location's local time."""
    h, m = map(int, local_hhmm(t, offset).split(":"))
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def _weekday(t: int, offset: int) -> str:
    return datetime.fromtimestamp(t, timezone(timedelta(seconds=offset))).strftime("%A")


def _source_line(replay: dict | None) -> str:
    return f"REPLAY captured on {replay.get('captured_at', 'unknown date')}" if replay else "LIVE forecast"


def _persona_line(persona: str) -> str:
    p = PERSONAS[persona]
    return f"{p['label']} — {p['description']}"


def _v(x, unit: str = "", nd: int = 0) -> str:
    if x is None:
        return "n/a"
    return f"{x:.{nd}f}{unit}"


def place_overall_level(brief: dict) -> str:
    peak = brief.get("peak_next_24h") or {}
    return peak.get("level") or (brief.get("now") or {}).get("level") or "low"


def place_prompt(brief: dict, name: str, persona: str, language: str) -> str:
    off = brief["location"]["utc_offset_seconds"]
    now, peak = brief["now"], brief["peak_next_24h"]
    ww, caw = brief.get("worst_window"), brief.get("clear_air_window")
    rows = brief["hourly"][:24:3]
    snapshot = "\n".join(
        f"{fmt12(r['t'], off)} | {r['overall']} | {r['fog']} | {_v(r['naqi'])} | {_v(r['apparent_c'], ' °C')} | "
        f"{_v(r['visibility_m'], ' m')}"
        for r in rows
    )
    clear = (
        f"{fmt12(caw['start_t'], off)}–{fmt12(caw['end_t'], off)}, AQI {_v(caw['avg_naqi'])}, "
        f"feels like {_v(caw['avg_apparent_c'], ' °C')}"
        if caw
        else "none"
    )
    worst = f"{fmt12(ww['start_t'], off)}–{fmt12(ww['end_t'], off)}, average risk {ww['avg_overall']}" if ww else "n/a"
    drivers = "\n".join(f"- {d}" for d in brief.get("drivers") or ["(none)"])
    loc = brief["location"]
    return f"""REPORT TYPE: place
DATA SOURCE: {_source_line(brief.get("replay"))}
PERSONA: {_persona_line(persona)}
LANGUAGE: {language}
LOCATION: {name or "Selected location"} ({loc["lat"]}, {loc["lon"]}); local time now {fmt12(now["t"], off)}, {_weekday(now["t"], off)}
OVERALL LEVEL (copy this into overall_level): {place_overall_level(brief)}
NOW: overall {now["overall"]} ({now["level"]}); fog {now["fog"]}, road {now["road"]}, air {now["air"]} (AQI {_v(now["naqi"])} {now["aqi_category"] or ""}),
     cold {now["cold"]} (feels like {_v(now["apparent_c"], " °C", 1)}); visibility {_v(now["visibility_m"], " m")}
NEXT 24H PEAK: overall {peak["overall"]} ({peak["level"]}) at {fmt12(peak["t"], off)}, driven by {peak["dominant"]}
WORST 3-HOUR WINDOW: {worst}
CLEAR-AIR WINDOW: {clear}
HOURLY SNAPSHOT (every 3 h, next 24 h): time | overall | fog | AQI | feels-like | visibility
{snapshot}
DRIVERS:
{drivers}
Write the action plan."""


MODE_LABEL = {"car": "car", "two_wheeler": "two-wheeler", "truck": "truck", "bus": "bus"}


def route_overall_level(result: dict) -> str:
    base = result.get("requested") or (result.get("departures") or [{}])[0]
    return base.get("level") or result["recommended"]["level"]


def route_prompt(result: dict, persona: str, language: str) -> str:
    off = result["utc_offset_seconds"]
    route, rec, req = result["route"], result["recommended"], result.get("requested")
    curve = ", ".join(f"{fmt12(d['t'], off)}→{d['route_risk']}" for d in result["departures"])
    req_line = (
        f"{fmt12(req['t'], off)} → route risk {req['route_risk']} ({req['level']}); worst at km "
        f"{req['worst_segment_km']:.0f} ({req['dominant_cause']}); arrive {fmt12(req['arrive_t'], off)}"
        if req
        else "not given"
    )
    pct = f"{result['risk_reduction_pct']}%" if result.get("risk_reduction_pct") is not None else "not applicable"
    approx = " (approximate straight-line estimate; road routing was unavailable)" if route["source"] != "osrm" else ""
    drivers = "\n".join(f"- {d}" for d in result.get("drivers") or ["(none)"])
    return f"""REPORT TYPE: route
DATA SOURCE: {_source_line(result.get("replay"))}
PERSONA: {_persona_line(persona)}
LANGUAGE: {language}
ROUTE: {result["origin"]["name"] or "Origin"} → {result["destination"]["name"] or "Destination"}, {route["distance_km"]:.0f} km, about {route["duration_min"]} min by {MODE_LABEL[result["mode"]]}{approx}
OVERALL LEVEL (copy this into overall_level): {route_overall_level(result)}
REQUESTED DEPARTURE: {req_line}
RECOMMENDED DEPARTURE: {fmt12(rec['t'], off)} → route risk {rec['route_risk']} ({rec['level']}); worst at km {rec['worst_segment_km']:.0f} ({rec['dominant_cause']}); arrive {fmt12(rec['arrive_t'], off)}
RISK REDUCTION: {pct}
DEPARTURE CURVE (time → risk): {curve}
DRIVERS:
{drivers}
Write the action plan."""
