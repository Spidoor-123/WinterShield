import asyncio
import re

import httpx
import pytest
import respx

from app.ai import gemini
from app.ai.fallback import rule_based_plan
from app.ai.prompts import PERSONAS, place_prompt, route_prompt
from app.ai.schemas import CATEGORIES, ActionItem, ActionPlan
from app.clients.osrm import OSRM_BASE
from app.config import Settings
from app.engine import brief, timeline
from tests.conftest import aq_payload, floor_hour, wx_payload
from tests.test_route import body, mock_weather, osrm_ok

DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def make_brief(foggy=frozenset(range(0, 10)), pm25=180.0, cold=False) -> dict:
    start = floor_hour() - 3600
    wx = wx_payload(start, foggy_local_hours=set(foggy))
    if cold:
        wx["hourly"]["apparent_temperature"] = [2.0] * len(wx["hourly"]["time"])
    point = {"utc_offset_seconds": 19800, "wx": wx["hourly"], "aq": aq_payload(start, pm25=pm25)["hourly"]}
    now = floor_hour()
    rows = timeline.build_rows(point, now=now)
    return brief.assemble(28.61, 77.21, 19800, rows, now)


@pytest.fixture
def route_report(client):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(url__startswith=OSRM_BASE).mock(return_value=httpx.Response(200, json=osrm_ok()))
        mock_weather(mock, foggy={4, 5, 6, 7, 8, 9})
        return client.post("/api/route/analyze", json=body()).json()


def check(plan: ActionPlan, lang: str) -> None:
    assert 4 <= len(plan.actions) <= 7
    assert 2 <= len(plan.avoid) <= 4
    assert [a.priority for a in plan.actions] == list(range(1, len(plan.actions) + 1))
    assert all(a.category in CATEGORIES for a in plan.actions)
    assert plan.language == lang
    texts = [plan.headline, plan.summary, plan.best_time, plan.emergency_note, *plan.avoid,
             *(x for a in plan.actions for x in (a.when, a.action, a.why))]
    for t in texts:
        assert "{" not in t and "}" not in t, t  # every placeholder filled
        assert "n/a" not in t, t
    if lang == "hi":
        assert DEVANAGARI.search(plan.headline) and DEVANAGARI.search(plan.actions[0].action)
    assert (plan.emergency_note != "") == (plan.overall_level in ("high", "severe"))


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("persona", list(PERSONAS))
def test_place_fallback_valid_for_every_persona_and_language(persona, lang):
    plan = rule_based_plan("place", make_brief(cold=True), persona, lang)
    check(plan, lang)
    assert plan.overall_level == "severe"


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("persona", list(PERSONAS))
def test_route_fallback_valid_for_every_persona_and_language(route_report, persona, lang):
    plan = rule_based_plan("route", route_report, persona, lang)
    check(plan, lang)


def test_route_fallback_leads_with_departure_time(route_report):
    plan = rule_based_plan("route", route_report, "commuter", "en")
    assert plan.headline.startswith("Leave at")
    assert f"{route_report['risk_reduction_pct']}%" in plan.headline
    assert plan.actions[0].action.startswith("Leave at")


def test_air_actions_when_aqi_is_poor():
    plan = rule_based_plan("place", make_brief(foggy=frozenset(), pm25=200.0), "parent", "en")
    joined = " ".join(a.action for a in plan.actions)
    assert "N95" in joined and "indoors" in joined


def test_low_risk_is_calm():
    plan = rule_based_plan("place", make_brief(foggy=frozenset(), pm25=20.0), "commuter", "en")
    check(plan, "en")
    assert plan.overall_level == "low"
    assert "manageable" in plan.headline
    assert plan.emergency_note == ""


def test_prompts_contain_grounding_facts(route_report):
    b = make_brief()
    p = place_prompt(b, "New Delhi", "parent", "hi")
    assert "REPORT TYPE: place" in p and "LANGUAGE: hi" in p and "New Delhi" in p
    assert "OVERALL LEVEL (copy this into overall_level): severe" in p
    r = route_prompt(route_report, "truck_driver", "en")
    assert "REPORT TYPE: route" in r and "Agra → New Delhi" in r and "RISK REDUCTION:" in r


# --------------------------------------------------------------------------- Gemini path


def fake_plan(**over) -> ActionPlan:
    base = dict(headline="Fog tomorrow morning", overall_level="low", summary="s", best_time="10:00 AM",
                actions=[ActionItem(priority=p, when="now", action=f"Do thing {p}", why="AQI 300", category="weird")
                         for p in (3, 1, 2)],
                avoid=["One thing"], emergency_note="Call 112", language="en")
    base.update(over)
    return ActionPlan(**base)


@pytest.fixture
def with_key(monkeypatch):
    s = Settings(app_env="local", gemini_api_key="test-key", gemini_model="gemini-test", table_name="",
                 alerts_topic_arn="", allowed_origin="*", gemini_fallback_model="")
    monkeypatch.setattr(gemini, "get_settings", lambda: s)


def place_request(client):
    with respx.mock(assert_all_called=False) as mock:
        mock_weather(mock, foggy=set(range(0, 10)))
        return client.post("/api/ai/action-plan", json={"type": "place", "lat": 28.61, "lon": 77.21,
                                                        "name": "New Delhi", "persona": "parent"})


def test_no_key_uses_rules(client):
    r = place_request(client)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["source"] == "rules" and d["reason"] == "no_api_key"
    check(ActionPlan(**d["plan"]), "en")


def test_gemini_plan_is_validated_and_cached(client, with_key, monkeypatch):
    calls = []

    async def fake(prompt, model):
        calls.append(model)
        return fake_plan()

    monkeypatch.setattr(gemini, "call_model", fake)
    first = place_request(client).json()
    second = place_request(client).json()
    assert first["source"] == "gemini" and first["model"] == "gemini-test" and first["cached"] is False
    assert second["cached"] is True and len(calls) == 1
    plan = first["plan"]
    assert plan["overall_level"] == "severe"  # forced from the report, not the model's "low"
    assert [a["priority"] for a in plan["actions"]] == [1, 2, 3, 4]  # sorted + topped up to 4
    assert plan["actions"][0]["action"] == "Do thing 1"
    assert all(a["category"] in CATEGORIES for a in plan["actions"])
    assert len(plan["avoid"]) >= 2


def test_invalid_output_retries_once_then_falls_back(client, with_key, monkeypatch):
    calls = []

    async def bad(prompt, model):
        calls.append(1)
        raise gemini.InvalidResponse("not json")

    monkeypatch.setattr(gemini, "call_model", bad)
    d = place_request(client).json()
    assert d["source"] == "rules" and d["reason"] == "invalid_output" and len(calls) == 2


def test_quota_error_falls_back_without_retry(client, with_key, monkeypatch):
    class Quota(Exception):
        code = 429

    calls = []

    async def quota(prompt, model):
        calls.append(1)
        raise Quota("RESOURCE_EXHAUSTED")

    monkeypatch.setattr(gemini, "call_model", quota)
    d = place_request(client).json()
    assert d["source"] == "rules" and d["reason"] == "quota" and len(calls) == 1


def test_action_plan_request_validation(client):
    assert client.post("/api/ai/action-plan", json={"type": "place"}).status_code == 422
    assert client.post("/api/ai/action-plan", json={"type": "route"}).status_code == 422
    r = client.post("/api/ai/action-plan", json={"type": "place", "lat": 1, "lon": 2, "persona": "astronaut"})
    assert r.status_code == 422


def test_slow_main_model_falls_back_to_second_model(client, monkeypatch):
    s = Settings(app_env="local", gemini_api_key="test-key", gemini_model="slow-flash", table_name="",
                 alerts_topic_arn="", allowed_origin="*", gemini_fallback_model="quick-lite")
    monkeypatch.setattr(gemini, "get_settings", lambda: s)
    monkeypatch.setattr(gemini, "PRIMARY_TIMEOUT_S", 0.05)
    calls = []

    async def model(prompt, name):
        calls.append(name)
        if name == "slow-flash":
            await asyncio.sleep(5)
        return fake_plan()

    monkeypatch.setattr(gemini, "call_model", model)
    d = place_request(client).json()
    assert d["source"] == "gemini" and d["model"] == "quick-lite"
    assert calls == ["slow-flash", "quick-lite"]


def test_both_models_failing_gives_rules(client, monkeypatch):
    s = Settings(app_env="local", gemini_api_key="test-key", gemini_model="a", table_name="",
                 alerts_topic_arn="", allowed_origin="*", gemini_fallback_model="b")
    monkeypatch.setattr(gemini, "get_settings", lambda: s)

    class Down(Exception):
        code = 503

    async def model(prompt, name):
        raise Down("unavailable")

    monkeypatch.setattr(gemini, "call_model", model)
    d = place_request(client).json()
    assert d["source"] == "rules" and d["reason"] == "ai_error"


def test_overloaded_model_is_retried_once(client, with_key, monkeypatch):
    class Busy(Exception):
        code = 503

    calls = []

    async def model(prompt, name):
        calls.append(name)
        if len(calls) == 1:
            raise Busy("high demand")
        return fake_plan()

    monkeypatch.setattr(gemini, "call_model", model)
    d = place_request(client).json()
    assert d["source"] == "gemini" and len(calls) == 2
