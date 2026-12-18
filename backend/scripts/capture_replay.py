"""Capture the live forecast for the demo presets into a replay fixture (plan §6.6).

    cd backend; .venv\\Scripts\\python scripts\\capture_replay.py

Run it on an evening or early morning when fog is forecast for the plains (check the Risk Map
first). It saves the preset cities, the two preset routes (geometry + every sample point) and the
North India grid to src/app/fixtures/replay_fog_morning.json. Serve it with ?replay=fog-morning.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app.clients import openmeteo, osrm  # noqa: E402
from app.engine import grid  # noqa: E402
from app.engine.route import resample  # noqa: E402
from app.replay import FIXTURES, REPLAYS  # noqa: E402
from app.store import MemoryStore  # noqa: E402

NAME = "fog-morning"

# Must match the frontend presets exactly (routes are looked up by their rounded coordinates).
CITIES = {
    "New Delhi": (28.6139, 77.209),
    "Lucknow": (26.8467, 80.9462),
    "Amritsar": (31.634, 74.8723),
    "Patna": (25.5941, 85.1376),
    "Kanpur": (26.4499, 80.3319),
    "Shimla": (31.1048, 77.1734),
}
ROUTES = [
    ((27.1767, 78.0081), (28.6139, 77.209)),  # Agra → New Delhi (Yamuna Expressway)
    ((28.5355, 77.391), (28.4595, 77.0266)),  # Noida → Gurugram
]


async def capture() -> dict:
    store = MemoryStore()
    now = int(time.time())
    points: list[tuple[float, float]] = [(round(a, 2), round(b, 2)) for a, b in CITIES.values()]
    routes: dict[str, dict] = {}
    for o, d in ROUTES:
        r = await osrm.get_route(o, d, store)
        if r["source"] != "osrm":
            raise SystemExit(f"OSRM is down ({o} → {d}); try again later so the replay has the real road.")
        routes[osrm.route_key(o, d)] = r
        points += [(round(s["lat"], 2), round(s["lon"], 2)) for s in resample(r["geometry"], r["distance_km"])]

    unique = list(dict.fromkeys(points))
    fetched: list[dict] = []
    async with openmeteo.make_client() as client:
        for i in range(0, len(unique), openmeteo.CHUNK):
            fetched += await openmeteo.fetch_chunk(client, unique[i : i + openmeteo.CHUNK])

    return {
        "name": NAME,
        "captured_at": datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "captured_t": now,
        "points": {openmeteo.key_for(p["lat"], p["lon"]): p for p in fetched},
        "routes": routes,
        "grid": await grid.scan(now),
    }


def main() -> int:
    data = asyncio.run(capture())
    FIXTURES.mkdir(exist_ok=True)
    path = FIXTURES / REPLAYS[NAME]
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    fog_max = max((f for p in data["grid"]["points"] for f in p["fog"] if f is not None), default=0)
    print(f"Saved {path.name}: {len(data['points'])} points, {len(data['routes'])} routes, "
          f"grid fog max {fog_max}, {path.stat().st_size // 1024} KB, captured {data['captured_at']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
