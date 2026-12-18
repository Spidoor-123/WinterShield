import { useQuery } from '@tanstack/react-query'
import {
  BellRing,
  ChevronRight,
  Clock,
  CloudFog,
  Database,
  Globe,
  Languages,
  Mail,
  Server,
  ShieldAlert,
  Thermometer,
  Wind,
  Zap,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { ReplayBanner } from '../components/ReplayBanner'
import { Reveal } from '../components/ui/Reveal'
import { api, replayParam } from '../lib/api'
import { describeVisibility, formatDayTime, formatLocal } from '../lib/format'
import { DOMINANT_LABEL, LEVEL_COLOR, LEVEL_LABEL, levelOf, PRESET_CITIES } from '../lib/risk'
import { buildRouteRequest, ROUTE_PRESETS } from '../lib/routeRequest'
import type { GridData, PointBrief, RouteResult } from '../lib/types'

const DELHI = PRESET_CITIES[0]
const AGRA_DELHI = ROUTE_PRESETS[0]

// ---------------------------------------------------------------- shared bits

function Eyebrow({ children }: { children: ReactNode }) {
  return <p className="text-lg font-semibold text-ice sm:text-xl">{children}</p>
}

function Headline({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <h2 className={`font-display mt-3 text-[40px] font-semibold leading-[1.05] text-ink sm:text-[64px] ${className}`}>
      {children}
    </h2>
  )
}

function Lead({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <p className={`mt-5 max-w-2xl text-lg leading-relaxed text-muted sm:text-[21px] ${className}`}>{children}</p>
}

function PillLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link
      to={to}
      className="inline-flex items-center rounded-full bg-action px-6 py-3 text-[17px] font-medium text-white transition-colors duration-200 hover:bg-[#3395ff]"
    >
      {children}
    </Link>
  )
}

function TextLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link to={to} className="group inline-flex items-center gap-0.5 text-[17px] text-ice hover:underline underline-offset-4">
      {children}
      <ChevronRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
    </Link>
  )
}

function Section({ children, className = '', id }: { children: ReactNode; className?: string; id?: string }) {
  return (
    <section id={id} className={`px-5 py-24 sm:py-36 ${className}`}>
      <div className="mx-auto max-w-[1024px]">{children}</div>
    </section>
  )
}

// ---------------------------------------------------------------- hero

function LiveChip({ brief }: { brief: PointBrief | undefined }) {
  const peak = brief?.peak_next_24h
  return (
    <div className="mx-auto mt-14 inline-flex max-w-full items-center gap-3 rounded-full border border-white/10 bg-white/[0.06] px-5 py-2.5 text-sm text-ink/90 backdrop-blur-xl">
      <span className="relative flex h-2 w-2" aria-hidden="true">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-risk-low opacity-60" />
        <span className="relative inline-flex h-2 w-2 rounded-full bg-risk-low" />
      </span>
      {peak && brief ? (
        <span className="truncate">
          {brief.replay ? 'Replay' : 'Live'} · New Delhi · next 24 h peak{' '}
          <b style={{ color: LEVEL_COLOR[peak.level] }}>
            {peak.overall} {LEVEL_LABEL[peak.level]}
          </b>{' '}
          at {formatLocal(peak.t, brief.location.utc_offset_seconds)} — {DOMINANT_LABEL[peak.dominant]}
        </span>
      ) : (
        <span className="text-muted">Reading the forecast for New Delhi…</span>
      )}
    </div>
  )
}

function Hero({ brief }: { brief: PointBrief | undefined }) {
  return (
    <section className="relative overflow-hidden px-5 pb-28 pt-20 text-center sm:pb-40 sm:pt-32">
      <div className="fog-layer" aria-hidden="true" />
      <div className="fog-layer slow" aria-hidden="true" />
      <div className="relative mx-auto max-w-[1024px]">
        <Reveal>
          <Eyebrow>WinterShield</Eyebrow>
        </Reveal>
        <Reveal delay={80}>
          <h1 className="text-gradient font-display mx-auto mt-4 text-[60px] font-bold leading-[0.98] sm:text-[104px]">
            Know before
            <br />
            you go.
          </h1>
        </Reveal>
        <Reveal delay={160}>
          <p className="mx-auto mt-8 max-w-2xl text-xl leading-relaxed text-muted sm:text-2xl">
            Fog, frost, smog and cold — scored for your exact route and hour. Then turned into one clear decision.
          </p>
        </Reveal>
        <Reveal delay={240}>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-x-8 gap-y-4">
            <PillLink to="/route">Find my safest time</PillLink>
            <TextLink to="/brief">See today's brief</TextLink>
          </div>
        </Reveal>
        <Reveal delay={320}>
          <LiveChip brief={brief} />
        </Reveal>
      </div>
    </section>
  )
}

// ---------------------------------------------------------------- route moment

function DepartureBars({ r }: { r: RouteResult }) {
  const off = r.utc_offset_seconds
  return (
    <div className="mx-auto mt-16 max-w-3xl">
      <div className="flex h-40 items-end gap-[3px] sm:h-52 sm:gap-1" role="img" aria-label="Route risk for each departure time">
        {r.departures.map((d) => {
          const isRec = d.t === r.recommended.t
          const isReq = d.t === r.requested?.t
          return (
            <div
              key={d.t}
              className="flex-1 rounded-t-md transition-all duration-700"
              style={{
                height: `${Math.max(4, d.route_risk)}%`,
                backgroundColor: LEVEL_COLOR[d.level],
                opacity: isRec || isReq ? 1 : 0.35,
                boxShadow: isRec ? `0 0 24px ${LEVEL_COLOR[d.level]}` : undefined,
              }}
              title={`${formatLocal(d.t, off)} · risk ${d.route_risk}`}
            />
          )
        })}
      </div>
      <div className="mt-3 flex justify-between text-xs text-muted">
        <span>{formatLocal(r.departures[0].t, off)}</span>
        <span>Departure time</span>
        <span>{formatLocal(r.departures[r.departures.length - 1].t, off)}</span>
      </div>
    </div>
  )
}

function RouteMoment({ r, loading }: { r: RouteResult | undefined; loading: boolean }) {
  const off = r?.utc_offset_seconds ?? 19800
  const rec = r?.recommended
  const req = r?.requested
  const moved = !!(r && req && rec && req.t !== rec.t && (r.risk_reduction_pct ?? 0) > 0)
  return (
    <Section className="text-center">
      <Reveal>
        <Eyebrow>Route Guard</Eyebrow>
      </Reveal>
      <Reveal delay={80}>
        <Headline>
          {r && rec ? (
            moved && req ? (
              <>
                Leave at {formatLocal(rec.t, off)}.
                <br />
                <span className="text-muted">Not {formatLocal(req.t, off)}.</span>
              </>
            ) : (
              <>
                Your usual time
                <br />
                <span className="text-muted">is already the safest.</span>
              </>
            )
          ) : (
            <>
              The safest time to leave.
              <br />
              <span className="text-muted">Not just a fog alert.</span>
            </>
          )}
        </Headline>
      </Reveal>
      <Reveal delay={160}>
        {r && rec ? (
          <div className="mt-14">
            <p className="text-gradient-warm font-display text-[96px] font-bold leading-none sm:text-[160px]">
              {moved ? `${r.risk_reduction_pct}%` : rec.route_risk}
            </p>
            <p className="mt-4 text-lg text-muted sm:text-xl">
              {moved ? 'lower risk' : 'route risk out of 100'} · Agra → New Delhi on the Yamuna Expressway ·{' '}
              {r.replay ? 'replayed forecast' : 'live forecast'}
            </p>
          </div>
        ) : (
          <p className="mt-14 text-lg text-muted" aria-live="polite">
            {loading ? 'Scanning 25 departure times along the expressway…' : 'Pick any route to see its safest departure.'}
          </p>
        )}
      </Reveal>
      {r && (
        <Reveal delay={240}>
          <DepartureBars r={r} />
        </Reveal>
      )}
      <Reveal delay={300}>
        <Lead className="mx-auto">
          We follow the real road, estimate when you pass every stretch, and score the fog and frost there at that hour —
          for 25 departure times. Then we tell you which one to take.
        </Lead>
        <div className="mt-8">
          <TextLink to="/route">Check your route</TextLink>
        </div>
      </Reveal>
    </Section>
  )
}

// ---------------------------------------------------------------- four risks bento

function Tile({
  icon,
  title,
  value,
  unit,
  caption,
  color,
  delay,
  className = '',
}: {
  icon: ReactNode
  title: string
  value: string
  unit?: string
  caption: string
  color: string
  delay: number
  className?: string
}) {
  return (
    <Reveal delay={delay} className={className}>
      <div className="flex h-full flex-col justify-between rounded-[28px] bg-surface p-7 sm:p-9">
        <div className="flex items-center gap-2 text-[15px] font-semibold text-ink/90">
          <span style={{ color }} aria-hidden="true">
            {icon}
          </span>
          {title}
        </div>
        <div className="mt-10">
          <p className="font-display text-6xl font-semibold text-ink sm:text-7xl">
            {value}
            {unit && <span className="ml-1 text-3xl text-muted sm:text-4xl">{unit}</span>}
          </p>
          <p className="mt-3 text-[15px] leading-snug text-muted">{caption}</p>
        </div>
      </div>
    </Reveal>
  )
}

function FourRisks({ brief }: { brief: PointBrief | undefined }) {
  const now = brief?.now
  const v = (x: number | null | undefined, d = 0) => (x === null || x === undefined ? '—' : x.toFixed(d))
  return (
    <Section className="bg-[#0a0a0a]">
      <Reveal>
        <Eyebrow>The risk engine</Eyebrow>
        <Headline>
          Four winter risks.
          <br />
          <span className="text-muted">Scored by physics, hour by hour.</span>
        </Headline>
      </Reveal>
      <div className="mt-14 grid gap-4 sm:grid-cols-2 sm:gap-5">
        <Tile
          delay={0}
          icon={<CloudFog className="h-5 w-5" />}
          title="Fog"
          value={v(now?.fog)}
          unit="/100"
          color="#64d2ff"
          caption={`Dew-point spread, humidity, wind and model visibility. ${describeVisibility(now?.visibility_m ?? null)}.`}
        />
        <Tile
          delay={80}
          icon={<ShieldAlert className="h-5 w-5" />}
          title="Road"
          value={v(now?.road)}
          unit="/100"
          color="#ff9f0a"
          caption="Fog and frost, weighted for your vehicle. Two-wheelers count 15% more; night fog adds more."
        />
        <Tile
          delay={160}
          icon={<Wind className="h-5 w-5" />}
          title="Air"
          value={v(now?.naqi)}
          unit=" AQI"
          color="#bf5af2"
          caption={`India's own CPCB scale, not the US index${now?.aqi_category ? ` · ${now.aqi_category} right now` : ''}.`}
        />
        <Tile
          delay={240}
          icon={<Thermometer className="h-5 w-5" />}
          title="Cold"
          value={v(now?.apparent_c)}
          unit="°C"
          color="#30d158"
          caption="Feels-like temperature, for the elderly, outdoor workers and anyone out early."
        />
      </div>
      <Reveal delay={120}>
        <p className="mt-6 text-center text-sm text-muted">
          {brief ? `New Delhi, ${brief.replay ? 'replayed' : 'right now'}.` : 'Loading New Delhi…'}{' '}
          <Link to="/brief" className="text-ice hover:underline">
            Open the full brief ›
          </Link>
        </p>
      </Reveal>
    </Section>
  )
}

// ---------------------------------------------------------------- map

function MiniHeatmap({ grid }: { grid: GridData }) {
  // Show the hour with the most dense-fog cells.
  let best = 0
  let bestCount = -1
  grid.times.forEach((_, i) => {
    const n = grid.points.filter((p) => (p.fog[i] ?? 0) >= 75).length
    if (n > bestCount) {
      best = i
      bestCount = n
    }
  })
  const lats = [...new Set(grid.points.map((p) => p.lat))].sort((a, b) => b - a)
  const lons = [...new Set(grid.points.map((p) => p.lon))].sort((a, b) => a - b)
  const cell = 28
  return (
    <figure>
      <svg
        viewBox={`0 0 ${lons.length * cell} ${lats.length * cell}`}
        className="w-full"
        role="img"
        aria-label={`Fog risk across North India at ${formatDayTime(grid.times[best], grid.utc_offset_seconds)}`}
      >
        {grid.points.map((p) => {
          const f = p.fog[best]
          if (f === null || f === undefined) return null
          const x = lons.indexOf(p.lon) * cell
          const y = lats.indexOf(p.lat) * cell
          return (
            <rect
              key={`${p.lat},${p.lon}`}
              x={x + 2}
              y={y + 2}
              width={cell - 4}
              height={cell - 4}
              rx={7}
              fill={LEVEL_COLOR[levelOf(f)]}
              opacity={f < 25 ? 0.12 : 0.25 + 0.75 * (f / 100)}
            />
          )
        })}
      </svg>
      <figcaption className="mt-4 text-sm text-muted">
        Fog risk at {formatDayTime(grid.times[best], grid.utc_offset_seconds)} IST · {bestCount} of {grid.points.length}{' '}
        cells dense
      </figcaption>
    </figure>
  )
}

function MapSection({ grid }: { grid: GridData | undefined }) {
  return (
    <Section>
      <div className="grid items-center gap-14 md:grid-cols-2">
        <Reveal>
          <Eyebrow>Risk Map</Eyebrow>
          <Headline className="!text-[36px] sm:!text-[52px]">
            The whole plain.
            <br />
            <span className="text-muted">Twenty-four hours ahead.</span>
          </Headline>
          <Lead>
            144 cells from Punjab to Bihar, refreshed every three hours by a scheduled AWS Lambda. Scrub through the night
            and watch the fog belt form.
          </Lead>
          <div className="mt-8">
            <TextLink to="/map">Explore the map</TextLink>
          </div>
        </Reveal>
        <Reveal delay={120}>
          <div className="rounded-[28px] bg-surface p-6 sm:p-8">
            {grid ? <MiniHeatmap grid={grid} /> : <div className="aspect-[16/9] animate-pulse rounded-2xl bg-white/[0.04]" />}
          </div>
        </Reveal>
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- AI

function Bubble({ lang, children, delay }: { lang: string; children: ReactNode; delay: number }) {
  return (
    <Reveal delay={delay}>
      <div className="rounded-[24px] bg-surface p-6">
        <p className="text-xs font-semibold uppercase tracking-wider text-muted">{lang}</p>
        <div className="mt-3 text-[17px] leading-relaxed text-ink">{children}</div>
      </div>
    </Reveal>
  )
}

function AiSection() {
  return (
    <Section className="bg-[#0a0a0a]">
      <div className="grid items-center gap-14 md:grid-cols-2">
        <div className="order-2 space-y-4 md:order-1">
          <Bubble lang="English · truck driver" delay={0}>
            <b>Leave at 9:00 AM instead of 6:00 AM.</b>
            <span className="text-muted"> Route risk drops from 72 to 25 — dense fog between km 0 and 149 until 7:50.</span>
          </Bubble>
          <Bubble lang="हिन्दी · माता-पिता" delay={100}>
            <b>बाहर निकलते समय ठीक से फिट N95 मास्क पहनें।</b>
            <span className="text-muted"> AQI 235 (ख़राब) रहने का अनुमान है।</span>
          </Bubble>
          <p className="px-2 text-xs text-muted">Examples from real forecasts.</p>
        </div>
        <Reveal className="order-1 md:order-2">
          <Eyebrow>Action plans</Eyebrow>
          <Headline className="!text-[36px] sm:!text-[52px]">
            <span className="block">Advice in your words.</span>
            <span className="mt-2 block leading-[1.3] text-muted">और आपकी भाषा में।</span>
          </Headline>
          <Lead>
            Google Gemini turns the verified numbers into a plan for who you are — commuter, rider, driver, parent, school
            — and every reason cites a number. It never invents data. If the model is slow, a rule-based plan steps in.
          </Lead>
          <div className="mt-6 flex flex-wrap gap-2 text-sm text-ink/80">
            {['Commuter', 'Two-wheeler', 'Truck driver', 'Parent', 'School admin', 'Elderly', 'Outdoor worker'].map((p) => (
              <span key={p} className="rounded-full bg-white/[0.08] px-3 py-1">
                {p}
              </span>
            ))}
          </div>
          <div className="mt-6 flex items-center gap-2 text-sm text-muted">
            <Languages className="h-4 w-4" aria-hidden="true" /> English and हिन्दी
          </div>
        </Reveal>
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- alerts

function AlertsSection() {
  return (
    <Section>
      <div className="text-center">
        <Reveal>
          <Eyebrow>Nightly alerts</Eyebrow>
          <Headline>
            Every night at 9.
            <br />
            <span className="text-muted">Before you even ask.</span>
          </Headline>
        </Reveal>
      </div>
      <Reveal delay={120}>
        <div className="mx-auto mt-14 max-w-md rounded-[24px] border border-white/10 bg-white/[0.06] p-5 text-left shadow-2xl shadow-black/60 backdrop-blur-xl">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-action/20 text-ice">
              <Mail className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between text-xs text-muted">
                <span>WinterShield</span>
                <span>9:00 PM</span>
              </div>
              <p className="truncate text-[15px] font-semibold text-ink">Leave at 09:00 tomorrow (fog on your route)</p>
            </div>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            Route risk at 06:00: 72/100 (High). Safest time: 09:00 → 25/100, 65% lower risk. Use low beam and fog lamps…
          </p>
        </div>
      </Reveal>
      <Reveal delay={200}>
        <Lead className="mx-auto text-center">
          Amazon EventBridge Scheduler wakes a Lambda at 21:00 India time. It scans tomorrow morning on your route and
          emails the safest time to leave through Amazon SNS. Unsubscribe any time.
        </Lead>
        <div className="mt-8 text-center">
          <TextLink to="/alerts">Set up an alert</TextLink>
        </div>
      </Reveal>
    </Section>
  )
}

// ---------------------------------------------------------------- AWS

const SERVICES: { icon: ReactNode; name: string; role: string }[] = [
  { icon: <Zap className="h-6 w-6" />, name: 'AWS Lambda', role: 'The API and two scheduled jobs' },
  { icon: <Server className="h-6 w-6" />, name: 'Amazon API Gateway', role: 'HTTPS, CORS and throttling' },
  { icon: <Database className="h-6 w-6" />, name: 'Amazon DynamoDB', role: 'Forecasts, map grid, subscriptions' },
  { icon: <Clock className="h-6 w-6" />, name: 'EventBridge Scheduler', role: 'Map every 3 h · alerts at 21:00 IST' },
  { icon: <BellRing className="h-6 w-6" />, name: 'Amazon SNS', role: 'Email alerts with filter policies' },
  { icon: <Globe className="h-6 w-6" />, name: 'AWS Amplify Hosting', role: 'This site, built from GitHub' },
]

function AwsSection() {
  return (
    <Section className="bg-[#0a0a0a]">
      <Reveal>
        <div className="text-center">
          <Eyebrow>Built on AWS</Eyebrow>
          <Headline>
            Serverless.
            <br />
            <span className="text-muted">Awake while you sleep.</span>
          </Headline>
          <Lead className="mx-auto">
            Quiet most of the year, busy on foggy mornings. The whole backend scales with winter and costs almost nothing
            when the air is clear.
          </Lead>
        </div>
      </Reveal>
      <div className="mt-14 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {SERVICES.map((s, i) => (
          <Reveal key={s.name} delay={i * 60}>
            <div className="h-full rounded-[24px] bg-surface p-7">
              <span className="text-ice" aria-hidden="true">
                {s.icon}
              </span>
              <p className="mt-5 text-[19px] font-semibold text-ink">{s.name}</p>
              <p className="mt-1 text-[15px] text-muted">{s.role}</p>
            </div>
          </Reveal>
        ))}
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- closing

function Closing() {
  return (
    <section className="relative overflow-hidden px-5 py-32 text-center sm:py-44">
      <div className="fog-layer slow" aria-hidden="true" />
      <div className="relative mx-auto max-w-[1024px]">
        <Reveal>
          <h2 className="text-gradient font-display text-[52px] font-bold leading-[1.02] sm:text-[88px]">
            Winter is here.
            <br />
            Be ready.
          </h2>
        </Reveal>
        <Reveal delay={120}>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-x-8 gap-y-4">
            <PillLink to="/route">Find my safest time</PillLink>
            <TextLink to="/how-it-works">How it works</TextLink>
          </div>
        </Reveal>
      </div>
    </section>
  )
}

// ---------------------------------------------------------------- page

export default function LandingPage() {
  const replay = replayParam()
  const brief = useQuery({
    // same key as the Brief page, so opening it afterwards is instant
    queryKey: ['risk', DELHI.lat.toFixed(3), DELHI.lon.toFixed(3), 'car', replay],
    queryFn: () => api.riskPoint(DELHI.lat, DELHI.lon, 'car'),
  })
  const route = useQuery({
    queryKey: ['landing-route', replay],
    queryFn: () =>
      api.analyzeRoute(buildRouteRequest(AGRA_DELHI.origin, AGRA_DELHI.destination, 'car', AGRA_DELHI.usual, 12)),
    staleTime: 10 * 60_000,
  })
  const grid = useQuery({ queryKey: ['grid', replay], queryFn: api.grid, staleTime: 5 * 60_000 })

  return (
    <div>
      {brief.data?.replay && (
        <div className="mx-auto max-w-[1024px] px-5 pt-4">
          <ReplayBanner replay={brief.data.replay} />
        </div>
      )}
      <Hero brief={brief.data} />
      <RouteMoment r={route.data} loading={route.isPending} />
      <FourRisks brief={brief.data} />
      <MapSection grid={grid.data} />
      <AiSection />
      <AlertsSection />
      <AwsSection />
      <Closing />
    </div>
  )
}
