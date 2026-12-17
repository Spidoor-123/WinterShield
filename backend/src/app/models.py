"""Pydantic request models (responses are plain dicts built by the engine)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Mode = Literal["car", "two_wheeler", "truck", "bus"]


class Place(BaseModel):
    name: str = Field(default="", max_length=80)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RouteRequest(BaseModel):
    origin: Place
    destination: Place
    mode: Mode = "car"
    earliest_departure: datetime | None = None
    preferred_departure: datetime | None = None
    window_hours: int = Field(default=12, ge=1, le=24)
    step_minutes: Literal[15, 30, 60] = 30

    @field_validator("earliest_departure", "preferred_departure")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("must include a timezone offset, e.g. 2026-12-18T06:00:00+05:30")
        return v
