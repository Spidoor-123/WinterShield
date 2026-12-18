"""Application settings, read from environment variables.

Locally, values come from `backend/.env` (loaded with python-dotenv). On AWS (APP_ENV=aws)
they come from the Lambda environment set by the SAM template.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

VERSION = "0.1.0"


def _load_dotenv() -> None:
    if os.getenv("APP_ENV", "local") == "aws":
        return
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover - dotenv is a runtime dep, but stay safe
        return
    # backend/.env  (this file is backend/src/app/config.py)
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class Settings:
    app_env: str
    gemini_api_key: str
    gemini_model: str
    table_name: str
    alerts_topic_arn: str
    allowed_origin: str
    # Tried when the main model times out or errors (Flash can queue for a long time on the free
    # tier while Flash-Lite answers in ~2 s). Empty string disables the fallback model.
    gemini_fallback_model: str = "gemini-3.5-flash-lite"

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def is_aws(self) -> bool:
        return self.app_env == "aws"


@lru_cache
def get_settings() -> Settings:
    _load_dotenv()
    return Settings(
        app_env=os.getenv("APP_ENV", "local"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash",
        table_name=os.getenv("TABLE_NAME", "").strip(),
        alerts_topic_arn=os.getenv("ALERTS_TOPIC_ARN", "").strip(),
        allowed_origin=os.getenv("ALLOWED_ORIGIN", "*").strip() or "*",
        gemini_fallback_model=os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip(),
    )
