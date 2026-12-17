from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from app.ai.gemini import action_plan
from app.ai.prompts import PERSONAS
from app.engine.brief import point_brief
from app.engine.route import analyze_route
from app.errors import ApiError
from app.models import Mode, RouteRequest
from app.store import get_store

router = APIRouter()

Persona = Literal["commuter", "two_wheeler_rider", "truck_driver", "school_admin", "parent",
                  "elderly_sensitive", "outdoor_worker"]


class ActionPlanRequest(BaseModel):
    """The client only says *what* to plan for; the server recomputes the report from (cached)
    data, so a client can never feed the model made-up numbers."""

    type: Literal["place", "route"]
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    name: str = Field(default="", max_length=80)
    mode: Mode = "car"
    route_request: RouteRequest | None = None
    persona: Persona = "commuter"
    language: Literal["en", "hi"] = "en"

    @model_validator(mode="after")
    def _check(self) -> "ActionPlanRequest":
        if self.type == "place" and (self.lat is None or self.lon is None):
            raise ValueError("lat and lon are required for a place plan")
        if self.type == "route" and self.route_request is None:
            raise ValueError("route_request is required for a route plan")
        return self


@router.get("/ai/personas")
def personas() -> dict:
    return PERSONAS


@router.post("/ai/action-plan")
async def create_action_plan(req: ActionPlanRequest) -> dict:
    store = get_store()
    if req.type == "place":
        report = await point_brief(req.lat, req.lon, req.mode, store)  # type: ignore[arg-type]
        if not report["hourly"]:
            raise ApiError(502, "upstream_unavailable", "No forecast data for this place.")
    else:
        report = await analyze_route(req.route_request, store)  # type: ignore[arg-type]
    return await action_plan(req.type, report, req.persona, req.language, store, name=req.name)
