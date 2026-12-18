import asyncio
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx

from app.ai import fallback
from app.clients.notifier import OutboxNotifier, SnsNotifier
from app.clients.openmeteo import AIR_QUALITY_URL, FORECAST_URL
from app.clients.osrm import OSRM_BASE
from app.engine import alerts
from app.store import MemoryStore
from tests.conftest import aq_payload, floor_hour, multi_location, wx_payload

IST = timezone(timedelta(hours=5, minutes=30))

SUB_BODY = {
    "email": "Commuter.Test@example.com",
    "origin": {"name": "Noida", "lat": 28.57, "lon": 77.32},
    "destination": {"name": "Gurugram", "lat": 28.46, "lon": 77.03},
    "usual_departure": "7:30",
    "mode": "car",
    "persona": "commuter",
    "language": "en",
}


@pytest.fixture(autouse=True)
def rules_only(monkeypatch):
    """Never call Gemini from tests, whatever is in backend/.env."""

    async def fake_plan(kind, report, persona, language, store, name=""):
        plan = fallback.rule_based_plan(kind, report, persona, language)
        return {"plan": plan.model_dump(), "source": "rules", "model": None, "cached": False}

    monkeypatch.setattr(alerts, "action_plan", fake_plan)


def mock_upstream(mock: respx.MockRouter) -> None:
    start = floor_hour() - 3 * 3600
    wx = lambda: wx_payload(start, foggy_local_hours={4, 5, 6, 7, 8})  # noqa: E731
    mock.get(FORECAST_URL).mock(side_effect=multi_location(wx))
    mock.get(AIR_QUALITY_URL).mock(side_effect=multi_location(lambda: aq_payload(start)))
    mock.get(url__startswith=OSRM_BASE).mock(return_value=httpx.Response(200, json={
        "code": "Ok",
        "routes": [{"distance": 32000, "duration": 2700, "geometry": {
            "type": "LineString", "coordinates": [[77.32, 28.57], [77.2, 28.52], [77.03, 28.46]]}}],
    }))


# --------------------------------------------------------------------------- pure helpers


def test_mask_email():
    assert alerts.mask_email("ravi@example.com") == "r**i@example.com"
    assert alerts.mask_email("ab@x.in") == "a***@x.in"


def test_next_departure_is_tomorrow_after_the_usual_time():
    now = int(datetime(2026, 12, 18, 21, 0, tzinfo=IST).timestamp())
    dep = datetime.fromtimestamp(alerts.next_departure("07:30", now), IST)
    assert (dep.day, dep.hour, dep.minute) == (19, 7, 30)
    early = int(datetime(2026, 12, 18, 5, 0, tzinfo=IST).timestamp())
    assert datetime.fromtimestamp(alerts.next_departure("07:30", early), IST).day == 18


def test_commute_request_scans_three_hours_before():
    now = int(datetime(2026, 12, 18, 21, 0, tzinfo=IST).timestamp())
    sub = {**SUB_BODY, "usual_departure": "07:30"}
    req = alerts.commute_request(sub, now)
    assert req.earliest_departure.astimezone(IST).hour == 4
    assert req.preferred_departure.astimezone(IST).hour == 7
    assert req.window_hours == 6


def test_subscribe_validation(client):
    bad = {**SUB_BODY, "usual_departure": "25:00"}
    assert client.post("/api/alerts/subscribe", json=bad).status_code == 422
    bad = {**SUB_BODY, "email": "not-an-email"}
    assert client.post("/api/alerts/subscribe", json=bad).status_code == 422
    same = {**SUB_BODY, "destination": SUB_BODY["origin"]}
    assert client.post("/api/alerts/subscribe", json=same).status_code == 422


# --------------------------------------------------------------------------- local flow (outbox)


def test_local_subscribe_test_outbox_unsubscribe(client):
    r = client.post("/api/alerts/subscribe", json=SUB_BODY)
    assert r.status_code == 201, r.text
    sub = r.json()
    assert sub["channel"] == "outbox" and sub["status"] == "local"
    assert sub["usual_departure"] == "07:30"
    assert sub["email_masked"] == "C******t@example.com"
    assert "email" not in sub

    # same address again within 10 minutes → cooldown
    assert client.post("/api/alerts/subscribe", json=SUB_BODY).status_code == 429

    with respx.mock(assert_all_called=False) as mock:
        mock_upstream(mock)
        t = client.post(f"/api/alerts/{sub['id']}/test")
    assert t.status_code == 200, t.text
    sent = t.json()
    assert sent["channel"] == "outbox"
    assert len(sent["subject"]) <= 100 and sent["subject"].startswith("WinterShield")
    assert "Noida → Gurugram" in sent["body"]
    assert "Unsubscribe" in sent["body"]

    # one test per minute
    assert client.post(f"/api/alerts/{sub['id']}/test").status_code == 429

    box = client.get("/api/alerts/outbox").json()
    assert len(box) == 1 and box[0]["subject"] == sent["subject"]
    assert client.get(f"/api/alerts/{sub['id']}").json()["last_sent_at"] is not None

    assert client.delete(f"/api/alerts/{sub['id']}").status_code == 204
    assert client.get(f"/api/alerts/{sub['id']}").status_code == 404


def test_nightly_run_sends_every_subscription():
    store = MemoryStore()
    notifier = OutboxNotifier(store)
    a = alerts.subscribe(alerts.SubscribeRequest(**SUB_BODY), store, notifier)
    b = alerts.subscribe(alerts.SubscribeRequest(**{**SUB_BODY, "email": "other@example.com",
                                                   "language": "hi"}), store, notifier)
    with respx.mock(assert_all_called=False) as mock:
        mock_upstream(mock)
        result = asyncio.run(alerts.run_nightly(store, notifier))
    assert result == {"ok": True, "subscriptions": 2, "sent": 2, "skipped": 0, "failed": 0}
    subjects = {m["subscription_id"]: m["subject"] for m in store.query("OUTBOX")}
    assert set(subjects) == {a["id"], b["id"]}
    assert "बजे" in subjects[b["id"]] or "जोखिम" in subjects[b["id"]]  # Hindi subscriber gets Hindi


# --------------------------------------------------------------------------- SNS email index


class FakeSns:
    def __init__(self):
        self.calls: list[tuple] = []
        self.pending = True

    def subscribe(self, **kw):
        self.calls.append(("subscribe", kw))
        return {"SubscriptionArn": "arn:aws:sns:ap-south-1:1:topic:abc"}

    def set_subscription_attributes(self, **kw):
        self.calls.append(("set", kw))

    def unsubscribe(self, **kw):
        self.calls.append(("unsubscribe", kw))

    def get_subscription_attributes(self, **kw):
        return {"Attributes": {"PendingConfirmation": "true" if self.pending else "false"}}

    def publish(self, **kw):
        self.calls.append(("publish", kw))
        return {"MessageId": "m1"}


def test_sns_second_commute_widens_filter_policy_instead_of_resubscribing():
    store, sns = MemoryStore(), FakeSns()
    n = SnsNotifier("arn:aws:sns:ap-south-1:1:topic", client=sns)
    a = alerts.subscribe(alerts.SubscribeRequest(**SUB_BODY), store, n)
    assert a["status"] == "pending_confirmation"
    store.delete("COOLDOWN", SUB_BODY["email"].lower())
    b = alerts.subscribe(alerts.SubscribeRequest(**{**SUB_BODY, "usual_departure": "18:00"}), store, n)

    kinds = [c[0] for c in sns.calls]
    assert kinds == ["subscribe", "set"]
    assert json.loads(sns.calls[0][1]["Attributes"]["FilterPolicy"]) == {"subscription_id": [a["id"]]}
    assert json.loads(sns.calls[1][1]["AttributeValue"]) == {"subscription_id": [a["id"], b["id"]]}

    alerts.unsubscribe(a["id"], store, n)
    assert sns.calls[-1][0] == "set"
    assert json.loads(sns.calls[-1][1]["AttributeValue"]) == {"subscription_id": [b["id"]]}
    alerts.unsubscribe(b["id"], store, n)
    assert sns.calls[-1][0] == "unsubscribe"
    assert store.get("EMAILIDX", SUB_BODY["email"].lower()) is None


def test_nightly_skips_unconfirmed_and_publishes_with_filter_attribute():
    store, sns = MemoryStore(), FakeSns()
    n = SnsNotifier("arn:aws:sns:ap-south-1:1:topic", client=sns)
    sub = alerts.subscribe(alerts.SubscribeRequest(**SUB_BODY), store, n)
    with respx.mock(assert_all_called=False) as mock:
        mock_upstream(mock)
        assert asyncio.run(alerts.run_nightly(store, n))["skipped"] == 1
        sns.pending = False
        assert asyncio.run(alerts.run_nightly(store, n))["sent"] == 1
    pub = [c[1] for c in sns.calls if c[0] == "publish"][0]
    assert pub["MessageAttributes"]["subscription_id"]["StringValue"] == sub["id"]
    assert len(pub["Subject"]) <= 100
