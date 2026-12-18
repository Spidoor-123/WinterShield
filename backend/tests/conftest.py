"""Shared fixtures: synthetic Open-Meteo payloads and a fresh app/store per test."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app import store as store_module
from app.ai import gemini as gemini_module
from app.clients import notifier as notifier_module
from app.config import Settings
from app.main import app


@pytest.fixture(autouse=True)
def fresh_store():
    store_module.get_store.cache_clear()
    notifier_module.get_notifier.cache_clear()
    yield
    store_module.get_store.cache_clear()
    notifier_module.get_notifier.cache_clear()


@pytest.fixture(autouse=True)
def no_real_gemini(monkeypatch):
    """Tests never call the real Gemini API, whatever key is in backend/.env.
    Tests that need a key override this with their own fake settings."""
    s = Settings(app_env="local", gemini_api_key="", gemini_model="gemini-test", table_name="",
                 alerts_topic_arn="", allowed_origin="*")
    monkeypatch.setattr(gemini_module, "get_settings", lambda: s)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def floor_hour(t: float | None = None) -> int:
    return int((time.time() if t is None else t) // 3600 * 3600)


def wx_payload(start: int, hours: int = 72, *, foggy_local_hours: set[int] | None = None, offset: int = 19800) -> dict:
    """A single-location forecast. Local hours in `foggy_local_hours` are saturated, calm, 100 m vis."""
    foggy_local_hours = foggy_local_hours or set()
    times = [start + 3600 * i for i in range(hours)]
    foggy = [((t + offset) // 3600) % 24 in foggy_local_hours for t in times]
    return {
        "utc_offset_seconds": offset,
        "hourly": {
            "time": times,
            "temperature_2m": [8.0 if f else 20.0 for f in foggy],
            "relative_humidity_2m": [99 if f else 45 for f in foggy],
            "dew_point_2m": [7.8 if f else 8.0 for f in foggy],
            "apparent_temperature": [7.0 if f else 19.0 for f in foggy],
            "precipitation": [0.0] * hours,
            "cloud_cover": [10 if f else 30 for f in foggy],
            "visibility": [100 if f else 20000 for f in foggy],
            "wind_speed_10m": [3.0 if f else 12.0 for f in foggy],
            "weather_code": [45 if f else 0 for f in foggy],
        },
    }


def aq_payload(start: int, hours: int = 72, pm25: float = 40.0, pm10: float = 80.0) -> dict:
    return {
        "utc_offset_seconds": 19800,
        "hourly": {
            "time": [start + 3600 * i for i in range(hours)],
            "pm2_5": [pm25] * hours,
            "pm10": [pm10] * hours,
        },
    }


def multi_location(payload_fn):
    """respx side effect: answer a (possibly multi-location) Open-Meteo call with one payload per point."""
    import httpx

    def _handler(request):
        n = len(request.url.params.get("latitude", "0").split(","))
        body = payload_fn()
        return httpx.Response(200, json=body if n == 1 else [body] * n)

    return _handler
