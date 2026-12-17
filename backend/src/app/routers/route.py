from fastapi import APIRouter

from app.engine.route import analyze_route
from app.models import RouteRequest
from app.store import get_store

router = APIRouter()


@router.post("/route/analyze")
async def route_analyze(req: RouteRequest) -> dict:
    """Scan departure times along the road route and recommend the safest one."""
    return await analyze_route(req, get_store())
