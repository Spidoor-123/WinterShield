# WinterShield — know before you go

**WinterShield tells you *when* winter will hurt you and *what to do about it*.** It turns live fog, visibility, road-frost, cold and air-quality forecasts into risk scores for your exact route and hour, finds the safest time to leave, and writes a personal action plan in English or Hindi.

Built for the WeMakeDevs × AWS Builder Center **Winter Hacks** (December 2026): *build for winter, run it on AWS.*

## The problem

Every December and January, dense fog across the Indo-Gangetic plain causes multi-vehicle pile-ups on highways and expressways, winter smog pushes North Indian cities into "Very Poor" and "Severe" AQI, and cold waves hurt the elderly and outdoor workers. Weather apps show raw numbers (visibility 180 m, PM2.5 210). People need a decision: *leave at 9:00 instead of 6:00*, *wear an N95*, *don't run the heater with the windows shut*.

## Features

| Page | What it does |
|---|---|
| **Brief** (`/`) | Four risk gauges (Fog, Road, Air, Cold), a 48-hour timeline, the reasons behind each score, the cleanest outdoor window, and an AI action plan for your persona. |
| **Route Guard** (`/route`) | Scans 25 departure times over 12 hours along the real road route and shows a risk-by-departure curve: *"Leave at 9:00 AM instead of 6:00 AM → 65% lower risk."* The route map is colored segment by segment. |
| **Risk Map** (`/map`) | North India fog and Indian AQI on a 1° grid for the next 24 hours, with a time slider. A scheduled Lambda refreshes it every 3 hours. |
| **Alerts** (`/alerts`) | Subscribe a commute. Every night at 9 PM IST a scheduled Lambda checks tomorrow morning and emails the safest time to leave through Amazon SNS. |
| **How it works** (`/how-it-works`) | The formulas, the data sources and the AWS architecture. |

What makes it different:

1. **Route × time, not just a city fog alert.** Risk is evaluated where you will be, when you will be there.
2. **An explainable, physics-based risk engine.** Scores come from dew-point spread, humidity, wind, model visibility, temperature and PM2.5/PM10, using India's own CPCB National AQI. Every score lists its drivers.
3. **Grounded AI.** Google Gemini only turns the verified numbers into actions, with JSON-schema output, persona awareness and Hindi support. A deterministic rule-based plan takes over if the model is unavailable.
4. **Proactive, serverless alerts on AWS.** EventBridge Scheduler, Lambda, DynamoDB and SNS.

## Architecture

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

### How WinterShield uses AWS

| Service | Role |
|---|---|
| AWS Lambda | Runs the FastAPI API and two scheduled jobs (map grid, nightly alerts) |
| Amazon API Gateway (HTTP API) | Public HTTPS endpoint with CORS and throttling |
| Amazon DynamoDB | Single table: forecast and route cache, map grid, subscriptions, AI response cache (TTL-expired) |
| Amazon EventBridge Scheduler | Map refresh every 3 hours; 9 PM commute alerts in the `Asia/Kolkata` timezone |
| Amazon SNS | Email alerts; one subscription per address with a filter policy listing that person's commutes |
| AWS Amplify Hosting | Builds and hosts the React app from GitHub |
| AWS SAM | Infrastructure as code for the whole backend ([backend/template.yaml](backend/template.yaml)) |
| Amazon CloudWatch | Logs for all three functions |

## Tech stack

- **Frontend** ([frontend/](frontend/)): React, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, react-leaflet, Recharts, lucide-react.
- **Backend** ([backend/](backend/)): Python 3.12, FastAPI, Pydantic v2, httpx, Mangum, boto3, google-genai, pytest + respx, ruff.
- **Data** (free, no key): Open-Meteo Forecast, Air Quality and Geocoding; the OSRM public router; OpenStreetMap tiles (darkened with CSS).

## Run it locally (Windows PowerShell)

Without AWS credentials, the backend uses an in-memory store and writes alerts to a local "outbox" that the Alerts page shows. Without a Gemini key, action plans come from the rule-based engine.

```powershell
# backend
cd backend
py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env          # optionally add GEMINI_API_KEY
uvicorn app.main:app --reload --app-dir src --port 8000

# tests and lint (from backend/)
pytest -q
ruff check src tests scripts

# run the map grid job once, as the scheduled Lambda would
python scripts\run_grid_scan.py

# frontend (second terminal)
cd frontend
copy .env.example .env          # VITE_API_URL=http://localhost:8000
npm install
npm run dev                     # http://localhost:5173
```

On macOS or Linux, use `python3.12 -m venv .venv && source .venv/bin/activate`.

## Deploy to AWS

Prerequisites: AWS CLI v2 configured for your account (`aws configure`, region `ap-south-1`), the AWS SAM CLI, and Python 3.12 (or Docker, for `--use-container`).

```bash
cd backend
sam build                 # add --use-container if pydantic_core fails to import on Lambda
sam deploy --guided       # stack name e.g. wintershield; enter the Gemini key at the hidden prompt
```

Note the `ApiUrl` output, then smoke-test it:

```bash
curl <ApiUrl>/api/health
curl "<ApiUrl>/api/risk/point?lat=28.61&lon=77.21"
aws lambda invoke --function-name <GridScanFunctionName output> out.json
type out.json             # Windows; use cat on macOS/Linux
```

**Frontend on Amplify Hosting:** connect the GitHub repository, branch `main`, and enable the monorepo option with app root `frontend` (the build spec is [amplify.yml](amplify.yml)). Set these environment variables:

- `VITE_API_URL` = the `ApiUrl` output
- `AMPLIFY_MONOREPO_APP_ROOT` = `frontend`

Add a rewrite rule so client-side routes work:

| Source | Target | Type |
|---|---|---|
| `</^[^.]+$\|\.(?!(css\|gif\|ico\|jpg\|js\|png\|txt\|svg\|woff\|woff2\|ttf\|map\|json\|webp)$)([^.]+$)/>` | `/index.html` | 200 (Rewrite) |

Optionally, redeploy the backend with `AllowedOrigin=https://main.<id>.amplifyapp.com` to restrict CORS.

**Alerts:** SNS emails a confirmation link the first time an address subscribes. Alerts are delivered only after you click **Confirm subscription**.

## API

All routes are under `/api`. Errors use the shape `{"error": {"code", "message"}}`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Status, environment, store type, whether Gemini is configured |
| GET | `/api/geocode?q=` | Place search (Indian results first) |
| GET | `/api/risk/point?lat=&lon=&mode=` | 48-hour point brief |
| POST | `/api/route/analyze` | Departure scan along a route |
| POST | `/api/ai/action-plan` | Action plan for a place or a route (Gemini, rule-based fallback) |
| GET | `/api/map/grid` | Latest North India grid |
| POST | `/api/alerts/subscribe` | Subscribe a commute (one per address per 10 minutes) |
| GET / DELETE | `/api/alerts/{id}` | Subscription status / unsubscribe |
| POST | `/api/alerts/{id}/test` | Send the alert now |
| GET | `/api/alerts/outbox` | Last 20 local messages (local mode only) |

## Privacy

Only the email address and the commute are stored, and only to send alerts. Unsubscribing deletes the subscription and, when it was that address's last commute, the SNS subscription too. The API never returns the full email address.

## AI tools used

- **Claude Code** — coding assistant used to build this project.
- **Google Gemini API** — the in-product AI that writes action plans from the computed risk numbers.

## Credits and licences

- Weather and air-quality data: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0)
- Routing: [OSRM](https://project-osrm.org/) and © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors
- Map tiles: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors ([tile usage policy](https://operations.osmfoundation.org/policies/tiles/))
- Libraries under their own licences (MIT / Apache-2.0 / BSD)
