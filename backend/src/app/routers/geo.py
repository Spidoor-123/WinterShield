from typing import Annotated

from fastapi import APIRouter, Query

from app.clients import openmeteo

router = APIRouter()


@router.get("/geocode")
async def geocode(q: Annotated[str, Query(min_length=2, max_length=80)]) -> list[dict]:
    """Up to 6 places matching `q`, Indian results first."""
    places = await openmeteo.geocode(q.strip())
    return [
        {"name": p["name"], "admin1": p["admin1"], "country": p["country"], "lat": p["lat"], "lon": p["lon"]}
        for p in places
    ]
