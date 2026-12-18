"""Gemini action-plan generation with caching, a hard timeout, validation and rule-based fallback.

Flow: build compact prompt → cache lookup → Gemini (structured JSON) → validate/repair →
cache. Any failure (no key, timeout, quota, invalid JSON twice) → rule-based plan.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from pydantic import ValidationError

from app.ai import fallback, prompts
from app.ai.schemas import CATEGORIES, LEVELS, ActionItem, ActionPlan
from app.config import get_settings
from app.store import Store

log = logging.getLogger("wintershield.ai")

AI_TTL = 60 * 60
TIMEOUT_S = 20.0  # total budget for all model calls; API Gateway's hard limit is ~30 s
PRIMARY_TIMEOUT_S = 10.0  # the main model's share when a fallback model is configured
MIN_ATTEMPT_S = 3.0  # don't start a call with less time than this left
MAX_OUTPUT_TOKENS = 4096  # thinking tokens count against this on Gemini 3 models


class InvalidResponse(Exception):
    """Gemini answered, but not with a usable plan."""


@lru_cache
def _client() -> Any:
    from google import genai
    from google.genai import types

    s = get_settings()
    return genai.Client(api_key=s.gemini_api_key, http_options=types.HttpOptions(timeout=int(TIMEOUT_S * 1000)))


async def call_model(prompt: str, model: str) -> ActionPlan:
    """One Gemini call. Raises InvalidResponse if the output doesn't parse into an ActionPlan."""
    from google.genai import types

    config = types.GenerateContentConfig(
        system_instruction=prompts.SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=ActionPlan,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        # Low thinking keeps latency well under the API Gateway limit; the hard reasoning
        # (risk scores) is already done deterministically before the model sees the report.
        thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
    )
    resp = await _client().aio.models.generate_content(model=model, contents=prompt, config=config)
    parsed = getattr(resp, "parsed", None)
    if isinstance(parsed, ActionPlan):
        return parsed
    text = getattr(resp, "text", None)
    if not text:
        raise InvalidResponse("empty response")
    try:
        return ActionPlan.model_validate_json(text)
    except ValidationError as exc:
        raise InvalidResponse(str(exc)) from exc


def _trim(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def validate_plan(plan: ActionPlan, level: str, language: str, backup: ActionPlan) -> ActionPlan:
    """Enforce the contract the UI relies on, whatever the model returned.

    overall_level is forced to the report's level; actions are sorted, renumbered and kept to
    4–7 (topped up from the rule-based plan if needed); strings are trimmed.
    """
    actions = sorted(plan.actions, key=lambda a: a.priority)
    actions = [a for a in actions if a.action.strip()][:7]
    for extra in backup.actions:
        if len(actions) >= 4:
            break
        if all(extra.action != a.action for a in actions):
            actions.append(extra)
    fixed = [
        ActionItem(
            priority=i + 1,
            when=_trim(a.when, 40),
            action=_trim(a.action, 120),
            why=_trim(a.why, 140),
            category=a.category if a.category in CATEGORIES else "travel",
        )
        for i, a in enumerate(actions)
    ]
    avoid = [_trim(x, 100) for x in plan.avoid if x.strip()][:4]
    for extra in backup.avoid:
        if len(avoid) >= 2:
            break
        if extra not in avoid:
            avoid.append(extra)
    return ActionPlan(
        headline=_trim(plan.headline, 90),
        overall_level=level if level in LEVELS else plan.overall_level,
        summary=_trim(plan.summary, 400),
        best_time=_trim(plan.best_time, 80),
        actions=fixed,
        avoid=avoid,
        emergency_note=_trim(plan.emergency_note, 160) if level in ("high", "severe") else "",
        language=language,
    )


def _now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


async def action_plan(kind: str, report: dict, persona: str, language: str, store: Store, name: str = "") -> dict:
    """Return {plan, source: "gemini"|"rules", model, cached, generated_at, reason?}."""
    settings = get_settings()
    if kind == "route":
        prompt, level = prompts.route_prompt(report, persona, language), prompts.route_overall_level(report)
    else:
        prompt, level = prompts.place_prompt(report, name, persona, language), prompts.place_overall_level(report)
    backup = fallback.rule_based_plan(kind, report, persona, language)

    def rules(reason: str) -> dict:
        return {"plan": backup.model_dump(), "source": "rules", "model": None, "cached": False,
                "generated_at": _now_iso(), "reason": reason}

    if not settings.gemini_configured:
        return rules("no_api_key")

    models = [m for m in dict.fromkeys([settings.gemini_model, settings.gemini_fallback_model]) if m]
    key = hashlib.sha256(f"{prompts.PROMPT_VERSION}\n{'|'.join(models)}\n{prompt}".encode()).hexdigest()
    cached = store.get("AI", key)
    if cached:
        return {**cached, "cached": True}

    # Main model first (10 s when a fallback exists), then the fallback model with what is left of
    # the 20 s budget. Unusable output is retried once on the same model if time allows.
    loop = asyncio.get_running_loop()
    deadline = loop.time() + TIMEOUT_S
    plan: ActionPlan | None = None
    used: str | None = None
    reason = "ai_error"
    for i, model in enumerate(models):
        last = i == len(models) - 1
        for attempt in range(2):
            remaining = deadline - loop.time()
            if remaining < MIN_ATTEMPT_S:
                break
            budget = remaining if last else min(remaining, PRIMARY_TIMEOUT_S)
            try:
                plan = await asyncio.wait_for(call_model(prompt, model), timeout=budget)
                used = model
                break
            except InvalidResponse as exc:
                reason = "invalid_output"
                log.warning("%s returned an invalid plan (attempt %d): %s", model, attempt + 1, exc)
            except TimeoutError:
                reason = "timeout"
                log.warning("%s timed out after %.0f s", model, budget)
                break
            except Exception as exc:  # quota (429), overload (503), auth, network, model not found …
                code = getattr(exc, "code", None)
                reason = "quota" if code == 429 else "ai_error"
                log.warning("%s call failed: %s: %s", model, type(exc).__name__, exc)
                if code in (500, 503) and attempt == 0:  # "high demand" spikes are short-lived
                    await asyncio.sleep(0.8)
                    continue
                break
        if plan is not None:
            break
    if plan is None:
        return rules(reason)

    result = {
        "plan": validate_plan(plan, level, language, backup).model_dump(),
        "source": "gemini",
        "model": used,
        "cached": False,
        "generated_at": _now_iso(),
    }
    store.put("AI", key, result, ttl_seconds=AI_TTL)
    return result
