from fastapi import APIRouter

from app.config import VERSION, get_settings
from app.store import get_store

router = APIRouter()


@router.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "env": s.app_env,
        "gemini_configured": s.gemini_configured,
        "store": get_store().kind,
        "version": VERSION,
    }
