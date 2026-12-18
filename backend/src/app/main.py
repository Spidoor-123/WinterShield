"""FastAPI application. All routes live under /api (API Gateway forwards the full path)."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import replay
from app.config import VERSION, get_settings
from app.errors import ApiError, install_error_handlers
from app.routers import ai, alerts, geo, grid, health, risk, route

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="WinterShield API", version=VERSION)

    # Locally FastAPI handles CORS. On AWS, API Gateway's CorsConfiguration takes over
    # (it ignores CORS headers from the integration), so this is harmless there.
    origins = ["*"] if settings.allowed_origin == "*" else [settings.allowed_origin]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["content-type", "x-replay"],
    )
    install_error_handlers(app)

    @app.middleware("http")
    async def replay_mode(request: Request, call_next):
        """?replay=<name> or X-Replay: <name> serves captured data for this request (plan §6.6).
        Alerts are excluded: a replayed forecast must never be emailed to anyone."""
        name = (request.headers.get("x-replay") or request.query_params.get("replay") or "").strip()
        if not name or name == "off" or request.url.path.startswith("/api/alerts"):
            return await call_next(request)
        try:
            token = replay.activate(name)
        except ApiError as exc:
            return JSONResponse({"error": {"code": exc.code, "message": exc.message}}, status_code=exc.status)
        try:
            return await call_next(request)
        finally:
            replay.deactivate(token)

    for module in (health, geo, risk, route, ai, grid, alerts):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
