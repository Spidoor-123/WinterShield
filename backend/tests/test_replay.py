from datetime import UTC, datetime, timedelta, timezone

import pytest
import respx

from app import replay
from app.clients.osrm import route_key
from tests.conftest import aq_payload, floor_hour, wx_payload

IST = timezone(timedelta(hours=5, minutes=30))
CAPTURED_T = floor_hour() - 3 * 86400 + 1200  # three days ago, 20 min past the hour
AGRA, DELHI = (27.1767, 78.0081), (28.6139, 77.209)


def _point(lat, lon):
    start = CAPTURED_T // 3600 * 3600 - 2 * 3600
    return {
        "lat": lat,
        "lon": lon,
        "utc_offset_seconds": 19800,
        "wx": wx_payload(start, foggy_local_hours={4, 5, 6, 7, 8})["hourly"],
        "aq": aq_payload(start)["hourly"],
        "fetched_at": CAPTURED_T,
    }


FIXTURE = {
    "name": "fog-morning",
    "captured_at": datetime.fromtimestamp(CAPTURED_T, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "captured_t": CAPTURED_T,
    "points": {f"{a:.2f},{b:.2f}": _point(a, b) for a, b in [(28.61, 77.21), (27.18, 78.01), (27.9, 77.6)]},
    "routes": {
        route_key(AGRA, DELHI): {
            "geometry": [[27.1767, 78.0081], [27.9, 77.6], [28.6139, 77.209]],
            "distance_km": 233.0,
            "duration_min": 200,
            "source": "osrm",
        }
    },
    "grid": {"generated_at": "captured", "generated_t": CAPTURED_T, "times": [], "points": []},
}


@pytest.fixture(autouse=True)
def fake_fixture(monkeypatch):
    monkeypatch.setattr(replay, "load", lambda name: FIXTURE)


def test_point_brief_from_replay_without_network(client):
    with respx.mock() as mock:  # any network call would fail: no routes registered
        r = client.get("/api/risk/point", params={"lat": 28.6, "lon": 77.2, "replay": "fog-morning"})
        assert mock.calls.call_count == 0
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["replay"] == {"name": "fog-morning", "captured_at": FIXTURE["captured_at"]}
    assert body["generated_at"] == FIXTURE["captured_at"]  # "now" is the capture time
    assert body["now"]["t"] == CAPTURED_T // 3600 * 3600


def test_header_works_and_outside_coverage_is_a_clear_error(client):
    r = client.get("/api/risk/point", params={"lat": 19.07, "lon": 72.88}, headers={"x-replay": "fog-morning"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "outside_replay"


def test_unknown_replay_is_rejected(client):
    r = client.get("/api/risk/point", params={"lat": 28.6, "lon": 77.2, "replay": "sunny-day"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "unknown_replay"


def test_alerts_ignore_replay(client):
    assert client.get("/api/alerts/outbox", params={"replay": "sunny-day"}).status_code == 200


def test_grid_from_replay(client):
    body = client.get("/api/map/grid", headers={"x-replay": "fog-morning"}).json()
    assert body["generated_at"] == "captured" and body["replay"]["name"] == "fog-morning"


def test_route_times_shift_onto_capture_date(client):
    today = datetime.now(IST).date()
    preferred = datetime(today.year, today.month, today.day, 6, 0, tzinfo=IST) + timedelta(days=1)
    with respx.mock() as mock:
        r = client.post(
            "/api/route/analyze",
            headers={"x-replay": "fog-morning"},
            json={
                "origin": {"name": "Agra", "lat": AGRA[0], "lon": AGRA[1]},
                "destination": {"name": "New Delhi", "lat": DELHI[0], "lon": DELHI[1]},
                "preferred_departure": preferred.isoformat(),
            },
        )
        assert mock.calls.call_count == 0  # route and forecast both from the fixture
    assert r.status_code == 200, r.text
    body = r.json()
    req_dt = datetime.fromisoformat(body["requested"]["depart_at"]).astimezone(IST)
    captured_day = datetime.fromtimestamp(CAPTURED_T, IST).date()
    assert req_dt.date() == captured_day + timedelta(days=1)
    assert (req_dt.hour, req_dt.minute) == (6, 0)
    assert body["requested"]["route_risk"] > body["recommended"]["route_risk"]  # 06:00 is foggy
    assert body["replay"]["name"] == "fog-morning"
