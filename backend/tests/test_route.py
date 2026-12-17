from datetime import datetime, timedelta, timezone

import httpx
import respx

from app.clients.openmeteo import AIR_QUALITY_URL, FORECAST_URL
from app.clients.osrm import OSRM_BASE, haversine_km, straight_line, thin
from app.engine import timeline
from app.engine.route import evaluate, p90, resample
from tests.conftest import aq_payload, floor_hour, multi_location, wx_payload

IST = timezone(timedelta(hours=5, minutes=30))
AGRA, DELHI = (27.18, 78.01), (28.61, 77.21)


def line(a, b, n=200):
    return [[a[0] + (b[0] - a[0]) * i / (n - 1), a[1] + (b[1] - a[1]) * i / (n - 1)] for i in range(n)]


# --------------------------------------------------------------------------- geometry


def test_resample_includes_endpoints_monotonic_and_capped():
    geom = line(AGRA, DELHI)
    s = resample(geom, 233.4)
    assert len(s) <= 20
    assert (s[0]["lat"], s[0]["lon"]) == (round(geom[0][0], 5), round(geom[0][1], 5))
    assert (s[-1]["lat"], s[-1]["lon"]) == (round(geom[-1][0], 5), round(geom[-1][1], 5))
    assert s[0]["km"] == 0 and s[-1]["km"] == 233.4
    kms = [x["km"] for x in s]
    assert kms == sorted(kms) and len(set(kms)) == len(kms)
    gis = [x["gi"] for x in s]
    assert gis == sorted(gis) and gis[-1] == len(geom) - 1


def test_resample_long_route_still_capped_at_20():
    s = resample(line((8.0, 77.0), (28.6, 77.2), 2000), 1450)
    assert len(s) <= 20


def test_resample_short_route_has_endpoints():
    s = resample([[28.61, 77.21], [28.62, 77.22]], 1.4)  # < 5 km → just start and end
    assert len(s) == 2


def test_p90_matches_linear_interpolation():
    assert p90([0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]) == 90
    assert p90([5]) == 5


def test_straight_line_fallback_shape():
    r = straight_line(AGRA, DELHI)
    assert len(r["geometry"]) == 20
    assert r["source"] == "straight_line_fallback"
    assert r["distance_km"] == round(haversine_km(AGRA, DELHI) * 1.25, 1)


def test_thin_keeps_endpoints():
    pts = [[i, i] for i in range(1000)]
    t = thin(pts, 100)
    assert len(t) <= 101 and t[0] == pts[0] and t[-1] == pts[-1]


# --------------------------------------------------------------------------- departure scan


def test_departure_scan_avoids_morning_fog():
    """Fog 05:00–09:59 local everywhere → the best departure keeps the whole trip outside it."""
    start = floor_hour() - 3600
    point = {
        "utc_offset_seconds": 19800,
        "wx": wx_payload(start, foggy_local_hours={5, 6, 7, 8, 9})["hourly"],
        "aq": aq_payload(start)["hourly"],
    }
    samples = resample(line(AGRA, DELHI), 233.0)
    rows = [timeline.build_rows(point, now=0, hours=10_000) for _ in samples]
    duration = 210 * 60
    # Candidates every 30 min across a full day starting at the next local midnight.
    t0 = rows[0][0]["t"]
    midnight = next(r["t"] for r in rows[0] if r["t"] > t0 + 3600 and r["local_hour"] == 0)
    cands = [evaluate(midnight + i * 1800, samples, rows, duration) for i in range(48)]
    best = min(cands, key=lambda c: (c["route_risk"], c["t"]))
    worst = max(cands, key=lambda c: c["route_risk"])
    assert worst["route_risk"] >= 75
    assert best["route_risk"] < 25
    dep_h = timeline.local_hour(best["t"], 19800)
    arr_h = timeline.local_hour(best["arrive_t"], 19800)
    assert dep_h not in range(5, 10) and arr_h not in range(5, 10)


# --------------------------------------------------------------------------- API


def osrm_ok(n=300):
    coords = [[lon, lat] for lat, lon in line(AGRA, DELHI, n)]
    return {"code": "Ok", "routes": [{"distance": 233_400, "duration": 12_720,
                                      "geometry": {"type": "LineString", "coordinates": coords}}]}


def mock_weather(mock, foggy=None):
    start = floor_hour() - 2 * 3600
    mock.get(FORECAST_URL).mock(side_effect=multi_location(lambda: wx_payload(start, foggy_local_hours=foggy)))
    mock.get(AIR_QUALITY_URL).mock(side_effect=multi_location(lambda: aq_payload(start)))


def body(**over):
    tomorrow = (datetime.now(IST) + timedelta(days=1)).replace(hour=4, minute=0, second=0, microsecond=0)
    b = {"origin": {"name": "Agra", "lat": AGRA[0], "lon": AGRA[1]},
         "destination": {"name": "New Delhi", "lat": DELHI[0], "lon": DELHI[1]},
         "mode": "car", "earliest_departure": tomorrow.isoformat(),
         "preferred_departure": (tomorrow + timedelta(hours=2)).isoformat()}
    b.update(over)
    return b


def test_route_analyze_returns_25_departures_and_recommendation(client):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(url__startswith=OSRM_BASE).mock(return_value=httpx.Response(200, json=osrm_ok()))
        mock_weather(mock, foggy={4, 5, 6, 7, 8, 9})
        r = client.post("/api/route/analyze", json=body())
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["route"]["source"] == "osrm"
    assert len(d["departures"]) == 25
    assert len(d["samples"]) <= 20
    rec, req = d["recommended"], d["requested"]
    assert rec["route_risk"] < req["route_risk"]
    assert d["risk_reduction_pct"] > 0
    assert len(rec["segments"]) == len(d["samples"]) - 1
    assert all(len(x["sample_risks"]) == len(d["samples"]) for x in d["departures"])
    assert d["drivers"] and "km" in d["drivers"][0]
    assert d["utc_offset_seconds"] == 19800


def test_route_falls_back_to_straight_line_when_osrm_down(client):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(url__startswith=OSRM_BASE).mock(return_value=httpx.Response(503))
        mock_weather(mock)
        r = client.post("/api/route/analyze", json=body(preferred_departure=None))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["route"]["source"] == "straight_line_fallback"
    assert d["requested"] is None and d["risk_reduction_pct"] is None


def test_route_validation(client):
    same = body(destination={"name": "Agra", "lat": AGRA[0], "lon": AGRA[1]})
    assert client.post("/api/route/analyze", json=same).status_code == 422
    assert client.post("/api/route/analyze", json=body(window_hours=30)).status_code == 422
    assert client.post("/api/route/analyze", json=body(step_minutes=20)).status_code == 422
    naive = body(earliest_departure="2026-12-18T04:00:00")
    r = client.post("/api/route/analyze", json=naive)
    assert r.status_code == 422 and "timezone" in r.json()["error"]["message"]
    far = body(earliest_departure=(datetime.now(IST) + timedelta(days=5)).isoformat())
    assert client.post("/api/route/analyze", json=far).json()["error"]["code"] == "out_of_forecast_range"
    too_long = body(destination={"name": "Chennai", "lat": 13.08, "lon": 80.27})
    assert client.post("/api/route/analyze", json=too_long).json()["error"]["code"] == "route_too_long"
