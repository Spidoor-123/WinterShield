"""Commute alerts: subscriptions (store + notifier) and the nightly alert message.

A subscription is one commute for one email address. Every night at 21:00 IST the
AlertFunction scans the commute's next morning (usual departure −3 h, 6 h window), asks for an
action plan (Gemini, rule-based fallback) and sends a plain-text email through SNS.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from datetime import UTC, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.ai.fallback import LEVEL_WORD
from app.ai.gemini import action_plan
from app.clients import osrm
from app.clients.notifier import Notifier
from app.engine.route import MAX_ROUTE_KM, analyze_route
from app.errors import ApiError
from app.models import Mode, Place, RouteRequest
from app.store import Store

log = logging.getLogger("wintershield.alerts")

ALERT_OFFSET = 19800  # alert times are IST: the service covers North India
SUBSCRIBE_COOLDOWN_S = 10 * 60
TEST_COOLDOWN_S = 60
LOOKBACK_H = 3  # scan starts 3 h before the usual departure …
WINDOW_H = 6  # … and covers 6 h
IST = timezone(timedelta(seconds=ALERT_OFFSET))

Persona = Literal["commuter", "two_wheeler_rider", "truck_driver", "school_admin", "parent",
                  "elderly_sensitive", "outdoor_worker"]


class SubscribeRequest(BaseModel):
    email: EmailStr
    origin: Place
    destination: Place
    usual_departure: str = Field(description="HH:MM, 24-hour, India time")
    mode: Mode = "car"
    persona: Persona = "commuter"
    language: Literal["en", "hi"] = "en"

    @field_validator("usual_departure")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", v.strip())
        if not m:
            raise ValueError("must be a 24-hour time like 07:30")
        return f"{int(m.group(1)):02d}:{m.group(2)}"


# --------------------------------------------------------------------------- helpers


def mask_email(email: str) -> str:
    """s****y@gmail.com — enough for the owner to recognise, useless to anyone else."""
    local, _, domain = email.partition("@")
    if len(local) <= 2:
        return f"{local[:1]}***@{domain}"
    return f"{local[0]}{'*' * min(6, len(local) - 2)}{local[-1]}@{domain}"


def public_view(sub: dict, status: str) -> dict:
    """What the API returns about a subscription: everything except the raw email and SNS ARN."""
    return {
        "id": sub["id"],
        "email_masked": mask_email(sub["email"]),
        "origin": sub["origin"],
        "destination": sub["destination"],
        "usual_departure": sub["usual_departure"],
        "mode": sub["mode"],
        "persona": sub["persona"],
        "language": sub["language"],
        "created_at": sub["created_at"],
        "last_sent_at": sub.get("last_sent_at"),
        "status": status,
    }


def _iso_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def next_departure(usual: str, now: int) -> int:
    """Unix time of the next occurrence of HH:MM (IST) after `now`."""
    h, m = map(int, usual.split(":"))
    local_now = datetime.fromtimestamp(now, IST)
    dep = local_now.replace(hour=h, minute=m, second=0, microsecond=0)
    if dep.timestamp() <= now:
        dep += timedelta(days=1)
    return int(dep.timestamp())


def commute_request(sub: dict, now: int) -> RouteRequest:
    """Scan window for the next occurrence of the usual departure."""
    dep = next_departure(sub["usual_departure"], now)
    earliest_floor = -(-now // 1800) * 1800  # never scan departures in the past
    earliest = max(dep - LOOKBACK_H * 3600, earliest_floor)
    return RouteRequest(
        origin=Place(**sub["origin"]),
        destination=Place(**sub["destination"]),
        mode=sub["mode"],
        earliest_departure=datetime.fromtimestamp(earliest, IST),
        preferred_departure=datetime.fromtimestamp(dep, IST),
        window_hours=WINDOW_H,
        step_minutes=30,
    )


# --------------------------------------------------------------------------- subscriptions


def subscribe(req: SubscribeRequest, store: Store, notifier: Notifier) -> dict:
    email = str(req.email).strip()
    key = email.lower()
    o, d = (req.origin.lat, req.origin.lon), (req.destination.lat, req.destination.lon)
    km = osrm.haversine_km(o, d)
    if km < 1.0:
        raise ApiError(422, "invalid_request", "Origin and destination are the same place.")
    if km * osrm.FALLBACK_DETOUR > MAX_ROUTE_KM:
        raise ApiError(422, "route_too_long", f"Commutes up to {MAX_ROUTE_KM:.0f} km are supported.")
    # One subscribe per address per 10 minutes, so this endpoint cannot be used to spam
    # people with AWS confirmation emails.
    if store.get("COOLDOWN", key) is not None:
        raise ApiError(429, "too_many_requests", "This email subscribed a moment ago. Please wait 10 minutes.")

    idx = store.get("EMAILIDX", key) or {"sns_subscription_arn": None, "sub_ids": []}
    sub_id = str(uuid.uuid4())
    sub_ids = [*idx["sub_ids"], sub_id]
    arn = notifier.subscribe(email, sub_ids, idx.get("sns_subscription_arn"))

    sub = {
        "id": sub_id,
        "email": email,
        "origin": req.origin.model_dump(),
        "destination": req.destination.model_dump(),
        "usual_departure": req.usual_departure,
        "mode": req.mode,
        "persona": req.persona,
        "language": req.language,
        "created_at": _iso_now(),
        "sns_subscription_arn": arn,
        "last_sent_at": None,
    }
    store.put("SUB", sub_id, sub)
    store.put("EMAILIDX", key, {"sns_subscription_arn": arn, "sub_ids": sub_ids})
    store.put("COOLDOWN", key, {}, ttl_seconds=SUBSCRIBE_COOLDOWN_S)
    status = notifier.status(arn)
    return public_view(sub, status)


def get_subscription(sub_id: str, store: Store) -> dict:
    sub = store.get("SUB", sub_id)
    if not sub:
        raise ApiError(404, "not_found", "Subscription not found. It may have been removed.")
    return sub


def status_of(sub: dict, store: Store, notifier: Notifier) -> str:
    idx = store.get("EMAILIDX", sub["email"].lower()) or {}
    return notifier.status(idx.get("sns_subscription_arn") or sub.get("sns_subscription_arn"))


def unsubscribe(sub_id: str, store: Store, notifier: Notifier) -> None:
    sub = get_subscription(sub_id, store)
    key = sub["email"].lower()
    idx = store.get("EMAILIDX", key)
    if idx:
        remaining = [i for i in idx["sub_ids"] if i != sub_id]
        arn = idx.get("sns_subscription_arn")
        if remaining:
            notifier.update_filter(arn, remaining)
            store.put("EMAILIDX", key, {**idx, "sub_ids": remaining})
        else:
            notifier.unsubscribe(arn)
            store.delete("EMAILIDX", key)
    store.delete("SUB", sub_id)


# --------------------------------------------------------------------------- message


LABELS = {
    "en": {
        "title": "WinterShield commute alert",
        "for": "For {day}, usual departure {usual} ({mode})",
        "risk_at": "Route risk if you leave at {t}: {risk}/100 ({level})",
        "best": "Safest time to leave: {t} → {risk}/100 ({level})",
        "pct": ", {pct}% lower risk",
        "same": "Your usual time is already the safest in the 6-hour scan.",
        "todo": "What to do",
        "avoid": "Avoid",
        "why": "Why",
        "footer": "Forecast-based estimate, not a guarantee. Data: Open-Meteo, OpenStreetMap/OSRM.",
        "unsub": "You get this because you subscribed this commute on WinterShield. To stop it, open the "
                 "Alerts page and click Unsubscribe (subscription {id}), or use the link below.",
        "subj_move": "WinterShield: leave at {t} {when} ({cause} on your route)",
        "today": "today", "tomorrow": "tomorrow",
        "subj_same": "WinterShield: {o}→{d} at {t} — {level} risk",
        "cause": {"fog": "fog", "ice": "frost"},
        "modes": {"car": "car", "two_wheeler": "two-wheeler", "truck": "truck", "bus": "bus"},
    },
    "hi": {
        "title": "WinterShield यात्रा अलर्ट",
        "for": "{day} के लिए, सामान्य रवानगी {usual} ({mode})",
        "risk_at": "{t} पर निकलने पर रास्ते का जोखिम: {risk}/100 ({level})",
        "best": "निकलने का सबसे सुरक्षित समय: {t} → {risk}/100 ({level})",
        "pct": ", {pct}% कम जोखिम",
        "same": "आपका सामान्य समय ही 6 घंटे की जाँच में सबसे सुरक्षित है।",
        "todo": "क्या करें",
        "avoid": "इनसे बचें",
        "why": "कारण",
        "footer": "यह पूर्वानुमान पर आधारित अनुमान है, गारंटी नहीं। डेटा: Open-Meteo, OpenStreetMap/OSRM।",
        "unsub": "आपने WinterShield पर यह यात्रा सब्सक्राइब की थी। बंद करने के लिए Alerts पेज पर "
                 "Unsubscribe दबाएँ (सब्सक्रिप्शन {id}), या नीचे दिया लिंक इस्तेमाल करें।",
        "subj_move": "WinterShield: {when} {t} बजे निकलें (रास्ते पर {cause})",
        "today": "आज", "tomorrow": "कल",
        "subj_same": "WinterShield: {o}→{d} {t} बजे — {level} जोखिम",
        "cause": {"fog": "कोहरा", "ice": "पाला"},
        "modes": {"car": "कार", "two_wheeler": "दोपहिया", "truck": "ट्रक", "bus": "बस"},
    },
}


def _hhmm(t: int, offset: int) -> str:
    return datetime.fromtimestamp(t, timezone(timedelta(seconds=offset))).strftime("%H:%M")


def compose(sub: dict, result: dict, plan_resp: dict, now: int | None = None) -> tuple[str, str]:
    """Plain-text email (subject ≤ 100 chars) from a route analysis and its action plan."""
    lang = sub["language"] if sub["language"] in LABELS else "en"
    L, lw = LABELS[lang], LEVEL_WORD[lang]
    now = int(time.time()) if now is None else now
    off = result["utc_offset_seconds"]
    rec, req = result["recommended"], result["requested"] or result["recommended"]
    rec_t = int(datetime.fromisoformat(rec["depart_at"]).timestamp())
    req_t = int(datetime.fromisoformat(req["depart_at"]).timestamp())
    moved = rec_t != req_t
    o, d = sub["origin"].get("name") or "Origin", sub["destination"].get("name") or "Destination"
    day = datetime.fromtimestamp(req_t, timezone(timedelta(seconds=off))).strftime("%a %d %b")

    tz = timezone(timedelta(seconds=off))
    days_ahead = (datetime.fromtimestamp(rec_t, tz).date() - datetime.fromtimestamp(now, tz).date()).days
    when = L["today"] if days_ahead <= 0 else L["tomorrow"]
    if moved:
        cause = L["cause"].get(req["dominant_cause"], L["cause"]["fog"])  # what makes the usual time risky
        subject = L["subj_move"].format(t=_hhmm(rec_t, off), when=when, cause=cause)
    else:
        subject = L["subj_same"].format(o=o, d=d, t=_hhmm(req_t, off), level=lw[req["level"]])

    plan = plan_resp["plan"]
    lines = [
        f"{L['title']} — {o} → {d}",
        L["for"].format(day=day, usual=sub["usual_departure"], mode=L["modes"].get(sub["mode"], sub["mode"])),
        "",
        L["risk_at"].format(t=_hhmm(req_t, off), risk=req["route_risk"], level=lw[req["level"]]),
    ]
    if moved:
        best = L["best"].format(t=_hhmm(rec_t, off), risk=rec["route_risk"], level=lw[rec["level"]])
        if result.get("risk_reduction_pct"):
            best += L["pct"].format(pct=result["risk_reduction_pct"])
        lines.append(best)
    else:
        lines.append(L["same"])
    lines += ["", plan["headline"], plan["summary"], "", f"{L['todo']}:"]
    for i, a in enumerate(sorted(plan["actions"], key=lambda a: a["priority"])[:4], start=1):
        lines.append(f"{i}. {a['action']} ({a['when']}) — {a['why']}")
    if plan.get("avoid"):
        lines += ["", f"{L['avoid']}: " + "; ".join(plan["avoid"])]
    if result.get("drivers"):
        lines += ["", f"{L['why']}:"] + [f"• {x}" for x in result["drivers"]]
    if plan.get("emergency_note"):
        lines += ["", plan["emergency_note"]]
    lines += ["", "—", L["footer"], L["unsub"].format(id=sub["id"])]
    return subject[:100], "\n".join(lines)


async def send_alert(sub: dict, store: Store, notifier: Notifier, now: int | None = None) -> dict:
    """Analyze the subscriber's next commute, build the plan and send it. Updates last_sent_at."""
    now = int(time.time()) if now is None else now
    result = await analyze_route(commute_request(sub, now), store, now=now)
    plan_resp = await action_plan("route", result, sub["persona"], sub["language"], store)
    subject, body = compose(sub, result, plan_resp, now=now)
    delivery = notifier.publish(sub["id"], sub["email"], subject, body)
    store.put("SUB", sub["id"], {**sub, "last_sent_at": _iso_now()})
    return {
        **delivery,
        "subject": subject,
        "body": body,
        "plan_source": plan_resp["source"],
        "recommended_departure": result["recommended"]["depart_at"],
        "route_risk": result["recommended"]["route_risk"],
    }


async def run_nightly(store: Store, notifier: Notifier, now: int | None = None) -> dict:
    """Send every subscriber their alert. One failure never stops the rest. Unconfirmed SNS
    subscriptions are skipped (SNS would drop the message anyway; this saves Gemini quota)."""
    subs = store.query("SUB", limit=1000)
    sent = skipped = failed = 0
    for sub in subs:
        try:
            st = status_of(sub, store, notifier)
            if st in ("pending_confirmation", "missing"):
                skipped += 1
                continue
            await send_alert(sub, store, notifier, now=now)
            sent += 1
        except Exception:
            failed += 1
            log.exception("Alert for subscription %s failed", sub.get("id"))
    log.info("Nightly alerts: %d sent, %d skipped (unconfirmed), %d failed", sent, skipped, failed)
    return {"ok": True, "subscriptions": len(subs), "sent": sent, "skipped": skipped, "failed": failed}
