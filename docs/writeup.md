# WinterShield — know before you go

*Winter risk intelligence for North India, built on AWS.*

## 1. The problem

Every December and January, dense radiation fog settles over the Indo-Gangetic plain. Visibility on expressways can drop below 50 m within an hour, and multi-vehicle pile-ups follow. The same cold, still air traps smoke and dust, so Delhi, Lucknow, Kanpur and Patna sit in "Poor" to "Severe" air quality for weeks. Cold waves hurt the elderly, outdoor workers and people without heating.

The data to see this coming already exists: hourly forecasts of temperature, dew point, humidity, wind, visibility and particulate matter. But weather apps show raw numbers, such as "visibility 180 m" or "PM2.5 210". A commuter at 9 PM doesn't need numbers. They need a decision: *leave at 9:00 instead of 6:00*, *wear an N95 for the school run*, *don't run the angithi with the windows shut*.

WinterShield turns the forecast into that decision, for a specific place, route and hour.

## 2. What we built

**Brief.** For any place, four risk scores from 0 to 100 (Fog, Road, Air, Cold) for every hour of the next 48. Each comes with the reasons in plain language, the cleanest two-hour window to be outside, and the worst stretch to avoid.

![Brief page](screenshots/brief.png)

**Route Guard.** Pick a route and your usual departure time. WinterShield follows the real road route and checks the fog and frost risk *where you will be, when you will be there*, for 25 departure times over 12 hours. For Agra → New Delhi on 19 December, leaving at the usual 06:00 scored 72 (High); leaving at 09:00 scored 25: **65% lower risk**. The map colours each stretch of road by risk, and a chart shows risk for every departure time.

**Action plans in English and Hindi.** For the place or the trip, Google Gemini writes a plan for your situation (commuter, two-wheeler rider, truck driver, parent, school admin, elderly or health-sensitive, outdoor worker): what to do, when, and why, with every reason citing a number from the report.

**Risk Map.** Fog risk and India's National AQI on a 144-cell grid over North India for the next 24 hours, with a time slider. A scheduled AWS Lambda refreshes it every 3 hours.

![Risk Map](screenshots/risk-map.png)

**Nightly alerts.** Subscribe a commute with your email. Every night at 9 PM IST, a scheduled Lambda scans tomorrow morning's trip and emails you the safest time to leave and the top actions, through Amazon SNS.

![Alerts](screenshots/alerts.png)

**How it works.** A page that shows the formulas, the data sources and the AWS architecture, so anyone can check the reasoning.

![How it works](screenshots/how-it-works.png)

## 3. How it works

**A physics-based risk engine.** Scores are computed, not guessed by a language model:

- **Fog** combines the model's visibility forecast with the physical signals of radiation fog: how close the air is to its dew point, humidity above 85%, calm wind, night hours and clear skies. Forecast visibility alone often misses fog in the plains, so the score takes the higher of the two signals.
- **Road** is the worse of fog and frost (frost begins at +2 °C air temperature, because road surfaces run colder than the air), scaled for the vehicle. A two-wheeler counts 15% more than a car. Driving in fog after dark adds 10 points.
- **Air** uses India's own CPCB National AQI, computed from forecast PM2.5 and PM10, not the US AQI. We label it *indicative*, because the official index uses 24-hour station averages.
- **Cold** maps the feels-like temperature: 10 °C → 0, −4 °C → 100.
- **Overall** is the worst of the four, so a dangerous hour is never averaged away.

**The departure scan.** The road route (from OSRM) is resampled into up to 20 points, and each point's forecast is fetched in one multi-location call. For each candidate departure we estimate when the vehicle passes each point and look up the road risk at that hour. The route's risk blends the worst stretches with the average (0.6 × 90th percentile + 0.4 × mean), so one foggy patch counts without dominating.

**Grounded AI with a fallback.** Gemini receives only the computed report and must answer in a fixed JSON schema. The server recomputes the report itself, so a client can never feed the model invented numbers, and the server checks the model's answer before use. If the main model is slow, a lighter Gemini model is tried. If both fail, a deterministic rule-based plan in English or Hindi takes over. Every request gets a useful answer within API Gateway's 30-second limit.

**Replay mode.** A captured foggy-morning forecast can be served with `?replay=fog-morning`, under a visible "Replay: captured on …" banner, so the demo works on a clear day without ever passing old data off as live.

## 4. Where AWS fits

```
Browser ──► AWS Amplify Hosting (React app)
   │
   └─► Amazon API Gateway (HTTP API) ──► AWS Lambda: ApiFunction (FastAPI)
                                              │        │         │
                                       DynamoDB   Amazon SNS   Open-Meteo · OSRM · Gemini
                                              ▲        ▲
                     Amazon EventBridge Scheduler
                       • every 3 h  → GridScanFunction (map grid)
                       • 21:00 IST  → AlertFunction (commute emails)
```

| Service | Role |
|---|---|
| AWS Lambda | The FastAPI API and two scheduled jobs |
| Amazon API Gateway (HTTP API) | Public HTTPS endpoint with CORS and throttling |
| Amazon DynamoDB | One table: forecast and route cache, map grid, subscriptions, AI response cache, with TTL expiry |
| Amazon EventBridge Scheduler | Map refresh every 3 hours; commute alerts at 21:00 in the `Asia/Kolkata` timezone |
| Amazon SNS | Email alerts; one subscription per address, with a filter policy listing that person's commutes |
| AWS Amplify Hosting | Builds and hosts the React app from GitHub |
| AWS SAM | The whole backend as one template |
| Amazon CloudWatch | Logs for every function |

The serverless design matters for this problem. Demand is seasonal and spiky: quiet most of the year, busy on foggy winter mornings. Lambda and on-demand DynamoDB scale with that and cost almost nothing when idle. The two scheduled jobs mean the map and the alerts are ready *before* anyone opens the app.

## 5. Impact

- **Daily commuters and two-wheeler riders** get a specific time to leave instead of a city-wide fog warning.
- **Truck and bus drivers** see which stretch of the highway will be foggy, and when.
- **Schools and offices** can decide the night before whether to delay the morning start.
- **Parents** get the cleanest window for children to be outdoors on smoggy days.
- **Elderly and health-sensitive people, and outdoor workers** get cold and air warnings with concrete precautions.

Everything is free to use, needs no account, works on a phone, and can be read in Hindi.

## 6. Challenges and what's next

**Challenges we solved:**
- **Forecast visibility misses fog.** We combined it with dew-point physics instead of trusting one number.
- **Timezones.** Open-Meteo puts India's hourly data on :30 UTC boundaries and Nepal's on :15, so the map grid is fetched in UTC and shown in IST.
- **One email, several commutes.** SNS allows one subscription per address, so each commute is a filter-policy entry on that subscription.
- **Model latency.** The main Gemini model sometimes took 40–60 seconds, so we added a time-boxed fallback chain that ends in the deterministic plan.
- **Basemap key.** The free CARTO basemap started requiring an API key during the build, so we switched to OpenStreetMap tiles darkened with CSS.

**What's next:**
- Blend in IMD visibility and CPCB station readings to correct the forecast.
- Train and flight delay risk for fog days.
- WhatsApp and SMS alerts through Amazon End User Messaging.
- Fleet mode for school-bus and logistics operators with many routes.

## 7. AI tools used

- **Claude Code** was the coding assistant used to build this project.
- **Google Gemini API** is the in-product AI that writes action plans from the computed risk report.

## 8. Credits and licences

- Weather and air-quality forecasts: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0)
- Routing: [OSRM](https://project-osrm.org/) on [OpenStreetMap](https://www.openstreetmap.org/copyright) data
- Map tiles: © OpenStreetMap contributors
- Libraries: React, Vite, Tailwind CSS, TanStack Query, Leaflet and react-leaflet, Recharts, lucide-react, html-to-image, FastAPI, Pydantic, httpx, Mangum, boto3, google-genai — each under its own licence (MIT, Apache-2.0 or BSD)
