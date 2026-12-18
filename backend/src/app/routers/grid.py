from fastapi import APIRouter

from app import replay
from app.config import get_settings
from app.engine.grid import latest_grid
from app.errors import ApiError
from app.store import get_store

router = APIRouter()


@router.get("/map/grid")
async def map_grid() -> dict:
    """Latest North India grid. On AWS the scheduler refreshes it every 3 h, so only a missing or
    very old grid (scheduler broken) triggers an on-demand scan; locally there is no scheduler."""
    if replay.current():
        g = replay.grid()
        if g is None:
            raise ApiError(404, "replay_unavailable", "This replay has no map grid.")
        return {**g, "replay": replay.info()}
    max_age = 6 * 3600 if get_settings().is_aws else 3 * 3600
    return {**await latest_grid(get_store(), max_age_s=max_age), "replay": None}
