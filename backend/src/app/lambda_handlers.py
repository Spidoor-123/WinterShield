"""AWS Lambda entry points: the HTTP API and the two scheduled jobs."""

from __future__ import annotations

from mangum import Mangum

from app.main import app

api_handler = Mangum(app, lifespan="off")
