"""AWS Lambda entry points: the HTTP API and the two scheduled jobs."""

from __future__ import annotations

import asyncio
import logging
import time

from mangum import Mangum

from app.clients.notifier import get_notifier
from app.engine.alerts import run_nightly
from app.engine.grid import run_grid_scan
from app.main import app
from app.store import get_store

log = logging.getLogger("wintershield.jobs")

# HTTP API payload v2; route paths keep their /api prefix because the proxy forwards the full path.
api_handler = Mangum(app, lifespan="off")


def grid_scan_handler(event, context):  # noqa: ARG001 - Lambda signature
    """EventBridge Scheduler, every 3 hours: refresh the North India map grid."""
    started = time.monotonic()
    result = asyncio.run(run_grid_scan(get_store()))
    log.info("grid_scan_handler finished in %.1f s: %s", time.monotonic() - started, result)
    return result


def alert_handler(event, context):  # noqa: ARG001 - Lambda signature
    """EventBridge Scheduler, 21:00 Asia/Kolkata: email every confirmed subscriber their commute plan."""
    started = time.monotonic()
    result = asyncio.run(run_nightly(get_store(), get_notifier()))
    log.info("alert_handler finished in %.1f s: %s", time.monotonic() - started, result)
    return result
