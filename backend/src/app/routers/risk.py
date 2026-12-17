from typing import Annotated

from fastapi import APIRouter, Query

from app.engine.brief import point_brief
from app.engine.risk import MODES
from app.errors import ApiError
from app.store import get_store

router = APIRouter()


@router.get("/risk/point")
async def risk_point(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    mode: str = "car",
) -> dict:
    if mode not in MODES:
        raise ApiError(422, "invalid_request", f"mode must be one of: {', '.join(MODES)}")
    return await point_brief(lat, lon, mode, get_store())
