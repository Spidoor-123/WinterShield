import httpx
import respx

from app.clients.openmeteo import AIR_QUALITY_URL, FORECAST_URL, GEOCODING_URL
from tests.conftest import aq_payload, floor_hour, wx_payload


def mock_open_meteo(mock: respx.MockRouter, foggy: set[int] | None = None) -> None:
    start = floor_hour() - 2 * 3600
    mock.get(FORECAST_URL).mock(return_value=httpx.Response(200, json=wx_payload(start, foggy_local_hours=foggy)))
    mock.get(AIR_QUALITY_URL).mock(return_value=httpx.Response(200, json=aq_payload(start)))


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["store"] == "memory"


def test_unknown_route_uses_error_envelope(client):
    r = client.get("/api/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_risk_point_returns_48_rows(client):
    with respx.mock(assert_all_called=False) as mock:
        mock_open_meteo(mock, foggy=set(range(0, 10)) | {22, 23})
        r = client.get("/api/risk/point", params={"lat": 28.61, "lon": 77.21})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["hourly"]) == 48
    assert body["now"] == body["hourly"][0]
    assert body["peak_next_24h"]["overall"] >= 75  # foggy nights in the next 24 h
    assert body["peak_next_24h"]["level"] == "severe"
    assert all(0 <= row["overall"] <= 100 for row in body["hourly"])
    assert body["drivers"]
    assert body["replay"] is None


def test_risk_point_is_cached(client):
    with respx.mock(assert_all_called=False) as mock:
        mock_open_meteo(mock)
        client.get("/api/risk/point", params={"lat": 28.61, "lon": 77.21})
        client.get("/api/risk/point", params={"lat": 28.61, "lon": 77.21})
        assert mock.calls.call_count == 2  # one forecast + one air-quality call, second request cached


def test_risk_point_validation(client):
    assert client.get("/api/risk/point", params={"lat": 120, "lon": 77}).status_code == 422
    r = client.get("/api/risk/point", params={"lat": 28, "lon": 77, "mode": "rocket"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_request"


def test_risk_point_upstream_down_returns_clean_error(client):
    with respx.mock(assert_all_called=False) as mock:
        mock.get(FORECAST_URL).mock(return_value=httpx.Response(500))
        mock.get(AIR_QUALITY_URL).mock(return_value=httpx.Response(500))
        r = client.get("/api/risk/point", params={"lat": 28.61, "lon": 77.21})
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "upstream_unavailable"


def test_air_quality_failure_still_returns_weather(client):
    start = floor_hour() - 3600
    with respx.mock(assert_all_called=False) as mock:
        mock.get(FORECAST_URL).mock(return_value=httpx.Response(200, json=wx_payload(start)))
        mock.get(AIR_QUALITY_URL).mock(return_value=httpx.Response(500))
        r = client.get("/api/risk/point", params={"lat": 26.85, "lon": 80.95})
    assert r.status_code == 200
    assert r.json()["now"]["naqi"] is None


def test_geocode_prefers_india(client):
    payload = {"results": [
        {"name": "Agra", "country": "United States", "country_code": "US", "latitude": 1.0, "longitude": 2.0},
        {"name": "Agra", "admin1": "Uttar Pradesh", "country": "India", "country_code": "IN",
         "latitude": 27.18, "longitude": 78.01},
    ]}
    with respx.mock() as mock:
        mock.get(GEOCODING_URL).mock(return_value=httpx.Response(200, json=payload))
        r = client.get("/api/geocode", params={"q": "Agra"})
    assert r.status_code == 200
    assert r.json()[0]["country"] == "India"


def test_geocode_min_length_and_empty(client):
    assert client.get("/api/geocode", params={"q": "a"}).status_code == 422
    with respx.mock() as mock:
        mock.get(GEOCODING_URL).mock(return_value=httpx.Response(200, json={}))
        assert client.get("/api/geocode", params={"q": "zzzz"}).json() == []
