from fastapi import APIRouter

from app.config import get_settings
from app.engine.grid import latest_grid
from app.store import get_store

router = APIRouter()


@router.get("/map/grid")
async def map_grid() -> dict:
    """Latest North India grid. On AWS the scheduler refreshes it every 3 h, so only a missing or
    very old grid (scheduler broken) triggers an on-demand scan; locally there is no scheduler."""
    max_age = 6 * 3600 if get_settings().is_aws else 3 * 3600
    return await latest_grid(get_store(), max_age_s=max_age)
