import {
  ArrowDown,
  BellRing,
  Bot,
  Clock,
  CloudFog,
  Database,
  Globe,
  Lock,
  Map as MapIcon,
  Server,
  ShieldAlert,
  Snowflake,
  Thermometer,
  Wind,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { LevelLegend } from '../components/LevelLegend'
import { Card, CardTitle } from '../components/ui/Card'
import { AQI_BANDS } from '../lib/risk'

// ---------------------------------------------------------------- architecture diagram

function Box({ icon, title, sub, accent = false }: { icon: ReactNode; title: string; sub: string; accent?: boolean }) {
  return (
    <div
      className={`flex items-start gap-3 rounded-xl border p-3 ${
        accent ? 'border-ice/40 bg-ice/10' : 'border-white/10 bg-night-2/70'
      }`}
    >
      <span className="mt-0.5 text-ice" aria-hidden="true">
        {icon}
      </span>
      <div>
        <p className="text-sm font-semibold text-ink">{title}</p>
        <p className="text-xs text-muted">{sub}</p>
      </div>
    </div>
  )
}

function Down() {
  return <ArrowDown className="mx-auto h-4 w-4 text-muted" aria-hidden="true" />
}

function Architecture() {
  return (
    <figure aria-label="WinterShield architecture on AWS">
      <div className="grid gap-2">
        <Box icon={<Globe className="h-5 w-5" />} title="React app on AWS Amplify Hosting" sub="Built from GitHub on every push" />
        <Down />
        <Box icon={<Server className="h-5 w-5" />} title="Amazon API Gateway (HTTP API)" sub="HTTPS /api/*, CORS, throttling" />
        <Down />
        <Box
          accent
          icon={<Server className="h-5 w-5" />}
          title="AWS Lambda · ApiFunction (FastAPI + Mangum)"
          sub="Risk engine · departure scan · Gemini action plans"
        />
        <Down />
        <div className="grid gap-2 sm:grid-cols-3">
          <Box icon={<Database className="h-5 w-5" />} title="Amazon DynamoDB" sub="Forecast + route cache, map grid, subscriptions, AI cache (TTL)" />
          <Box icon={<BellRing className="h-5 w-5" />} title="Amazon SNS" sub="Email alerts, one filter policy per address" />
          <Box icon={<Globe className="h-5 w-5" />} title="External APIs" sub="Open-Meteo · OSRM routing · Gemini" />
        </div>
        <div className="mt-2 rounded-xl border border-dashed border-ice/40 p-3">
          <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-ink">
            <Clock className="h-4 w-4 text-ice" aria-hidden="true" /> Amazon EventBridge Scheduler
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            <Box icon={<MapIcon className="h-5 w-5" />} title="Every 3 h → GridScanFunction" sub="144-cell North India fog + AQI grid → DynamoDB" />
            <Box icon={<BellRing className="h-5 w-5" />} title="21:00 Asia/Kolkata → AlertFunction" sub="Scans each commute for tomorrow → SNS email" />
          </div>
        </div>
      </div>
      <figcaption className="mt-3 text-xs text-muted">
        The whole backend is one AWS SAM template. Every Lambda logs to Amazon CloudWatch. Without AWS, the same code runs
        locally with an in-memory store and an outbox instead of email.
      </figcaption>
    </figure>
  )
}

// ---------------------------------------------------------------- formulas

function Formula({ children }: { children: ReactNode }) {
  return (
    <pre className="mt-2 overflow-x-auto rounded-lg border border-white/10 bg-night-2/80 p-3 font-mono text-xs leading-relaxed text-ink">
      {children}
    </pre>
  )
}

function ScoreCard({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <Card>
      <CardTitle>
        <span className="flex items-center gap-2">
          <span className="text-ice" aria-hidden="true">
            {icon}
          </span>
          {title}
        </span>
      </CardTitle>
      <div className="space-y-2 text-sm text-muted">{children}</div>
    </Card>
  )
}

export default function HowItWorksPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="font-display text-2xl font-semibold sm:text-3xl">How WinterShield works</h1>
        <p className="mt-2 max-w-3xl text-sm text-muted">
          Physics and public data decide the risk. AI only explains it. Every score below is deterministic and
          reproducible, and every score comes with the reasons behind it. The language model never computes a number:
          it turns the computed numbers into a plan for you.
        </p>
      </header>

      <Card>
        <CardTitle>Architecture on AWS</CardTitle>
        <Architecture />
      </Card>

      <section className="space-y-3">
        <h2 className="font-display text-xl font-semibold">The risk engine</h2>
        <p className="text-sm text-muted">All scores run from 0 to 100, for every hour of the next 48.</p>
        <LevelLegend />
        <div className="grid gap-4 lg:grid-cols-2">
          <ScoreCard icon={<CloudFog className="h-5 w-5" />} title="Fog / visibility">
            <p>
              Radiation fog forms on calm, humid, clear winter nights when air cools to its dew point. Forecast models
              often miss it in the Indo-Gangetic plain, so we combine their visibility with the physical signals:
            </p>
            <Formula>
              {`physics = 0.40·saturation   (temp − dew point: 3 °C → 0, 0 °C → 1)
        + 0.25·humidity     (85 % → 0, 100 % → 1)
        + 0.15·calm         (wind ≤ 10 km/h → 1, 25 km/h → 0)
        + 0.12·night        (22:00–09:00 → 1, else 0.4)
        + 0.08·clear sky    (cloud 0 % → 1, 80 % → 0)
physics × 0.3 if the air is dry (spread > 5 °C or RH < 75 %)

fog = 100 × max(visibility factor, 0.9 × physics)`}
            </Formula>
            <p>Visibility factor: under 50 m → 1.0, under 200 m → 0.85, under 500 m → 0.6, under 1 km → 0.35, under 2 km → 0.15.</p>
          </ScoreCard>

          <ScoreCard icon={<ShieldAlert className="h-5 w-5" />} title="Road">
            <Formula>
              {`ice  = 100 × clamp((2 °C − temp) / 4)  × (wet ? 1 : 0.5)
road = max(fog, ice) × vehicle factor
       + 10 at night (20:00–06:00) when fog ≥ 40
vehicle factor: car 1.0 · truck/bus 1.10 · two-wheeler 1.15`}
            </Formula>
            <p>Frost starts at +2 °C air temperature, because road surfaces run colder than the air on clear nights.</p>
          </ScoreCard>

          <ScoreCard icon={<Wind className="h-5 w-5" />} title="Air (Indian National AQI)">
            <p>
              We compute India's CPCB National AQI from forecast PM2.5 and PM10 (not the US AQI). The index is the
              larger of the two sub-indices.
            </p>
            <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
              {AQI_BANDS.map((b, i) => (
                <li key={b.label} className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: b.color }} aria-hidden="true" />
                  {b.label} {i === 0 ? 0 : AQI_BANDS[i - 1].max + 1}–{b.max}
                </li>
              ))}
            </ul>
            <Formula>{`air = min(100, AQI / 4)`}</Formula>
            <p>
              The official index uses 24-hour station averages. Ours is applied to hourly forecasts, so we label it{' '}
              <i>indicative</i>.
            </p>
          </ScoreCard>

          <ScoreCard icon={<Thermometer className="h-5 w-5" />} title="Cold and overall">
            <Formula>
              {`cold    = 100 × clamp((10 °C − feels-like) / 14)
overall = max(fog, road, air, cold)`}
            </Formula>
            <p>
              The overall level is the worst component, so a dangerous hour never gets averaged away. The dominant
              component is named in the headline.
            </p>
          </ScoreCard>
        </div>
      </section>

      <Card>
        <CardTitle>
          <span className="flex items-center gap-2">
            <Snowflake className="h-5 w-5 text-ice" aria-hidden="true" /> Route Guard: when to leave
          </span>
        </CardTitle>
        <ol className="list-decimal space-y-1.5 pl-5 text-sm text-muted">
          <li>Get the real road route from OSRM (or a straight-line estimate if routing is down).</li>
          <li>Resample it into up to 20 points at equal spacing, then fetch every point's forecast in one call.</li>
          <li>
            For each of 25 departure times (every 30 minutes over 12 hours), estimate when you pass each point and take
            the road risk there at that hour.
          </li>
          <li>
            Route risk = 0.6 × the 90th percentile + 0.4 × the average of those points. One foggy stretch counts, but
            doesn't dominate.
          </li>
          <li>Recommend the lowest-risk departure; ties go to the earliest.</li>
        </ol>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>
            <span className="flex items-center gap-2">
              <Bot className="h-5 w-5 text-ice" aria-hidden="true" /> Why physics + AI
            </span>
          </CardTitle>
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted">
            <li>
              Google Gemini receives only the computed report (scores, times, drivers) and must answer in a fixed JSON
              schema: headline, best time, 4–7 actions, each with a reason that cites a number.
            </li>
            <li>The server recomputes the report itself; a client can't feed the model made-up numbers.</li>
            <li>Plans adapt to your persona (commuter, truck driver, parent, …) and can be written in Hindi.</li>
            <li>
              If the model is unavailable, slow or returns something invalid, a rule-based plan takes over, so you
              always get advice.
            </li>
          </ul>
        </Card>
        <Card>
          <CardTitle>Limitations</CardTitle>
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted">
            <li>Forecasts are uncertain, especially fog timing. Treat scores as guidance, not a guarantee.</li>
            <li>AQI is indicative: hourly model PM, not CPCB station readings.</li>
            <li>The map grid is coarse (about 100 km per cell); open the Brief for a specific place.</li>
            <li>Travel time comes from the router and does not include traffic.</li>
          </ul>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>Data sources</CardTitle>
          <ul className="space-y-1.5 text-sm text-muted">
            <li>
              <a className="text-ice hover:underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">
                Open-Meteo
              </a>{' '}
              forecast, air quality and geocoding (CC BY 4.0)
            </li>
            <li>
              <a className="text-ice hover:underline" href="https://project-osrm.org/" target="_blank" rel="noreferrer">
                OSRM
              </a>{' '}
              routing on{' '}
              <a className="text-ice hover:underline" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
                OpenStreetMap
              </a>{' '}
              data
            </li>
            <li>
              <a className="text-ice hover:underline" href="https://carto.com/attributions" target="_blank" rel="noreferrer">
                CARTO
              </a>{' '}
              dark basemap
            </li>
            <li>Google Gemini API for action plans</li>
          </ul>
        </Card>
        <Card>
          <CardTitle>
            <span className="flex items-center gap-2">
              <Lock className="h-5 w-5 text-ice" aria-hidden="true" /> Privacy
            </span>
          </CardTitle>
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted">
            <li>No accounts and no tracking. Locations you search are not stored with anything that identifies you.</li>
            <li>For alerts we store only your email and the commute, only to send those alerts.</li>
            <li>Unsubscribe any time from the Alerts page or from the link in every email.</li>
          </ul>
        </Card>
      </div>
    </div>
  )
}
