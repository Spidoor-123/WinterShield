"""Run the grid job once, exactly as the scheduled Lambda would, and print a summary.

    cd backend; .venv\\Scripts\\python scripts\\run_grid_scan.py

Uses DynamoDB if TABLE_NAME is set in backend/.env, otherwise an in-memory store (so the result
is only printed, not kept).
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app.engine.grid import GRID_PK, GRID_SK, run_grid_scan  # noqa: E402
from app.store import get_store  # noqa: E402


def main() -> int:
    store = get_store()
    result = asyncio.run(run_grid_scan(store))
    print(result)
    grid = store.get(GRID_PK, GRID_SK)
    if not grid:
        return 1
    fogs = [f for p in grid["points"] for f in p["fog"] if f is not None]
    aqis = [a for p in grid["points"] for a in p["naqi"] if a is not None]
    print(f"store={store.kind} points={len(grid['points'])} hours={len(grid['times'])}")
    print(f"fog max={max(fogs, default=None)} cells>=75: {sum(f >= 75 for f in fogs)}")
    print(f"naqi max={max(aqis, default=None)} mean={round(sum(aqis) / len(aqis)) if aqis else None}")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
