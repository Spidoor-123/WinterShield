"""Rule-based action plan: used when Gemini is unavailable (no key, timeout, quota, bad JSON).

Deterministic and threshold-driven, so the demo never breaks. English and Hindi string tables
are kept side by side; numbers and times are inserted as digits in both.
"""

from __future__ import annotations

from app.ai import prompts
from app.ai.schemas import ActionItem, ActionPlan
from app.engine import timeline, windows

# --------------------------------------------------------------------------- string tables

LEVEL_WORD = {
    "en": {"low": "Low", "moderate": "Moderate", "high": "High", "severe": "Severe"},
    "hi": {"low": "कम", "moderate": "मध्यम", "high": "ज़्यादा", "severe": "गंभीर"},
}
CAUSE_WORD = {
    "en": {"fog": "fog", "ice": "frost on the road", "road": "fog on the road", "air": "polluted air", "cold": "cold"},
    # Oblique case: these follow postpositions ("... के कारण", "... से").
    "hi": {"fog": "कोहरे", "ice": "सड़क पर पाले", "road": "सड़क पर कोहरे", "air": "प्रदूषित हवा", "cold": "ठंड"},
}
AQI_CATEGORY_HI = {"Good": "अच्छा", "Satisfactory": "संतोषजनक", "Moderate": "मध्यम", "Poor": "ख़राब",
                   "Very Poor": "बहुत ख़राब", "Severe": "गंभीर"}

S: dict[str, dict[str, str]] = {
    "en": {
        # headlines / summaries
        "h_route_better": "Leave at {rec} instead of {req} — {pct}% lower risk",
        "h_route_best": "Safest departure: {rec} (route risk {rec_risk}, {rec_level_w})",
        "h_route_low": "Your route looks clear — conditions are manageable",
        "h_place": "{level_w} winter risk — peak {peak} at {peak_time} from {cause}",
        "h_low": "Conditions look manageable in the next 24 hours",
        "s_route": "Leaving at {base} gives a route risk of {base_risk} ({base_level_w}), mainly from {cause}. "
                   "Leaving at {rec} brings it to {rec_risk} ({rec_level_w}).",
        "s_route_low": "Route risk stays low ({rec_risk}) for a {rec} departure. Normal winter care is enough.",
        "s_place": "Risk peaks at {peak} ({level_w}) around {peak_time}, mainly from {cause}. {extra}",
        "s_place_clear": "The cleanest time to be outside is {clear}.",
        "s_place_noclear": "There is no clearly safe outdoor window in the next 24 hours.",
        "best_route": "{rec} ({pct}% lower risk)",
        "best_route_nopct": "{rec}",
        "best_none": "No safe outdoor window in the next 24 hours",
        "emergency": "Highway help: NHAI 1033. Any emergency: 112.",
        "w_before": "Before {t}", "w_after": "After {t}", "w_now": "Today", "w_tonight": "Tonight",
        "w_driving": "While driving", "w_outdoors": "When outdoors", "w_anytime": "Anytime",
        # actions: (action, why)
        "a_leave": "Leave at {rec} instead of {req}",
        "y_leave": "Route risk drops from {req_risk} to {rec_risk} ({pct}% lower).",
        "a_leave_best": "Plan to leave at {rec}",
        "y_leave_best": "Lowest route risk in the scan: {rec_risk} ({rec_level_w}).",
        "a_wait_fog": "Avoid driving from {ww_a} to {ww_b}; travel after {ww_b}",
        "y_wait_fog": "Road risk averages {ww_avg} in that window; fog score peaks at {fog}.",
        "a_beam": "Use low beam and fog lamps, never high beam",
        "y_beam": "Fog risk {fog} — high beam reflects off fog and blinds you.",
        "a_slow": "Slow down, keep a long gap and follow the left edge line",
        "y_slow_vis": "Visibility may drop to {vis} m.",
        "y_slow": "Fog risk reaches {fog} on the way.",
        "a_hazard": "If you must stop, pull fully off the road before using hazard lights",
        "y_hazard": "Stopped vehicles are hit from behind in fog; risk {fog}.",
        "a_n95": "Wear a well-fitted N95 mask outdoors",
        "y_n95": "AQI forecast {naqi} ({aqi_cat}).",
        "a_indoors": "Skip outdoor exercise; keep children, elderly and asthma patients indoors",
        "y_indoors": "AQI above 200 (forecast {naqi}).",
        "a_layers": "Dress in layers and cover head, hands and feet",
        "y_layers": "Feels like {app} °C at {app_time}.",
        "a_elderly": "Check on elderly neighbours and relatives",
        "y_elderly": "Cold risk {cold} in the next 24 hours.",
        "a_angithi": "Never run an angithi, charcoal or gas heater in a closed room",
        "y_angithi": "Cold night ({app} °C) — carbon monoxide kills silently; keep a window slightly open.",
        "a_normal": "Go about your day as normal",
        "y_normal": "Peak risk is only {peak} ({level_w}) in the next 24 hours.",
        "a_recheck": "Check WinterShield again before you leave tomorrow",
        "y_recheck": "Forecasts change every few hours; current peak risk {peak}.",
        "a_numbers": "Save NHAI 1033 and emergency 112 in your phone",
        "y_numbers": "Useful if you get stuck in fog; current risk {peak}.",
        "a_demist": "Keep the windscreen demisted and headlights clean",
        "y_demist": "Humid air ({rh}% humidity) fogs glass quickly.",
        "a_share": "Share your route and arrival time with family",
        "y_share": "You should arrive around {arrive}.",
        "a_kit": "Keep water, a charged phone and a blanket in the vehicle",
        "y_kit": "Useful if fog or traffic delays you; route risk {rec_risk}.",
        "a_clearwin": "Plan outdoor time for {clear}",
        "y_clearwin": "Cleanest window: AQI {clear_naqi}, feels like {clear_app} °C.",
        # persona-specific
        "p_truck": "Take a rest stop instead of driving through the fog period",
        "py_truck": "Route risk {base_risk} at {base}; it falls to {rec_risk} by {rec}.",
        "p_school": "Consider delaying start time until after {after}",
        "py_school": "Risk peaks at {peak} at {peak_time}.",
        "p_two_wheeler": "Wear reflective gear and avoid highways in fog",
        "py_two_wheeler": "Two-wheelers are hardest to see; fog risk {fog}.",
        "p_parent": "Do the school run after {after} if you can",
        "py_parent": "Risk is {peak} ({level_w}) at {peak_time}.",
        "p_worker": "Take a warm break every hour and cover your face outdoors",
        "py_worker": "Feels like {app} °C; AQI {naqi}.",
        "p_elderly": "Stay indoors until {after} and keep medicines and inhalers handy",
        "py_elderly": "Risk peaks at {peak} at {peak_time}.",
        # avoid
        "v_highbeam": "Using high beam in fog",
        "v_stop": "Stopping on the carriageway",
        "v_overtake": "Overtaking in low visibility",
        "v_run": "Running or cycling outdoors",
        "v_burn": "Burning leaves or rubbish",
        "v_heater": "Sleeping with a heater or angithi on",
        "v_ignore": "Ignoring forecast updates",
        "v_rush": "Rushing to make up time on the road",
    },
    "hi": {
        "h_route_better": "{req} की जगह {rec} पर निकलें — {pct}% कम जोखिम",
        "h_route_best": "सबसे सुरक्षित समय: {rec} (रास्ते का जोखिम {rec_risk}, {rec_level_w})",
        "h_route_low": "आपका रास्ता साफ़ दिख रहा है — हालात सामान्य हैं",
        "h_place": "{level_w} सर्दी का जोखिम — {peak_time} पर {cause} से अधिकतम {peak}",
        "h_low": "अगले 24 घंटों में हालात सामान्य दिख रहे हैं",
        "s_route": "{base} पर निकलने से रास्ते का जोखिम {base_risk} ({base_level_w}) है, मुख्य रूप से {cause} के कारण। "
                   "{rec} पर निकलने से यह घटकर {rec_risk} ({rec_level_w}) रह जाता है।",
        "s_route_low": "{rec} पर निकलने पर रास्ते का जोखिम कम ({rec_risk}) रहेगा। सामान्य सावधानी काफ़ी है।",
        "s_place": "जोखिम {peak_time} के आसपास {peak} ({level_w}) तक पहुँचेगा, मुख्य रूप से {cause} के कारण। {extra}",
        "s_place_clear": "बाहर रहने का सबसे अच्छा समय {clear} है।",
        "s_place_noclear": "अगले 24 घंटों में बाहर रहने का कोई साफ़ सुरक्षित समय नहीं है।",
        "best_route": "{rec} ({pct}% कम जोखिम)",
        "best_route_nopct": "{rec}",
        "best_none": "अगले 24 घंटों में बाहर के लिए कोई सुरक्षित समय नहीं",
        "emergency": "हाईवे सहायता: NHAI 1033। किसी भी आपात स्थिति में: 112।",
        "w_before": "{t} से पहले", "w_after": "{t} के बाद", "w_now": "आज", "w_tonight": "आज रात",
        "w_driving": "गाड़ी चलाते समय", "w_outdoors": "बाहर जाते समय", "w_anytime": "कभी भी",
        "a_leave": "{req} की जगह {rec} पर निकलें",
        "y_leave": "रास्ते का जोखिम {req_risk} से घटकर {rec_risk} हो जाता है ({pct}% कम)।",
        "a_leave_best": "{rec} पर निकलने की योजना बनाएँ",
        "y_leave_best": "सभी समयों में सबसे कम जोखिम: {rec_risk} ({rec_level_w})।",
        "a_wait_fog": "{ww_a} से {ww_b} तक गाड़ी न चलाएँ; {ww_b} के बाद निकलें",
        "y_wait_fog": "इस दौरान सड़क का औसत जोखिम {ww_avg} है; कोहरे का स्कोर {fog} तक पहुँचता है।",
        "a_beam": "लो बीम और फॉग लैंप इस्तेमाल करें, हाई बीम कभी नहीं",
        "y_beam": "कोहरे का जोखिम {fog} — हाई बीम कोहरे से टकराकर आँखें चौंधिया देती है।",
        "a_slow": "धीमे चलें, आगे वाली गाड़ी से ज़्यादा दूरी रखें और बाईं किनारे की लाइन देखकर चलें",
        "y_slow_vis": "दृश्यता {vis} मीटर तक गिर सकती है।",
        "y_slow": "रास्ते में कोहरे का जोखिम {fog} तक पहुँचता है।",
        "a_hazard": "रुकना ज़रूरी हो तो सड़क से पूरी तरह हटकर ही हैज़र्ड लाइट जलाएँ",
        "y_hazard": "कोहरे में रुकी गाड़ियों को पीछे से टक्कर लगती है; जोखिम {fog}।",
        "a_n95": "बाहर निकलते समय ठीक से फिट N95 मास्क पहनें",
        "y_n95": "AQI {naqi} ({aqi_cat}) रहने का अनुमान है।",
        "a_indoors": "बाहर व्यायाम न करें; बच्चों, बुज़ुर्गों और दमा के मरीज़ों को घर के अंदर रखें",
        "y_indoors": "AQI 200 से ऊपर ({naqi} का अनुमान)।",
        "a_layers": "कई परतों में कपड़े पहनें और सिर, हाथ, पैर ढककर रखें",
        "y_layers": "{app_time} पर {app} °C जैसी ठंड महसूस होगी।",
        "a_elderly": "बुज़ुर्ग पड़ोसियों और रिश्तेदारों का हालचाल लें",
        "y_elderly": "अगले 24 घंटों में ठंड का जोखिम {cold}।",
        "a_angithi": "बंद कमरे में अंगीठी, कोयला या गैस हीटर कभी न चलाएँ",
        "y_angithi": "ठंडी रात ({app} °C) — कार्बन मोनोऑक्साइड चुपचाप जान लेती है; खिड़की थोड़ी खुली रखें।",
        "a_normal": "दिन सामान्य रूप से बिताएँ",
        "y_normal": "अगले 24 घंटों में अधिकतम जोखिम केवल {peak} ({level_w}) है।",
        "a_recheck": "कल निकलने से पहले WinterShield फिर से देखें",
        "y_recheck": "पूर्वानुमान हर कुछ घंटों में बदलता है; अभी अधिकतम जोखिम {peak}।",
        "a_numbers": "फ़ोन में NHAI 1033 और आपातकालीन नंबर 112 सेव करें",
        "y_numbers": "कोहरे में फँसने पर काम आएगा; अभी जोखिम {peak}।",
        "a_demist": "विंडस्क्रीन साफ़ और हेडलाइट चमकदार रखें",
        "y_demist": "नम हवा ({rh}% नमी) में शीशा जल्दी धुंधला होता है।",
        "a_share": "परिवार को अपना रास्ता और पहुँचने का समय बता दें",
        "y_share": "आप लगभग {arrive} तक पहुँचेंगे।",
        "a_kit": "गाड़ी में पानी, चार्ज किया हुआ फ़ोन और कंबल रखें",
        "y_kit": "कोहरे या जाम में देर होने पर काम आएगा; रास्ते का जोखिम {rec_risk}।",
        "a_clearwin": "बाहर के काम {clear} के बीच करें",
        "y_clearwin": "सबसे साफ़ समय: AQI {clear_naqi}, {clear_app} °C जैसा महसूस।",
        "p_truck": "कोहरे के समय गाड़ी चलाने की बजाय रुककर आराम करें",
        "py_truck": "{base} पर रास्ते का जोखिम {base_risk}; {rec} तक यह घटकर {rec_risk} हो जाता है।",
        "p_school": "स्कूल/दफ़्तर का समय {after} के बाद करने पर विचार करें",
        "py_school": "जोखिम {peak_time} पर {peak} तक पहुँचता है।",
        "p_two_wheeler": "रिफ़्लेक्टिव जैकेट पहनें और कोहरे में हाईवे से बचें",
        "py_two_wheeler": "दोपहिया वाहन सबसे कम दिखते हैं; कोहरे का जोखिम {fog}।",
        "p_parent": "हो सके तो बच्चों को {after} के बाद स्कूल ले जाएँ",
        "py_parent": "{peak_time} पर जोखिम {peak} ({level_w}) है।",
        "p_worker": "हर घंटे गर्म जगह पर थोड़ा आराम करें और बाहर चेहरा ढककर रखें",
        "py_worker": "{app} °C जैसी ठंड; AQI {naqi}।",
        "p_elderly": "{after} तक घर के अंदर रहें और दवाइयाँ व इनहेलर पास रखें",
        "py_elderly": "जोखिम {peak_time} पर {peak} तक पहुँचता है।",
        "v_highbeam": "कोहरे में हाई बीम चलाना",
        "v_stop": "सड़क के बीच गाड़ी रोकना",
        "v_overtake": "कम दृश्यता में ओवरटेक करना",
        "v_run": "बाहर दौड़ना या साइकिल चलाना",
        "v_burn": "पत्ते या कचरा जलाना",
        "v_heater": "हीटर या अंगीठी जलाकर सोना",
        "v_ignore": "पूर्वानुमान अपडेट को नज़रअंदाज़ करना",
        "v_rush": "समय बचाने के लिए तेज़ गाड़ी चलाना",
    },
}


def _n(x: float | int | None, nd: int = 0) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


class _Builder:
    def __init__(self, lang: str, facts: dict) -> None:
        self.lang, self.f = lang, facts
        self.actions: list[tuple[str, str, str, str]] = []  # (when, action, why, category)
        self.avoid: list[str] = []

    def s(self, key: str, **extra: object) -> str:
        return S[self.lang][key].format(**{**self.f, **extra})

    def act(self, a: str, y: str, cat: str, when: str = "w_anytime", **extra: object) -> None:
        text = self.s(a, **extra)
        if any(text == x[1] for x in self.actions):
            return
        self.actions.append((self.s(when, **extra), text, self.s(y, **extra), cat))

    def no(self, key: str) -> None:
        text = self.s(key)
        if text not in self.avoid:
            self.avoid.append(text)


PLACE_FILLERS = [("a_numbers", "y_numbers", "travel"), ("a_recheck", "y_recheck", "travel"),
                 ("a_demist", "y_demist", "travel"), ("a_layers", "y_layers", "health")]
ROUTE_FILLERS = [("a_share", "y_share", "travel"), ("a_kit", "y_kit", "travel"), ("a_recheck", "y_recheck", "travel")]


def _plan(b: _Builder, headline: str, summary: str, best: str, level: str,
          fillers: list[tuple[str, str, str]]) -> ActionPlan:
    """Top up to 4 actions and 2 avoid items, then assemble. Fillers with missing numbers are skipped."""
    for a, y, cat in fillers:
        if len(b.actions) >= 4:
            break
        if "n/a" not in b.s(y):
            b.act(a, y, cat)
    for key in ("v_ignore", "v_rush", "v_highbeam"):
        if len(b.avoid) >= 2:
            break
        b.no(key)
    return ActionPlan(
        headline=headline,
        overall_level=level,
        summary=summary,
        best_time=best,
        actions=[ActionItem(priority=i + 1, when=w, action=a, why=y, category=c)
                 for i, (w, a, y, c) in enumerate(b.actions[:7])],
        avoid=b.avoid[:4],
        emergency_note=S[b.lang]["emergency"] if level in ("high", "severe") else "",
        language=b.lang,
    )


# --------------------------------------------------------------------------- place


def place_plan(brief: dict, persona: str, language: str) -> ActionPlan:
    lang = language if language in S else "en"
    off = brief["location"]["utc_offset_seconds"]
    rows = brief["hourly"][:24]
    level = prompts.place_overall_level(brief)
    peak = brief["peak_next_24h"]
    caw = brief.get("clear_air_window")
    ww = windows.worst_window(rows, key="road")  # driving advice follows the worst *road* window
    mx = {k: max((r[k] for r in rows), default=0) for k in ("fog", "road", "air", "cold", "ice")}
    naqi_peak = max((r["naqi"] for r in rows if r["naqi"] is not None), default=None)
    aqi_row = max(rows, key=lambda r: r["naqi"] or 0) if rows else {}
    cold_row = min((r for r in rows if r["apparent_c"] is not None), key=lambda r: r["apparent_c"], default=None)
    vis_min = min((r["visibility_m"] for r in rows if r["visibility_m"] is not None), default=None)
    t = lambda x: prompts.fmt12(x, off)  # noqa: E731
    after = t(ww["end_t"]) if ww else t(peak["t"] + 3600)
    # School-run / start-time advice only makes sense when the peak is in the morning.
    morning_peak = 5 <= timeline.local_hour(peak["t"], off) <= 10
    aqi_cat = aqi_row.get("aqi_category") or "n/a"

    facts = {
        "level_w": LEVEL_WORD[lang][level], "peak": peak["overall"], "peak_time": t(peak["t"]),
        "cause": CAUSE_WORD[lang].get(peak["dominant"], peak["dominant"]),
        "fog": mx["fog"], "cold": mx["cold"], "naqi": _n(naqi_peak),
        "aqi_cat": AQI_CATEGORY_HI.get(aqi_cat, aqi_cat) if lang == "hi" else aqi_cat,
        "app": _n(cold_row["apparent_c"]) if cold_row else "n/a",
        "app_time": t(cold_row["t"]) if cold_row else "n/a",
        "vis": _n(vis_min), "rh": _n(rows[0]["rh"]) if rows else "n/a",
        "ww_a": t(ww["start_t"]) if ww else "", "ww_b": t(ww["end_t"]) if ww else "",
        "ww_avg": ww["avg_road"] if ww else "", "after": after,
        "clear": f"{t(caw['start_t'])}–{t(caw['end_t'])}" if caw else "",
        "clear_naqi": _n(caw["avg_naqi"]) if caw else "", "clear_app": _n(caw["avg_apparent_c"]) if caw else "",
    }
    b = _Builder(lang, facts)

    fog_bad = max(mx["fog"], mx["road"]) >= 50
    if level == "low":
        b.act("a_normal", "y_normal", "travel", "w_now")
    # persona first: it is the most specific advice
    if persona == "school_admin" and level in ("high", "severe") and morning_peak:
        b.act("p_school", "py_school", "work", "w_tonight")
    if persona == "parent" and level in ("high", "severe") and morning_peak:
        b.act("p_parent", "py_parent", "kids", "w_now")
    if persona == "elderly_sensitive" and (mx["air"] >= 50 or mx["cold"] >= 50):
        b.act("p_elderly", "py_elderly", "health", "w_now")
    if persona == "outdoor_worker" and (mx["air"] >= 50 or mx["cold"] >= 50):
        b.act("p_worker", "py_worker", "work", "w_outdoors")
    if persona == "two_wheeler_rider" and fog_bad:
        b.act("p_two_wheeler", "py_two_wheeler", "travel", "w_driving")
    def fog_block() -> None:
        if ww and ww["avg_road"] >= 50:
            b.act("a_wait_fog", "y_wait_fog", "travel", "w_before", t=facts["ww_a"])
        b.act("a_beam", "y_beam", "travel", "w_driving")
        b.act("a_slow", "y_slow_vis" if vis_min is not None and vis_min < 1000 else "y_slow", "travel", "w_driving")
        b.no("v_highbeam")
        b.no("v_overtake")

    def air_block() -> None:
        b.act("a_n95", "y_n95", "health", "w_outdoors")
        b.act("a_indoors", "y_indoors", "kids" if persona == "parent" else "health", "w_now")
        b.no("v_run")
        b.no("v_burn")

    def cold_block() -> None:
        b.act("a_layers", "y_layers", "health", "w_before", t=facts["app_time"])
        b.act("a_angithi", "y_angithi", "home", "w_tonight")
        b.act("a_elderly", "y_elderly", "health", "w_tonight")
        b.no("v_heater")

    # Hazard blocks in order of severity, so the biggest risk gets the first actions.
    blocks = [
        (max(mx["fog"], mx["road"]), fog_bad, fog_block),
        (mx["air"], mx["air"] >= 50 and naqi_peak is not None, air_block),
        (mx["cold"], mx["cold"] >= 50 and cold_row is not None, cold_block),
    ]
    for _, active, block in sorted(blocks, key=lambda x: -x[0]):
        if active:
            block()
    if caw and level != "low":
        b.act("a_clearwin", "y_clearwin", "health", "w_now")
    if level == "low":
        b.act("a_recheck", "y_recheck", "travel", "w_tonight")

    headline = b.s("h_low") if level == "low" else b.s("h_place")
    extra = b.s("s_place_clear") if caw else b.s("s_place_noclear")
    summary = b.s("s_place", extra=extra)
    best = facts["clear"] if caw else b.s("best_none")
    return _plan(b, headline, summary, best, level, PLACE_FILLERS)


# --------------------------------------------------------------------------- route


def route_plan(result: dict, persona: str, language: str) -> ActionPlan:
    lang = language if language in S else "en"
    off = result["utc_offset_seconds"]
    rec, req = result["recommended"], result.get("requested")
    base = req or result["departures"][0]
    level = prompts.route_overall_level(result)
    pct = result.get("risk_reduction_pct")
    t = lambda x: prompts.fmt12(x, off)  # noqa: E731

    facts = {
        "rec": t(rec["t"]), "rec_risk": rec["route_risk"], "rec_level_w": LEVEL_WORD[lang][rec["level"]],
        "req": t(req["t"]) if req else "", "req_risk": req["route_risk"] if req else "",
        "base": t(base["t"]), "base_risk": base["route_risk"], "base_level_w": LEVEL_WORD[lang][base["level"]],
        "pct": pct if pct is not None else 0,
        "cause": CAUSE_WORD[lang].get(base["dominant_cause"], base["dominant_cause"]),
        "fog": base["max_risk"], "peak": base["route_risk"], "level_w": LEVEL_WORD[lang][level],
        "vis": "", "rh": "n/a", "app": "n/a", "app_time": "n/a", "arrive": t(rec["arrive_t"]),
    }
    b = _Builder(lang, facts)
    risky = base["route_risk"] >= 50 or base["max_risk"] >= 50

    if req and pct and pct > 0 and req["t"] != rec["t"]:
        b.act("a_leave", "y_leave", "travel", "w_before", t=facts["req"])
        headline = b.s("h_route_better")
    elif risky:
        b.act("a_leave_best", "y_leave_best", "travel", "w_now")
        headline = b.s("h_route_best")
    else:
        headline = b.s("h_route_low")

    if persona == "truck_driver" and risky:
        b.act("p_truck", "py_truck", "travel", "w_driving")
    if persona == "two_wheeler_rider" and risky:
        b.act("p_two_wheeler", "py_two_wheeler", "travel", "w_driving")
    if persona == "school_admin" and risky:
        b.act("p_school", "py_school", "work", "w_tonight", after=facts["rec"], peak_time=facts["base"])
    if risky:
        b.act("a_beam", "y_beam", "travel", "w_driving")
        b.act("a_slow", "y_slow", "travel", "w_driving")
        b.act("a_hazard", "y_hazard", "travel", "w_driving")
        b.no("v_highbeam")
        b.no("v_stop")
        b.no("v_overtake")
    b.act("a_numbers", "y_numbers", "travel", "w_before", t=facts["rec"])

    summary = b.s("s_route") if risky else b.s("s_route_low")
    best = b.s("best_route") if pct else b.s("best_route_nopct")
    return _plan(b, headline, summary, best, level, ROUTE_FILLERS)


def rule_based_plan(kind: str, report: dict, persona: str, language: str) -> ActionPlan:
    return route_plan(report, persona, language) if kind == "route" else place_plan(report, persona, language)
