import asyncio

import httpx
import respx

from app.clients.openmeteo import AIR_QUALITY_URL, FORECAST_URL
from app.engine import grid
from app.store import MemoryStore
from tests.conftest import aq_payload, floor_hour, multi_location, wx_payload


def gmt_wx():
    # Grid calls use timezone=GMT: offset 0, UTC hour boundaries. Foggy 00–03 UTC = 05:30–09:30 IST.
    return wx_payload(floor_hour() - 3600, offset=0, foggy_local_hours={0, 1, 2, 3})


def gmt_aq():
    return aq_payload(floor_hour() - 3600, pm25=120.0, pm10=200.0)


def mock_grid(mock: respx.MockRouter) -> None:
    mock.get(FORECAST_URL).mock(side_effect=multi_location(gmt_wx))
    mock.get(AIR_QUALITY_URL).mock(side_effect=multi_location(gmt_aq))


def test_grid_points_cover_north_india():
    pts = grid.grid_points()
    assert len(pts) == 9 * 16 == 144
    assert pts[0] == (24.0, 73.0) and pts[-1] == (32.0, 88.0)


def test_scan_builds_aligned_24h_grid():
    with respx.mock() as mock:
        mock_grid(mock)
        g = asyncio.run(grid.scan())
        # 144 points in chunks of 50 → 3 forecast + 3 air-quality calls
        assert mock.calls.call_count == 6
    assert len(g["times"]) == 24
    assert g["times"][0] == floor_hour()
    assert all(b - a == 3600 for a, b in zip(g["times"], g["times"][1:], strict=False))
    assert len(g["points"]) == 144
    p = g["points"][0]
    assert len(p["fog"]) == len(p["naqi"]) == 24
    assert max(p["fog"]) >= 85  # the foggy early-morning hours
    assert min(p["fog"]) <= 10
    assert p["naqi"][0] == 300  # PM2.5 120 → 300 (top of "Poor")
    assert g["aq_available"] is True
    assert g["utc_offset_seconds"] == 19800


def test_failed_scan_keeps_previous_grid():
    store = MemoryStore()
    store.put(grid.GRID_PK, grid.GRID_SK, {"generated_at": "old", "generated_t": 1, "points": []})
    with respx.mock() as mock:
        mock.get(FORECAST_URL).mock(return_value=httpx.Response(500))
        mock.get(AIR_QUALITY_URL).mock(return_value=httpx.Response(500))
        result = asyncio.run(grid.run_grid_scan(store))
    assert result["ok"] is False and result["kept_previous"] is True
    assert store.get(grid.GRID_PK, grid.GRID_SK)["generated_at"] == "old"


def test_latest_grid_serves_stale_grid_when_refresh_fails():
    store = MemoryStore()
    store.put(grid.GRID_PK, grid.GRID_SK, {"generated_at": "old", "generated_t": 1, "points": []})
    with respx.mock() as mock:
        mock.get(FORECAST_URL).mock(return_value=httpx.Response(429))
        mock.get(AIR_QUALITY_URL).mock(return_value=httpx.Response(429))
        g = asyncio.run(grid.latest_grid(store, max_age_s=3600))
    assert g["generated_at"] == "old"


def test_map_grid_endpoint_computes_on_demand_then_caches(client):
    with respx.mock() as mock:
        mock_grid(mock)
        r1 = client.get("/api/map/grid")
        r2 = client.get("/api/map/grid")
        assert mock.calls.call_count == 6  # second request served from GRID#latest
    assert r1.status_code == 200
    assert r1.json() == r2.json()
    assert len(r1.json()["points"]) == 144
