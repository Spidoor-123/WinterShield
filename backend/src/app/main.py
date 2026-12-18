"""FastAPI application. All routes live under /api (API Gateway forwards the full path)."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import VERSION, get_settings
from app.errors import install_error_handlers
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

    for module in (health, geo, risk, route, ai, grid, alerts):
        app.include_router(module.router, prefix="/api")
    return app


app = create_app()
