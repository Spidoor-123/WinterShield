"""Response schema for Gemini structured output.

Gemini-compatible on purpose: only str/int/list and nested models, every field required,
no defaults, unions, dicts or Literals. Enum-like fields are validated after parsing.
"""

from __future__ import annotations

from pydantic import BaseModel


class ActionItem(BaseModel):
    priority: int  # 1 = do first
    when: str  # e.g. "Before 6:30 AM", "Tonight"
    action: str  # imperative, ≤ 120 chars
    why: str  # cites a specific number from the report, ≤ 140 chars
    category: str  # travel | health | home | work | kids


class ActionPlan(BaseModel):
    headline: str  # ≤ 90 chars
    overall_level: str  # low | moderate | high | severe (copied from the report)
    summary: str  # 2–3 sentences
    best_time: str  # best departure or outdoor window, or "Not applicable"
    actions: list[ActionItem]  # 4–7
    avoid: list[str]  # 2–4
    emergency_note: str  # helplines when high/severe, else ""
    language: str  # "en" | "hi"


CATEGORIES = ("travel", "health", "home", "work", "kids")
LEVELS = ("low", "moderate", "high", "severe")
