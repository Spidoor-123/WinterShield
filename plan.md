# WinterShield — AI-Powered Winter Risk Intelligence (Build Plan)

> **Hackathon:** WeMakeDevs × AWS Builder Center "Winter Hacks" (Dec 17–20, 2026, form closes midnight IST Dec 20).
> **Theme:** "Build for winter, run it on AWS."
> **Stack:** React (Vite + TypeScript) frontend · Python (FastAPI) backend · AWS (Lambda, API Gateway, DynamoDB, EventBridge Scheduler, SNS, Amplify Hosting) · Google Gemini API for the AI layer.

---

## 0. Instructions for Claude Code (read this first)

You are building this project from scratch in this folder. Follow these rules:

1. **Read this whole file before writing any code.** Then build in the phase order in §15. Do not skip ahead.
2. **Run `git init` first** and commit after every phase with a clear message. The hackathon disqualifies repos whose history predates the event, so all history must start now.
3. **Every feature must work end to end with real data.** No silent stubs. If something cannot work (missing key, network failure), use the documented fallback and show it in the UI. Never crash.
4. **Fallbacks are mandatory:** no Gemini key or a Gemini error → rule-based action plan (§10.5). No AWS → in-memory store and console "outbox" (§8, §12). Routing API down → straight-line route (§6.4).
5. **After each phase, run the checks listed for it** (tests, lint, build, a manual curl) and fix failures before moving on.
6. **Ask the human only for the items in §13.3** (Gemini key, AWS credentials, a test email). Everything else you decide yourself, using this plan.
7. **Never commit secrets.** `.env` files are git-ignored; ship `.env.example` files.
8. Use the **current stable versions** of every library at build time. Where an API changed (Tailwind v4, react-leaflet, google-genai), follow the library's current docs, not memory.
9. Keep the code clean, typed, and commented where the logic is non-obvious (risk formulas especially), because judges will read the repo.

---

## 1. The pitch

**One line:** WinterShield tells you *when* winter will hurt you and *what to do about it*: it turns live fog, visibility, road-ice, cold and air-quality forecasts into a risk score for your exact route and hour, finds the safest time to leave, and writes a personal action plan in English or Hindi.

**The problem (India, winter):**
- Dense fog across the Indo-Gangetic plain causes multi-vehicle pile-ups on highways and expressways every December–January, and delays trains and flights.
- Winter smog pushes AQI to "Very Poor/Severe" in North Indian cities; people don't know when it is safe to walk, run, or send kids out.
- Cold waves hurt the elderly, outdoor workers and the homeless. Coal *angithi* heaters in closed rooms cause carbon-monoxide deaths each winter.
- Weather apps show raw numbers (visibility 180 m, PM2.5 210). People need a **decision**: *leave at 10:30 instead of 7:00*, *wear an N95*, *don't run the heater with windows shut*.

**Who it is for (personas, selectable in the app):**
| Persona | What they need |
|---|---|
| Daily commuter (car / two-wheeler) | Safe departure time, fog stretches on the route |
| Truck / bus driver | Highway fog segments, rest-stop timing |
| School / office admin | Should we delay start time tomorrow? |
| Parent / caregiver | Is it safe for kids outside, best outdoor window |
| Elderly / health-sensitive (asthma, heart) | AQI and cold exposure, indoor safety |
| Outdoor worker | Cold exposure, breaks, protective gear |

**Why it stands out (say these in the demo and writeup):**
1. **Route × Time intelligence, not just "fog alert".** We scan 25 departure times over 12 hours along the real road route and show a risk-vs-departure curve: *"Leave at 10:30 → 63% lower risk."* Most entries will only show a city-level alert.
2. **Explainable, physics-based risk engine.** Scores come from dew-point spread, humidity, wind, visibility, temperature, PM2.5/PM10 (Indian CPCB AQI), not from an LLM guessing. Each score lists its drivers. The LLM only turns grounded numbers into actions.
3. **Gemini action plans, grounded and structured.** JSON-schema output, persona-aware, bilingual (English/Hindi), with a deterministic fallback so the demo never breaks.
4. **Proactive, serverless alerts on AWS.** EventBridge Scheduler runs every night at 9 PM IST, checks each subscriber's commute for tomorrow morning, and emails the best departure time through SNS.
5. **Live North India fog and smog map** refreshed every 3 hours by a scheduled Lambda, with a 24-hour time slider.
6. **India-first details:** CPCB National AQI (not US AQI), Hindi output, NHAI helpline 1033 and emergency 112, angithi/CO warnings.

---

## 2. Scope

### P0 — must ship (the demo depends on these)
- Location search + browser geolocation + preset city chips.
- **Today's Brief** page: four risk gauges (Fog/Visibility, Road, Air, Cold), overall level, 48-hour timeline chart, risk drivers, Clear Air Window.
- **Route Guard** page: origin/destination, departure scan, risk-colored route map, risk-vs-departure chart, recommended time.
- **AI Action Plan** (Gemini) for both Brief and Route, persona + language selectable, with rule-based fallback.
- **Risk Map** page: North India grid heatmap (fog or AQI), 24-hour slider, fed by a scheduled Lambda (every 3 hours).
- **Alerts**: subscribe email for a commute → nightly 9 PM IST email via SNS; "Send test alert now" button.
- **How it works** page that shows the formulas and the AWS architecture (judges love this).
- Deployed: backend on Lambda + API Gateway via SAM, frontend on Amplify Hosting.

### P1 — if time allows (in this order)
- **Replay mode** (`?replay=fog-morning`): serve a captured foggy-morning snapshot so the demo looks right even on a clear day (§6.6).
- Share card: "My route risk tomorrow" PNG via `html-to-image`.
- PWA manifest so it installs on a phone.

### P2 — stretch
- "Ask WinterShield" chat grounded on the current risk JSON.
- Fleet mode (several routes for a school bus operator).

**Out of scope:** user accounts/login (alerts are keyed by subscription id), native apps, paid data sources.

---

## 3. Architecture

```
                         ┌───────────────────────────────┐
  Browser (React SPA) ───►  AWS Amplify Hosting (static)  │
        │                └───────────────────────────────┘
        │ HTTPS /api/*
        ▼
 ┌──────────────────┐     ┌──────────────────────────────────────────┐
 │ API Gateway      │────►│ Lambda "ApiFunction" (FastAPI + Mangum)   │
 │ (HTTP API)       │     │  • risk engine  • route scan  • Gemini    │
 └──────────────────┘     └──────┬───────────────┬──────────┬────────┘
                                 │               │          │
                    ┌────────────▼───┐  ┌────────▼─────┐ ┌──▼─────────────┐
                    │ DynamoDB table │  │ SNS topic    │ │ External APIs  │
                    │ cache, grid,   │  │ (email       │ │ Open-Meteo     │
                    │ subscriptions, │  │  alerts)     │ │ OSRM routing   │
                    │ AI cache       │  └────────▲─────┘ │ Gemini API     │
                    └────────▲───────┘           │       └────────────────┘
                             │                   │
             ┌───────────────┴───────────────────┴──────┐
             │ EventBridge Scheduler                     │
             │  • every 3 h → GridScanFunction (map)     │
             │  • 21:00 IST → AlertFunction (commutes)   │
             └───────────────────────────────────────────┘
```

**AWS services used and why (put this table in the README and writeup):**
| Service | Role |
|---|---|
| AWS Lambda | Runs the FastAPI API and two scheduled jobs |
| Amazon API Gateway (HTTP API) | Public HTTPS endpoint for the API |
| Amazon DynamoDB | Forecast cache, map grid, subscriptions, AI response cache (TTL-expired) |
| Amazon EventBridge Scheduler | Map refresh every 3 hours; 9 PM IST commute alerts (Asia/Kolkata timezone) |
| Amazon SNS | Email alerts with per-subscriber filter policies |
| AWS Amplify Hosting | Hosts the React app from GitHub with CI/CD |
| AWS SAM (open source) | Infrastructure as code for the whole backend |
| Amazon CloudWatch | Logs and metrics for all Lambdas |

---

## 4. Tech stack

**Frontend (`frontend/`):** React + TypeScript + Vite, Tailwind CSS, React Router, TanStack Query, react-leaflet + Leaflet, Recharts, lucide-react icons, `html-to-image` (P1).

**Backend (`backend/`):** Python 3.12, FastAPI, Pydantic v2, httpx, Mangum (Lambda adapter), boto3, google-genai (official Gemini SDK), uvicorn (local), pytest + respx (tests), ruff (lint).

**Infra:** AWS SAM CLI, AWS CLI v2, Amplify Hosting.

**External data (all free, no key needed):** Open-Meteo Forecast, Open-Meteo Air Quality, Open-Meteo Geocoding, OSRM public demo router. Map tiles: CARTO dark basemap (attribution required).

---

## 5. Repository layout

```
WinterShield/
├── plan.md                      # this file
├── README.md                    # written in Phase 7
├── amplify.yml                  # Amplify build spec (monorepo: frontend/)
├── .gitignore
├── docs/
│   ├── architecture.png         # exported diagram for README/writeup (P1)
│   └── writeup.md               # hackathon writeup draft (§17)
├── backend/
│   ├── template.yaml            # AWS SAM template (§12)
│   ├── samconfig.toml           # created by `sam deploy --guided`
│   ├── requirements-dev.txt     # -r src/requirements.txt + pytest, respx, ruff, uvicorn
│   ├── .env.example
│   ├── pyproject.toml           # ruff + pytest config (pythonpath = ["src"])
│   ├── src/
│   │   ├── requirements.txt     # runtime deps only (packaged into Lambda)
│   │   └── app/
│   │       ├── __init__.py
│   │       ├── main.py          # FastAPI app, CORS, routers, error handlers
│   │       ├── config.py        # Settings from env vars
│   │       ├── lambda_handlers.py # api_handler, grid_scan_handler, alert_handler
│   │       ├── models.py        # Pydantic request/response models
│   │       ├── store.py         # Store interface + MemoryStore + DynamoStore
│   │       ├── clients/
│   │       │   ├── openmeteo.py # forecast, air quality, geocoding (+cache)
│   │       │   ├── osrm.py      # routing (+straight-line fallback)
│   │       │   └── notifier.py  # SNS or console outbox
│   │       ├── engine/
│   │       │   ├── risk.py      # fog/road/air/cold scores, levels, drivers
│   │       │   ├── aqi_india.py # CPCB NAQI from PM2.5/PM10
│   │       │   ├── timeline.py  # merge weather+AQ into hourly risk rows
│   │       │   ├── windows.py   # clear-air window, worst window
│   │       │   ├── route.py     # resample route, departure scan
│   │       │   └── grid.py      # North India grid scan
│   │       ├── ai/
│   │       │   ├── gemini.py    # client wrapper, caching, timeout, fallback
│   │       │   ├── prompts.py   # system + user prompt templates (§10)
│   │       │   ├── schemas.py   # Pydantic response schemas for Gemini
│   │       │   └── fallback.py  # rule-based action plan
│   │       ├── routers/
│   │       │   ├── health.py
│   │       │   ├── geo.py
│   │       │   ├── risk.py
│   │       │   ├── route.py
│   │       │   ├── ai.py
│   │       │   ├── grid.py
│   │       │   └── alerts.py
│   │       └── fixtures/
│   │           └── replay_fog_morning.json   # P1 replay snapshot
│   ├── scripts/
│   │   ├── capture_replay.py    # saves a real foggy forecast to fixtures
│   │   └── run_grid_scan.py     # run the grid job locally
│   └── tests/
│       ├── test_aqi_india.py
│       ├── test_risk.py
│       ├── test_route.py
│       ├── test_windows.py
│       ├── test_fallback.py
│       └── test_api.py          # FastAPI TestClient with respx-mocked HTTP
└── frontend/
    ├── .env.example             # VITE_API_URL=http://localhost:8000
    ├── index.html
    ├── public/ (favicon.svg, manifest.webmanifest)
    └── src/
        ├── main.tsx, App.tsx, index.css
        ├── lib/ (api.ts, types.ts, format.ts, risk.ts)
        ├── hooks/ (useLocation.ts, usePrefs.ts)
        ├── components/
        │   ├── layout/ (AppShell.tsx, NavBar.tsx, Footer.tsx)
        │   ├── LocationSearch.tsx, PresetChips.tsx
        │   ├── RiskGauge.tsx, RiskBadge.tsx, LevelLegend.tsx
        │   ├── TimelineChart.tsx, DepartureChart.tsx
        │   ├── RouteMap.tsx, GridMap.tsx, TimeSlider.tsx
        │   ├── ActionPlanCard.tsx, PersonaPicker.tsx, LanguageToggle.tsx
        │   ├── DriversList.tsx, ClearAirCard.tsx
        │   └── ui/ (Card.tsx, Button.tsx, Select.tsx, Skeleton.tsx, Toast.tsx, ErrorState.tsx)
        └── pages/ (BriefPage.tsx, RoutePage.tsx, MapPage.tsx, AlertsPage.tsx, HowItWorksPage.tsx, NotFound.tsx)
```

---

## 6. External data sources (exact calls)

All HTTP calls go through `httpx.AsyncClient` with `timeout=10s`, one retry on network error, and a `User-Agent: WinterShield/1.0 (hackathon project)` header. Do not put any personal data in URLs.

### 6.1 Open-Meteo Forecast
```
GET https://api.open-meteo.com/v1/forecast
  ?latitude=28.61,26.85          # comma-separated for multiple points (chunk ≤ 50)
  &longitude=77.21,80.95
  &hourly=temperature_2m,relative_humidity_2m,dew_point_2m,apparent_temperature,
          precipitation,cloud_cover,visibility,wind_speed_10m,weather_code
  &forecast_days=3
  &timezone=auto
  &timeformat=unixtime
```
- Single point → JSON object; multiple points → JSON **array** of objects. Normalize both to a list.
- Units: temperature °C, wind km/h, visibility **meters**, precipitation mm.
- Each object has `utc_offset_seconds` — use it to compute local hour.

### 6.2 Open-Meteo Air Quality
```
GET https://air-quality-api.open-meteo.com/v1/air-quality
  ?latitude=...&longitude=...
  &hourly=pm2_5,pm10
  &forecast_days=3
  &timezone=auto&timeformat=unixtime
```
Same multi-location behavior. Compute Indian NAQI ourselves (§7.2).

### 6.3 Open-Meteo Geocoding
```
GET https://geocoding-api.open-meteo.com/v1/search?name=Agra&count=6&language=en&format=json
```
Return `name, admin1, country, latitude, longitude`. Prefer `country_code == "IN"` results first but don't filter others out.

### 6.4 OSRM routing (public demo server)
```
GET https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson
```
- Coordinates are **lon,lat** order. Response: `routes[0].geometry.coordinates` (lon,lat pairs), `distance` (m), `duration` (s).
- Demo server policy: light use only. Cache each route in the store for 24 h keyed by rounded coordinates.
- **Fallback:** on error/timeout, build a straight line with 20 points, `distance = haversine × 1.25`, `duration = distance / 50 km/h`, and set `route.source = "straight_line_fallback"` so the UI shows a small notice.

### 6.5 Caching (important: free APIs + Lambda)
- Forecast + AQ per point: key `WX#{lat:.2f},{lon:.2f}`, TTL 30 min.
- Route: key `ROUTE#{lat1:.3f},{lon1:.3f}>{lat2:.3f},{lon2:.3f}`, TTL 24 h.
- Grid: key `GRID#latest`, refreshed every 3 hours by the scheduler.
- Gemini: key `AI#{sha256(prompt+model)}`, TTL 60 min.

### 6.6 Replay mode (P1, demo insurance)
`backend/scripts/capture_replay.py` calls the real APIs for the presets (Delhi point; Agra→Delhi route; grid) and writes the raw API JSON to `src/app/fixtures/replay_fog_morning.json` along with `captured_at`. When a request has `?replay=fog-morning` (or header `X-Replay: fog-morning`), the Open-Meteo clients read from this file instead of the network. The UI shows a visible banner: **"Replay: forecast captured on <date>"**. Never present replay data as live.

---

## 7. Risk engine (the core IP — implement exactly, with tests)

All scores are integers 0–100. Levels:

| Score | Level | Color |
|---|---|---|
| 0–24 | `low` | `#22c55e` |
| 25–49 | `moderate` | `#eab308` |
| 50–74 | `high` | `#f97316` |
| 75–100 | `severe` | `#ef4444` |

### 7.1 Fog / visibility score (`engine/risk.py`)

Radiation fog forms on calm, humid, clear winter nights when air cools to its dew point. We combine the model's visibility forecast with these physical signals, because model visibility alone is often wrong.

```python
def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))

def visibility_factor(vis_m: float | None) -> float:
    if vis_m is None:
        return 0.0
    if vis_m < 50:   return 1.0
    if vis_m < 200:  return 0.85
    if vis_m < 500:  return 0.6
    if vis_m < 1000: return 0.35
    if vis_m < 2000: return 0.15
    return 0.0

def fog_score(temp_c, dew_c, rh, wind_kmh, vis_m, local_hour, cloud_pct) -> int:
    spread = temp_c - dew_c                                  # dew-point depression
    f_spread = clamp((3.0 - spread) / 3.0)                   # 1 when saturated
    f_rh     = clamp((rh - 85.0) / 15.0)                     # 85%→0, 100%→1
    f_wind   = 1.0 if wind_kmh <= 10 else clamp((25.0 - wind_kmh) / 15.0)
    f_night  = 1.0 if (local_hour >= 22 or local_hour <= 9) else 0.4
    f_clear  = clamp((80.0 - cloud_pct) / 80.0)              # clear sky → cooling
    physics = 0.40*f_spread + 0.25*f_rh + 0.15*f_wind + 0.12*f_night + 0.08*f_clear
    if spread > 5.0 or rh < 75.0:                            # dry air: fog unlikely
        physics *= 0.3
    return round(100 * max(visibility_factor(vis_m), 0.9 * physics))
```
Treat `None` inputs safely (missing values → that factor 0, and visibility None → 0).

### 7.2 Indian National AQI (`engine/aqi_india.py`)

CPCB breakpoints (concentration µg/m³ → index), linear interpolation `I = (Ihi-Ilo)/(Chi-Clo)*(C-Clo)+Ilo`:

| Category | Index | PM2.5 | PM10 |
|---|---|---|---|
| Good | 0–50 | 0–30 | 0–50 |
| Satisfactory | 51–100 | 31–60 | 51–100 |
| Moderate | 101–200 | 61–90 | 101–250 |
| Poor | 201–300 | 91–120 | 251–350 |
| Very Poor | 301–400 | 121–250 | 351–430 |
| Severe | 401–500 | 250+ | 430+ |

Implement with continuous segments: PM2.5 `[(0,30,0,50),(30,60,50,100),(60,90,100,200),(90,120,200,300),(120,250,300,400),(250,380,400,500)]`, PM10 `[(0,50,0,50),(50,100,50,100),(100,250,100,200),(250,350,200,300),(350,430,300,400),(430,510,400,500)]`; cap at 500. `naqi = max(sub_pm25, sub_pm10)`; return `{naqi, category, dominant}`.
Label in the UI: **"Indicative AQI (CPCB scale) from hourly forecast"** — the official index uses 24-hour averages, so be honest about that.

Air score: `air = min(100, round(naqi / 4))`.

### 7.3 Road score
```python
MODE_MULT = {"car": 1.0, "two_wheeler": 1.15, "truck": 1.10, "bus": 1.10}

def ice_score(temp_c, precip_mm, rh) -> int:
    # "Frost / slippery road" risk. Starts at +2 °C air temp (road surfaces run colder
    # than air on clear nights); full at −2 °C. Avoids flagging ice on the plains at +3 °C.
    wet = 1.0 if (precip_mm and precip_mm > 0.1) or rh >= 95 else 0.5
    return round(100 * clamp((2.0 - temp_c) / 4.0) * wet)

def road_score(fog, ice, local_hour, mode="car") -> int:
    night = local_hour >= 20 or local_hour <= 6
    base = max(fog, ice) * MODE_MULT.get(mode, 1.0)
    if night and fog >= 40:
        base += 10
    return min(100, round(base))
```

### 7.4 Cold score
`cold = round(100 * clamp((10.0 - apparent_c) / 14.0))` — 10 °C feels-like → 0, −4 °C → 100.

### 7.5 Overall and drivers
- `overall = max(fog, road, air, cold)`; `dominant` = the name of the max component.
- `drivers(row) -> list[str]` returns up to 4 short, deterministic, human sentences, e.g.:
  - `"Air is within 0.8 °C of its dew point and wind is only 4 km/h — classic radiation-fog setup."`
  - `"Forecast visibility 150 m between 05:00 and 08:00."`
  - `"PM2.5 around 212 µg/m³ → AQI 371 (Very Poor)."`
  - `"Feels like 3 °C at 06:00 — cold-exposure risk for elderly and outdoor workers."`
  Only emit a driver when its component ≥ 25.

### 7.6 Hourly timeline (`engine/timeline.py`)
Merge forecast and AQ arrays by timestamp into rows:
```json
{"t": 1797467400, "local_hour": 6, "temp_c": 7.1, "apparent_c": 4.9, "dew_c": 6.6, "rh": 97,
 "wind_kmh": 3.2, "visibility_m": 140, "precip_mm": 0, "cloud_pct": 10,
 "pm25": 188, "pm10": 260, "naqi": 351, "aqi_category": "Very Poor",
 "fog": 86, "road": 96, "air": 88, "cold": 36, "overall": 96, "level": "severe", "dominant": "road"}
```
Return the next 48 hours from "now" (drop past hours).

### 7.7 Windows (`engine/windows.py`)
- **Clear Air Window:** within the next 24 h, local hours 06–20 only, find the contiguous 2-hour window minimizing `mean(0.6*air + 0.4*cold)` where every hour has `fog < 50`. Return `{start_t, end_t, avg_naqi, avg_apparent_c, score}` or `null`.
- **Worst window:** contiguous 3-hour window with the highest mean `overall` in the next 24 h.

### 7.8 Route departure scan (`engine/route.py`)
1. Get route geometry (OSRM or fallback). Convert to `[lat, lon]`.
2. **Resample** to N points at equal along-track spacing: `spacing = max(total_km / 15, 5 km)`, N ≤ 20, always include origin and destination. Record `km` for each sample.
3. Fetch forecast + AQ for all samples in **one** multi-location call each (cached).
4. Effective duration: `duration_min × {car:1.0, two_wheeler:1.1, truck:1.25, bus:1.2}[mode]`.
5. Departure candidates: from `earliest_departure` (default: now rounded up to next 30 min) every `step_minutes` (default 30) for `window_hours` (default 12) → 25 candidates.
6. For each candidate and sample `i`: `eta_i = depart + (km_i / total_km) × duration`. Pick the hourly row at `floor((eta_i − t0)/3600)` (clamped). Segment risk `r_i = road_score(fog, ice, local_hour, mode)`.
7. `route_risk = round(0.6 × p90(r) + 0.4 × mean(r))`; also `max_risk`, `worst_segment_km`, `dominant_cause` (fog/ice).
8. `recommended` = candidate with lowest `route_risk` (ties → earliest). If the user gave `preferred_departure`, report it as `requested`, and `risk_reduction_pct = round(100 × (req − rec)/req)` when `req > 0`.
9. Return per-segment risks for both `requested` and `recommended` so the map can color the polyline (segment `i` = from sample `i` to `i+1`, colored by `max(r_i, r_{i+1})`).

### 7.9 Grid scan (`engine/grid.py`)
- Bounding box North India: lat 24.0–32.0, lon 73.0–88.0, step 1.0° → 9 × 16 = 144 points.
- Fetch forecast + AQ in chunks of 50 points. Compute `fog` and `naqi` for the next 24 hourly steps.
- Store `{generated_at, step, bbox, times:[24 unix], points:[{lat, lon, fog:[24], naqi:[24]}]}` (~30 KB) at `GRID#latest`.
- **Runs every 3 hours, not hourly.** Open-Meteo's free tier is 10,000 calls/day and each location counts as one call: hourly would be 144 × 2 APIs × 24 = 6,912 calls/day before any user traffic. Every 3 hours ≈ 2,300/day. Forecast models only update every 1–6 h anyway.
- On a 429 or error, keep the previous `GRID#latest` (never overwrite good data with nothing).
- If the item is missing when the API is called, compute on demand and store.

### 7.10 Tests (must pass)
- `aqi_india`: PM2.5 30→50, 60→100, 250→400; PM10 dominates when larger; cap at 500.
- `fog_score`: saturated calm night with vis 100 m → ≥ 85; dry windy afternoon (spread 10, rh 40, wind 25, vis 20000) → ≤ 10.
- `road_score`: two-wheeler multiplier; night bonus; cap 100.
- Route resampling: includes endpoints, monotonic `km`, N ≤ 20.
- Departure scan with synthetic hourly data where fog is high at 05:00–09:00 → recommended departure falls outside that period.
- Clear-air window returns null when every daytime hour is foggy.

---

## 8. Data model (DynamoDB single table)

Table `AppTable`: partition key `pk` (S), sort key `sk` (S), TTL attribute `ttl` (N, epoch seconds). **Store every payload as a JSON string in attribute `data`** to avoid DynamoDB's float→Decimal problem.

| Entity | pk | sk | data | ttl |
|---|---|---|---|---|
| Weather cache | `WX` | `{lat:.2f},{lon:.2f}` | forecast + AQ JSON | +30 min |
| Route cache | `ROUTE` | `{o}>{d}` | route JSON | +24 h |
| Map grid | `GRID` | `latest` | grid JSON | none |
| AI cache | `AI` | sha256 hex | ActionPlan JSON | +60 min |
| Subscription | `SUB` | `{uuid}` | subscription JSON | none |
| Outbox (local/demo) | `OUTBOX` | `{iso}#{uuid}` | message JSON | +7 days |
| Email index | `EMAILIDX` | lowercased email | `{sns_subscription_arn, sub_ids:[...]}` | none |
| Subscribe cooldown | `COOLDOWN` | lowercased email | `{}` | +10 min |

`store.py`:
```python
class Store(Protocol):
    def get(self, pk: str, sk: str) -> dict | None: ...
    def put(self, pk: str, sk: str, data: dict, ttl_seconds: int | None = None) -> None: ...
    def query(self, pk: str, limit: int = 100) -> list[dict]: ...
    def delete(self, pk: str, sk: str) -> None: ...
```
- `MemoryStore` (dict, honors TTL on read) when `TABLE_NAME` is unset.
- `DynamoStore` (boto3 resource) when set. Also check `ttl` on read, because DynamoDB deletes expired items lazily.
- `get_store()` is a cached singleton.

Subscription JSON:
```json
{"id": "uuid", "email": "x@y.com", "origin": {"name": "Noida", "lat": 28.57, "lon": 77.32},
 "destination": {"name": "Gurugram", "lat": 28.46, "lon": 77.03}, "usual_departure": "07:30",
 "mode": "car", "persona": "commuter", "language": "en", "created_at": "iso",
 "sns_subscription_arn": "arn or null", "last_sent_at": null}
```

---

## 9. API specification (FastAPI, all under `/api`)

Use Pydantic models for every request and response. Errors return `{"error": {"code": "...", "message": "..."}}` with a proper status code. Add a global exception handler so nothing leaks a stack trace.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | `{status:"ok", env, gemini_configured: bool, store: "memory"|"dynamodb", version}` |
| GET | `/api/geocode?q=` | Up to 6 places `[{name, admin1, country, lat, lon}]` (min 2 chars) |
| GET | `/api/risk/point?lat=&lon=&mode=car` | Point brief (below) |
| POST | `/api/route/analyze` | Departure scan (below) |
| POST | `/api/ai/action-plan` | Gemini action plan (§10) |
| GET | `/api/map/grid` | Latest grid JSON |
| POST | `/api/alerts/subscribe` | Create subscription + SNS email subscription |
| GET | `/api/alerts/{id}` | Subscription status |
| DELETE | `/api/alerts/{id}` | Unsubscribe |
| POST | `/api/alerts/{id}/test` | Send the alert now (demo) |
| GET | `/api/alerts/outbox` | Last 20 messages (only when `APP_ENV != aws`, for local demo) |

**`GET /api/risk/point` response**
```json
{
  "location": {"lat": 28.61, "lon": 77.21, "utc_offset_seconds": 19800},
  "generated_at": "2026-12-18T00:10:00Z",
  "replay": null,
  "now": { "...one timeline row..." },
  "peak_next_24h": {"overall": 96, "level": "severe", "t": 1797467400, "dominant": "road"},
  "hourly": [ "...48 timeline rows..." ],
  "drivers": ["...", "..."],
  "clear_air_window": {"start_t": 0, "end_t": 0, "avg_naqi": 182, "avg_apparent_c": 16.2, "score": 41},
  "worst_window": {"start_t": 0, "end_t": 0, "avg_overall": 91}
}
```

**`POST /api/route/analyze` request**
```json
{"origin": {"name": "Agra", "lat": 27.18, "lon": 78.01},
 "destination": {"name": "New Delhi", "lat": 28.61, "lon": 77.21},
 "mode": "car", "earliest_departure": "2026-12-18T04:00:00+05:30",
 "preferred_departure": "2026-12-18T06:00:00+05:30", "window_hours": 12, "step_minutes": 30}
```
Validation: `window_hours` 1–24, `step_minutes` ∈ {15, 30, 60}, route ≤ 1500 km, departure within forecast range.

**Response**
```json
{"route": {"geometry": [[27.18, 78.01], "..."], "distance_km": 233.4, "duration_min": 212, "source": "osrm"},
 "samples": [{"lat": 27.18, "lon": 78.01, "km": 0}, "..."],
 "departures": [{"depart_at": "iso", "route_risk": 71, "max_risk": 95, "level": "high", "worst_segment_km": 120, "dominant_cause": "fog"}],
 "recommended": {"depart_at": "...", "route_risk": 26, "level": "moderate", "segments": [{"i": 0, "risk": 20, "level": "low"}], "arrive_at": "..."},
 "requested": {"...same shape, or null..."},
 "risk_reduction_pct": 63,
 "drivers": ["Dense fog likely between km 90 and 160 (Mathura–Palwal stretch) from 05:00 to 08:30."]}
```
Driver text uses sample `km`; the nearest named place is optional (skip reverse geocoding).

---

## 10. Gemini AI layer

### 10.1 SDK and model
- Package: `google-genai` (`from google import genai`). **Do not** use the deprecated `google-generativeai` package.
- Model from env `GEMINI_MODEL`. Default: `gemini-3.8-flash` (the current Flash model as of Dec 2026 — confirm on https://ai.google.dev/gemini-api/docs/models at build time). **Do not use `gemini-2.5-flash`:** it is deprecated, and since Dec 1, 2026 requests to it are silently routed to `gemini-3.5-flash-lite`. Flash, not Pro, for speed under API Gateway's 30 s limit.
- **Thinking tokens count against `max_output_tokens`** on Gemini 3 models. Set thinking to the lowest level the model allows (check the current `ThinkingConfig` field name in the google-genai docs) and use `max_output_tokens=4096`, or Hindi JSON can be cut off mid-object.
- Temperature: follow Google's current guidance for Gemini 3 (it recommends leaving temperature at the default 1.0); don't force 0.4 unless testing shows it helps.
- Client: `genai.Client(api_key=settings.gemini_api_key, http_options=types.HttpOptions(timeout=20_000))` (milliseconds).

```python
from google import genai
from google.genai import types

resp = client.models.generate_content(
    model=settings.gemini_model,
    contents=user_prompt,
    config=types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=ActionPlan,     # Pydantic model
        max_output_tokens=4096,         # thinking tokens count against this
        thinking_config=types.ThinkingConfig(...),  # lowest thinking level; verify field name in current docs
    ),
)
plan = resp.parsed or ActionPlan.model_validate_json(resp.text)
```
Run the sync call in a thread (`await asyncio.to_thread(...)`) or use `client.aio.models.generate_content`.

**Schema rules for Gemini compatibility:** in the response-schema models, use only `str`, `int`, `bool`, `list[...]` and nested models. No default values, no `dict`, no `Optional`/unions, no `Literal` (validate enums after parsing instead). Every field required.

### 10.2 Response schema (`ai/schemas.py`)
```python
class ActionItem(BaseModel):
    priority: int          # 1 = do first
    when: str              # e.g. "Before 6:30 AM", "Tonight"
    action: str            # imperative, ≤ 120 chars
    why: str               # ties to a specific number from the data, ≤ 140 chars
    category: str          # travel | health | home | work | kids

class ActionPlan(BaseModel):
    headline: str          # ≤ 90 chars, the single most important message
    overall_level: str     # low | moderate | high | severe (copy from data)
    summary: str           # 2–3 sentences, plain language
    best_time: str         # best departure or outdoor window, or "Not applicable"
    actions: list[ActionItem]   # 4–7 items
    avoid: list[str]       # 2–4 things not to do
    emergency_note: str    # helplines when level is high/severe, else ""
    language: str          # "en" or "hi"
```
API response adds `source: "gemini" | "rules"`, `model`, `cached: bool`, `generated_at`.

### 10.3 System prompt (`ai/prompts.py` → `SYSTEM_PROMPT`)
```text
You are WinterShield, a winter safety advisor for people in India. You turn a verified
risk report into a short, practical action plan.

GROUNDING RULES
1. Use ONLY the numbers, times and places in the RISK REPORT. Never invent a reading,
   a forecast, a place, a road closure or a statistic.
2. Every "why" must cite at least one specific value from the report (a time, a
   visibility in metres, an AQI, a temperature, or a risk score).
3. Copy overall_level exactly from the report.
4. If the report says data is from REPLAY, do not describe it as live.
5. If risk is low, say so plainly and keep actions light. Do not create alarm.

ACTION RULES
- Write for the PERSONA given. A truck driver, a parent and a school admin need
  different actions.
- Actions are concrete, imperative and time-bound ("Leave at 10:30 AM instead of
  6:00 AM", not "Be careful").
- Order by impact: the action that removes the most risk is priority 1.
- 4 to 7 actions. 2 to 4 "avoid" items.
- For a route report, best_time must be the recommended departure time from the report,
  with the risk reduction percentage if one is given.
- For a place report, best_time is the clear-air window if one exists, else
  "No safe outdoor window in the next 24 hours".

SAFETY FACTS YOU MAY USE (only when relevant to the report)
- Fog driving: use low beam and fog lamps, never high beam; slow down and keep a long
  following distance; follow the left edge line; use hazard lights only when stopped,
  and never stop on the carriageway; keep windscreen demisted; avoid overtaking.
- Two-wheelers: wear reflective gear; avoid highways in dense fog.
- Highway help: NHAI helpline 1033. Any emergency: 112.
- Air quality (AQI above 200): wear a well-fitted N95 outdoors; avoid outdoor exercise;
  keep children, elderly and people with asthma or heart disease indoors; keep
  inhalers handy.
- Cold: dress in layers, cover head, hands and feet; check on elderly neighbours;
  warm drinks; watch for shivering, confusion or slurred speech (hypothermia) and call 112.
- Heating: never use a coal angithi, charcoal or a gas heater in a closed room — carbon
  monoxide kills silently. Keep a window slightly open and switch off before sleeping.
- Do not give medical diagnoses or dosages.

LANGUAGE
- If language is "hi", write every text field in simple, natural Hindi (Devanagari).
  Keep numbers, times and units as digits. Keep "AQI", "N95" and "NHAI" in Latin script.
- If language is "en", use simple Indian English.

OUTPUT
Return only JSON that matches the provided schema. No markdown.
```

### 10.4 User prompt templates
Build a **compact** report (keep tokens low; don't send 48 raw rows).

Point:
```text
REPORT TYPE: place
DATA SOURCE: {LIVE forecast | REPLAY captured on <date>}
PERSONA: {persona label} — {persona description}
LANGUAGE: {en|hi}
LOCATION: {name} ({lat}, {lon}); local time now {HH:MM}, {weekday}
NOW: overall {overall} ({level}); fog {fog}, road {road}, air {air} (AQI {naqi} {category}),
     cold {cold} (feels like {apparent_c} °C); visibility {visibility_m} m
NEXT 24H PEAK: overall {peak} ({peak_level}) at {HH:MM}, driven by {dominant}
WORST 3-HOUR WINDOW: {HH:MM}–{HH:MM}, average risk {avg}
CLEAR-AIR WINDOW: {HH:MM}–{HH:MM}, AQI {avg_naqi}, feels like {avg_apparent_c} °C  | none
HOURLY SNAPSHOT (every 3 h, next 24 h): time | overall | fog | AQI | feels-like | visibility
{rows}
DRIVERS:
- {driver 1}
- {driver 2}
Write the action plan.
```

Route:
```text
REPORT TYPE: route
DATA SOURCE: {LIVE | REPLAY ...}
PERSONA: ... LANGUAGE: ...
ROUTE: {origin} → {destination}, {distance_km} km, about {duration_min} min by {mode}
REQUESTED DEPARTURE: {HH:MM} → route risk {req_risk} ({req_level}); worst at km {km} ({cause})
RECOMMENDED DEPARTURE: {HH:MM} → route risk {rec_risk} ({rec_level}); arrive {HH:MM}
RISK REDUCTION: {pct}%
DEPARTURE CURVE (time → risk): {06:00→71, 06:30→69, ...}
DRIVERS:
- ...
Write the action plan.
```

Persona descriptions (`PERSONAS` dict, shared with the frontend): commuter, two_wheeler_rider, truck_driver, school_admin, parent, elderly_sensitive, outdoor_worker — one sentence each describing their concerns.

### 10.5 Fallback (`ai/fallback.py`)
`rule_based_plan(report, persona, language) -> ActionPlan` builds a valid plan from thresholds:
- road/fog ≥ 50 → departure-time action (route: recommended time; place: after the worst window) + fog driving tips.
- air ≥ 50 (AQI ≥ 200) → N95, no outdoor exercise, keep vulnerable indoors.
- cold ≥ 50 → layers, check on elderly, angithi/CO warning.
- level low → "Conditions look manageable" + 2 light tips.
Keep an English and a Hindi string table for these (write the Hindi strings carefully).
Use the fallback when: no API key, timeout, quota error (429), invalid JSON after one retry. Return `source: "rules"`; the UI shows "Generated by rules (AI unavailable)".

### 10.6 Validation after Gemini
- Force `overall_level` to the report's level if Gemini differs.
- Sort actions by priority, keep 4–7, trim long strings.
- Cache the validated plan (§6.5) so repeat clicks don't spend quota.

---

## 11. Frontend

### 11.1 Design system
- **Look:** "Winter night" dark theme. Background `#0b1220` with a subtle radial gradient to `#111a2e`; cards `bg-white/5` with `border-white/10` and `backdrop-blur`; text `#e6edf7`; muted `#94a3b8`; accent ice-blue `#7dd3fc`. Risk colors from §7.
- **Fonts:** "Inter" for UI, "Space Grotesk" for numbers and headings (Google Fonts).
- **Accessibility:** WCAG AA contrast; level is shown with text and icon, not color alone; all inputs labelled; keyboard-navigable; `prefers-reduced-motion` respected.
- **Responsive:** must look good at 375 px wide (judges may open it on a phone).
- **Tone:** every number has a plain-language label ("Visibility 140 m — you can see about 3 car lengths").

### 11.2 Global UI
- Top nav: logo (snowflake shield SVG) "WinterShield", links: Brief · Route Guard · Risk Map · Alerts · How it works.
- Global preferences (persisted in `localStorage` via `usePrefs`): persona, language (EN/हिं), vehicle mode.
- Replay banner when the API reports `replay`.
- Footer: data attributions (Open-Meteo CC BY 4.0, OSRM/OpenStreetMap contributors, CARTO), "Built on AWS" badge.

### 11.3 Pages

**BriefPage (`/`)**
1. Hero: location search box + "Use my location" button + preset chips (New Delhi, Lucknow, Amritsar, Patna, Kanpur, Shimla).
2. Big headline card: overall level badge, "Peak risk 96 (Severe) at 6 AM — dense fog".
3. Four `RiskGauge`s (semicircle SVG): Fog, Road, Air (AQI value + category), Cold (feels-like).
4. `TimelineChart` (Recharts): 48 h, lines for fog/air/cold/overall, colored level bands in the background, "now" marker, tooltip with raw values.
5. Side by side: `DriversList` and `ClearAirCard`.
6. `ActionPlanCard`: persona picker + language toggle + "Generate my plan" button → skeleton → plan (headline, best time, numbered actions with "why", avoid list, emergency note, source badge).
URL state: `/?lat=..&lon=..&name=..` so a link reproduces the view.

**RoutePage (`/route`)**
1. Form: From / To (geocode autocomplete, swap button), mode, "I usually leave at" (time), scan window. Preset button **"Agra → Delhi (Yamuna Expressway)"** and "Noida → Gurugram".
2. Result headline: **"Leave at 10:30 AM instead of 6:00 AM → 63% lower risk"** (big, the demo's money shot).
3. `RouteMap`: polyline split into segments colored by risk at the selected departure; toggle "Your time / Recommended"; origin/destination markers; legend.
4. `DepartureChart`: bar/area chart of route risk for each departure time; requested and recommended bars highlighted; clicking a bar recolors the map for that departure.
5. Drivers + `ActionPlanCard` (route mode).
6. CTA: "Alert me every night for this commute" → prefilled Alerts page.

**MapPage (`/map`)**
- `GridMap`: Leaflet with CARTO dark tiles, grid cells drawn as semi-transparent rectangles (1° × 1°) colored by fog score or AQI; layer toggle Fog | AQI; `TimeSlider` over 24 hours with play/pause; "Updated 12 min ago by scheduled AWS Lambda" note; click a cell → mini popup + "Open brief here".

**AlertsPage (`/alerts`)**
- Form: email, origin, destination, usual departure, mode, persona, language → Subscribe.
- After subscribing: "Check your inbox and click **Confirm subscription** from AWS Notifications (SNS)". Show subscription id stored in `localStorage`, status, "Send test alert now", "Unsubscribe".
- Local mode: shows the outbox (what the email would contain).

**HowItWorksPage (`/how-it-works`)**
- Architecture diagram (SVG/PNG from §3), the formulas from §7 in readable form, data sources, "Why physics + AI", limitations (forecast uncertainty, indicative AQI), privacy (email used only for alerts, unsubscribe anytime).

### 11.4 API client
- `lib/api.ts`: `const API = import.meta.env.VITE_API_URL`. Typed functions per endpoint. Throws `ApiError` with message from the error body.
- TanStack Query: `staleTime` 5 min for risk/grid; mutations for route analyze, action plan, subscribe.
- Every query has loading skeletons, an error state with retry, and an empty state.

### 11.5 Time display
Backend returns unix seconds + `utc_offset_seconds`. Format times in the **location's** local time (not the browser's) with a helper `formatLocal(t, offset)` → "6:30 AM".

---

## 12. AWS infrastructure

### 12.1 `backend/template.yaml` (SAM)
```yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: WinterShield - winter risk intelligence backend

Parameters:
  GeminiApiKey:
    Type: String
    NoEcho: true
  GeminiModel:
    Type: String
    Default: gemini-3.8-flash   # confirm current Flash model at build time
  AllowedOrigin:
    Type: String
    Default: "*"

Globals:
  Function:
    Runtime: python3.12
    Architectures: [x86_64]
    MemorySize: 1024
    Timeout: 29
    CodeUri: src/
    Environment:
      Variables:
        APP_ENV: aws
        TABLE_NAME: !Ref AppTable
        ALERTS_TOPIC_ARN: !Ref AlertsTopic
        GEMINI_API_KEY: !Ref GeminiApiKey
        GEMINI_MODEL: !Ref GeminiModel
        ALLOWED_ORIGIN: !Ref AllowedOrigin

Resources:
  AppTable:
    Type: AWS::DynamoDB::Table
    Properties:
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - { AttributeName: pk, AttributeType: S }
        - { AttributeName: sk, AttributeType: S }
      KeySchema:
        - { AttributeName: pk, KeyType: HASH }
        - { AttributeName: sk, KeyType: RANGE }
      TimeToLiveSpecification:
        AttributeName: ttl
        Enabled: true

  AlertsTopic:
    Type: AWS::SNS::Topic
    Properties:
      DisplayName: WinterShield

  HttpApi:
    Type: AWS::Serverless::HttpApi
    Properties:
      CorsConfiguration:
        AllowOrigins: [!Ref AllowedOrigin]
        AllowMethods: [GET, POST, DELETE, OPTIONS]
        AllowHeaders: [content-type, x-replay]
        MaxAge: 600
      DefaultRouteSettings:          # abuse protection (public demo, SNS confirmation emails)
        ThrottlingRateLimit: 5
        ThrottlingBurstLimit: 10

  ApiFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.lambda_handlers.api_handler
      Policies:
        - DynamoDBCrudPolicy: { TableName: !Ref AppTable }
        - Statement:
            - Effect: Allow
              Action: [sns:Publish, sns:Subscribe]
              Resource: !Ref AlertsTopic
            - Effect: Allow            # these act on subscription ARNs (topic ARN + ":<id>")
              Action: [sns:Unsubscribe, sns:GetSubscriptionAttributes, sns:SetSubscriptionAttributes]
              Resource: !Sub "${AlertsTopic}:*"
      Events:
        Proxy:
          Type: HttpApi
          Properties:
            ApiId: !Ref HttpApi
            Path: /{proxy+}
            Method: ANY

  GridScanFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.lambda_handlers.grid_scan_handler
      Timeout: 300
      Policies:
        - DynamoDBCrudPolicy: { TableName: !Ref AppTable }
      Events:
        Every3Hours:
          Type: ScheduleV2
          Properties:
            ScheduleExpression: rate(3 hours)

  AlertFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.lambda_handlers.alert_handler
      Timeout: 600
      Policies:
        - DynamoDBCrudPolicy: { TableName: !Ref AppTable }
        - Statement:
            - Effect: Allow
              Action: [sns:Publish]
              Resource: !Ref AlertsTopic
      Events:
        Nightly:
          Type: ScheduleV2
          Properties:
            ScheduleExpression: cron(0 21 * * ? *)
            ScheduleExpressionTimezone: Asia/Kolkata

Outputs:
  ApiUrl:
    Value: !Sub "https://${HttpApi}.execute-api.${AWS::Region}.amazonaws.com"
  TableName:
    Value: !Ref AppTable
  TopicArn:
    Value: !Ref AlertsTopic
```
Region: `ap-south-1` (Mumbai) — close to users.

### 12.2 `lambda_handlers.py`
```python
from mangum import Mangum
from app.main import app

api_handler = Mangum(app, lifespan="off")

def grid_scan_handler(event, context):
    # asyncio.run(run_grid_scan(get_store())); log points and duration; return {"ok": True, ...}

def alert_handler(event, context):
    # for each SUB item: analyze tomorrow's commute window (earliest = tomorrow usual_departure − 3 h,
    # window 6 h), build plan (Gemini with fallback), publish to SNS with
    # MessageAttributes={"subscription_id": {"DataType": "String", "StringValue": sub_id}},
    # update last_sent_at. Catch errors per subscriber so one failure doesn't stop the rest.
```

### 12.3 SNS email per subscriber
- Subscribe: `sns.subscribe(TopicArn=..., Protocol="email", Endpoint=email, Attributes={"FilterPolicy": json.dumps({"subscription_id": [sub_id]})}, ReturnSubscriptionArn=True)`.
- **Same email subscribing again:** SNS keys subscriptions by (topic, protocol, email). Calling `subscribe` again with a *different* FilterPolicy fails with `InvalidParameter: Subscription already exists with different attributes`. So keep an index item `pk=EMAILIDX`, `sk=<lowercased email>` → `{sns_subscription_arn, sub_ids:[...]}`. If it exists, call `sns.set_subscription_attributes(AttributeName="FilterPolicy", ...)` with the new `sub_id` appended to the list instead of subscribing again. On unsubscribe, remove the id; only call `sns.unsubscribe` when the list becomes empty (and the ARN is not `"pending confirmation"`).
- **Cooldown:** at most one subscribe per email per 10 minutes (`pk=COOLDOWN`, `sk=<email>`, TTL 600 s) → return 429 otherwise. Together with API Gateway throttling, this stops the endpoint being used to spam confirmation emails.
- The user must click the confirmation link AWS emails them. Show this clearly in the UI.
- Publish: `Subject` ≤ 100 chars, e.g. `"WinterShield: leave at 10:30 tomorrow (fog on your route)"`; plain-text body with route risk, best time, the top 4 actions, and the unsubscribe note.
- `notifier.py`: `SnsNotifier` when `ALERTS_TOPIC_ARN` is set, otherwise `OutboxNotifier` that writes to the store's `OUTBOX`.

### 12.4 Frontend hosting — Amplify
`amplify.yml` at repo root:
```yaml
version: 1
applications:
  - appRoot: frontend
    frontend:
      phases:
        preBuild:
          commands:
            - npm ci
        build:
          commands:
            - npm run build
      artifacts:
        baseDirectory: dist
        files:
          - '**/*'
      cache:
        paths:
          - node_modules/**/*
```
In the Amplify console (human step): connect the GitHub repo, branch `main`, monorepo root `frontend`, environment variables `VITE_API_URL=<ApiUrl output>` and `AMPLIFY_MONOREPO_APP_ROOT=frontend` (required by the `applications:`/`appRoot` format), and add a rewrite rule for the SPA:
source `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json|webp)$)([^.]+$)/>` → target `/index.html` → type `200 (Rewrite)`.
After the Amplify URL exists, optionally redeploy SAM with `AllowedOrigin=https://main.<id>.amplifyapp.com`.

---

## 13. Configuration, local dev, and human steps

### 13.1 `backend/.env.example`
```
APP_ENV=local
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.8-flash
TABLE_NAME=
ALERTS_TOPIC_ARN=
ALLOWED_ORIGIN=http://localhost:5173
```
`config.py` loads `.env` with `python-dotenv` only when `APP_ENV != aws`.

### 13.2 Run locally (dev machine is **Windows**, PowerShell)
```powershell
cd backend; py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements-dev.txt
cd backend; uvicorn app.main:app --reload --app-dir src --port 8000
cd backend; pytest -q; ruff check src tests
cd frontend; npm install; npm run dev
```
(On macOS/Linux: `python3.12 -m venv .venv && source .venv/bin/activate`.)
Keep the repo in a folder without spaces in its path (e.g. `WinterShield\`) so SAM and npm commands need no quoting; run `git init` there.

### 13.3 Things only the human can do (Claude Code: ask for these, then continue)
1. Create a Gemini API key at Google AI Studio and put it in `backend/.env` (never in chat logs or commits).
2. Install and configure AWS CLI + SAM CLI with their own AWS account (`aws configure`, region `ap-south-1`).
3. Run `sam build && sam deploy --guided` from `backend/` (enter the Gemini key at the NoEcho prompt).
4. Push the repo to a **public** GitHub repo and connect it in Amplify Hosting.
5. Confirm the SNS subscription email for their test address.
6. **Verify student enrollment on AWS Builder Center** (mandatory under the rules: university student in India, 18+; can be done before or after submitting).
7. Record the demo video (YouTube, public/unlisted, < 3 min, must show AWS) and submit **once per team** on the Winter Hacks form. Confirm the exact form close time on the event page.

### 13.4 Deploy commands
```bash
cd backend && sam build
cd backend && sam deploy --guided
```
Then smoke test: `curl $API_URL/api/health`, a point brief, a route analysis, and invoke the grid job once:
```bash
aws lambda invoke --function-name <GridScanFunction name> out.json; type out.json   # /dev/stdout doesn't exist on Windows
```

---

## 14. Quality bar

- **Backend tests** (§7.10) + API tests with `respx` mocking Open-Meteo/OSRM and a fake Gemini client. `pytest -q` must be green.
- **Lint:** `ruff check` clean; frontend `npm run build` (includes `tsc`) with zero errors; ESLint clean.
- **Resilience:** kill the network to OSRM → route still works (fallback notice). Remove the Gemini key → plans still appear (rules badge).
- **Performance:** point brief < 2 s warm; route scan < 5 s; Gemini plan < 10 s. Lambda memory 1024 MB.
- **Security:** CORS restricted in production; input validation on every field; email validated with Pydantic `EmailStr` (`email-validator` dependency); no secrets in the frontend; rate-limit Gemini via the cache; API Gateway throttling (5 rps, burst 10) plus a per-email subscribe cooldown (§12.3). The Gemini key sits in Lambda env vars (NoEcho parameter) — acceptable for the hackathon; list "move to SSM SecureString / Secrets Manager" under what's next in the writeup.
- **Privacy:** only the email is stored, only for alerts; unsubscribe deletes the item and the SNS subscription.

---

## 15. Build phases (follow in order; commit after each)

**Phase 1 — Skeleton (≈1 h).** git init, `.gitignore` (node_modules, .venv, .env, .aws-sam, dist), backend package + FastAPI `/api/health`, config, store (memory + dynamo), Vite React TS app with Tailwind, router, AppShell and placeholder pages, `VITE_API_URL` wiring. ✅ `curl localhost:8000/api/health` ok; frontend shows health status in footer.

**Phase 2 — Risk engine + data clients (≈3 h).** `aqi_india`, `risk`, `timeline`, `windows`, Open-Meteo client with multi-location normalization and caching, `/api/geocode`, `/api/risk/point`. Unit tests. ✅ tests green; real call for New Delhi returns 48 rows with sane values.

**Phase 3 — Route Guard backend (≈2 h).** OSRM client + fallback, resampling, departure scan, `/api/route/analyze`. Tests. ✅ Agra→Delhi returns 25 departures and a recommended time.

**Phase 4 — Gemini layer (≈2 h).** schemas, prompts, client wrapper with timeout/cache/validation, fallback in EN + HI, `/api/ai/action-plan` taking `{type: "place", lat, lon, mode}` or `{type: "route", route_request}` plus `persona`, `language` (the server recomputes the report from cache — never trust a client-sent report). ✅ plan returns with key; with key removed returns `source: "rules"`.

**Phase 5 — Frontend core (≈4 h).** Design system, BriefPage, RoutePage, ActionPlanCard, charts, RouteMap, preferences, URL state, loading/error states, mobile layout. ✅ full flow works against local API.

**Phase 6 — Map + alerts (≈3 h).** grid engine + `/api/map/grid` + `grid_scan_handler`; MapPage with slider; alerts endpoints, notifier, `alert_handler`, AlertsPage, outbox. ✅ local outbox shows a sample alert.

**Phase 7 — AWS deploy (≈2 h, with human).** `template.yaml`, `amplify.yml`, README with architecture, setup, deploy and AWS usage sections. Human runs deploy; Claude Code helps debug. ✅ live URL works; scheduled grid job populated the map; test alert email received.

**Phase 8 — Polish + P1 (remaining time).** HowItWorksPage, replay mode + capture script, share card, PWA manifest, empty states, copy edits, favicon/OG image, Lighthouse pass. Write `docs/writeup.md`.

**Timeline against the deadline (IST):** Dec 17 → Phases 1–4 · Dec 18 → Phases 5–6 · Dec 19 → Phase 7 + Phase 8 · Dec 20 morning → record video, final writeup, submit by **6 PM IST** (leave 6 hours of buffer before the midnight cutoff). Verify the YouTube link in a signed-out browser before submitting.

---

## 16. Demo video script (≤ 3:00, must show AWS)

| Time | Shot | Voice-over |
|---|---|---|
| 0:00–0:15 | News headlines of fog pile-ups / smog (own text slides, no copyrighted footage) | "Every winter, fog and smog in North India cause crashes and hospital visits. Weather apps show numbers. People need decisions." |
| 0:15–0:45 | BriefPage for New Delhi, gauges, timeline, drivers | "WinterShield scores fog, road, air and cold risk hour by hour using physics — dew point, humidity, wind, visibility — and India's own AQI scale." |
| 0:45–1:25 | Route Guard Agra→Delhi, departure chart, map recolors, "Leave at 10:30 → 63% lower risk" | "Here's what nobody else does: we scan 25 departure times along the real route…" |
| 1:25–1:55 | Persona = truck driver, toggle Hindi, Gemini plan appears | "Gemini turns the verified numbers into a plan for you — in Hindi too — and never invents data." |
| 1:55–2:15 | Risk Map with slider | "A Lambda on an EventBridge schedule keeps this North India fog and smog map fresh." |
| 2:15–2:40 | AWS console: Lambda functions, EventBridge schedules (Asia/Kolkata 21:00), DynamoDB items, SNS topic; then the alert email on a phone | "Every night at 9 PM, WinterShield checks your commute and emails you the safest time to leave." |
| 2:40–3:00 | Architecture slide | "React on Amplify, FastAPI on Lambda, DynamoDB, EventBridge, SNS, Gemini. WinterShield: know before you go." |

Record at 1080p, zoom the browser to 110–125 %, use a clean browser profile, rehearse twice.

---

## 17. Writeup template (`docs/writeup.md`)

1. **Problem** — fog, smog and cold in Indian winters; who gets hurt; why raw numbers fail.
2. **What we built** — features with one screenshot each.
3. **How it works** — risk engine formulas (short), departure scan, Gemini grounding + fallback.
4. **Where AWS fits** — the service table from §3 and the architecture diagram.
5. **Impact** — who uses it this season and how (commuters, schools, parents, drivers).
6. **Challenges & what's next** — IMD/CPCB station data integration, train/flight delay predictions, WhatsApp alerts via Amazon End User Messaging.
7. **AI tools used** — Claude Code (coding assistant), Google Gemini API (in-product AI). *(Required by the rules.)*
8. **Credits & licences** — Open-Meteo (CC BY 4.0), OpenStreetMap/OSRM, CARTO basemap, libraries (MIT/Apache).

---

## 18. Known pitfalls (read before debugging)

- Open-Meteo returns an **object** for one location and an **array** for many. Normalize.
- `visibility` can be `null` for some hours/models → treat as unknown, not zero.
- OSRM wants **lon,lat**; Leaflet wants **lat,lng**. Convert exactly once, in the client module.
- DynamoDB rejects Python floats → store JSON strings (§8).
- API Gateway HTTP API has a hard ~30 s integration timeout → keep Gemini timeout 20 s and the route scan to one multi-location call per API.
- Lambda `/tmp` and memory don't persist → all caches go to DynamoDB in AWS.
- Mangum with HTTP API payload v2 works with `lifespan="off"`; route paths must include `/api` because the proxy forwards the full path.
- `sam build` packages only `src/` (CodeUri) — keep `requirements.txt` there; dev deps stay out of Lambda.
- If `pydantic_core` import fails on Lambda, run `sam build --use-container`.
- Gemini response schema: no defaults/unions/dicts (§10.1). If `resp.parsed` is None, parse `resp.text`; if that fails, retry once, then fall back.
- Gemini free tier has low requests-per-minute: the AI cache matters; don't auto-generate plans on page load — use a button.
- SNS email subscriptions stay "PendingConfirmation" until the link is clicked; publishing before that does nothing.
- Vite env vars must start with `VITE_` and are baked in at build time → set them in Amplify before building.
- Leaflet CSS must be imported (`import "leaflet/dist/leaflet.css"`), and default marker icons need explicit image imports in Vite.
- Show times in the location's timezone, not the browser's.
- Open-Meteo free tier: 10,000 calls/day, **one call per location** in a multi-location request, limited per IP (Lambda shares egress IPs). On 429, serve the last cached value (even if past TTL) and log it; never fail the request.
- `gemini-2.5-flash` is deprecated (silently routed to `gemini-3.5-flash-lite` since Dec 1, 2026). Use the current Flash model and remember thinking tokens eat into `max_output_tokens`.
- SNS `subscribe` for an email already subscribed with a different FilterPolicy raises `InvalidParameter` → use the `EMAILIDX` item and `set_subscription_attributes` (§12.3).
