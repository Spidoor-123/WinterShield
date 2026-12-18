import { useMutation } from '@tanstack/react-query'
import { ArrowRight, ArrowUpDown, BellRing, Info, Route as RouteIcon } from 'lucide-react'
import { type FormEvent, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'
import { ActionPlanCard } from '../components/ActionPlanCard'
import { DepartureChart } from '../components/DepartureChart'
import { DriversList } from '../components/DriversList'
import { LocationSearch } from '../components/LocationSearch'
import { ReplayBanner } from '../components/ReplayBanner'
import { RiskBadge } from '../components/RiskBadge'
import { RouteMap } from '../components/RouteMap'
import { ShareButton } from '../components/ShareButton'
import { Button } from '../components/ui/Button'
import { Card, CardTitle } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { Select } from '../components/ui/Select'
import { Skeleton } from '../components/ui/Skeleton'
import { usePrefs } from '../hooks/usePrefs'
import { api } from '../lib/api'
import { formatDayTime, formatLocal, minutesToText, nextIstOccurrence, toIstIso } from '../lib/format'
import { MODE_LABEL } from '../lib/risk'
import type { Departure, Mode, Place, RouteRequest, RouteResult } from '../lib/types'

const PRESETS: { label: string; origin: Place; destination: Place; usual: string }[] = [
  {
    label: 'Agra → Delhi (Yamuna Expressway)',
    origin: { name: 'Agra', lat: 27.1767, lon: 78.0081 },
    destination: { name: 'New Delhi', lat: 28.6139, lon: 77.209 },
    usual: '06:00',
  },
  {
    label: 'Noida → Gurugram',
    origin: { name: 'Noida', lat: 28.5355, lon: 77.391 },
    destination: { name: 'Gurugram', lat: 28.4595, lon: 77.0266 },
    usual: '07:30',
  },
]

/** Scan from 2 h before the usual time (or from now, if that has passed) for `windowHours`. */
function buildRequest(origin: Place, destination: Place, mode: Mode, usual: string, windowHours: number): RouteRequest {
  const preferred = nextIstOccurrence(usual, 10)
  const earliestUnix = preferred.unix - 2 * 3600
  const nowUnix = Date.now() / 1000
  return {
    origin,
    destination,
    mode,
    preferred_departure: preferred.iso,
    earliest_departure: earliestUnix > nowUnix ? toIstIso(earliestUnix) : null,
    window_hours: windowHours,
    step_minutes: 30,
  }
}

function ResultHeadline({ r }: { r: RouteResult }) {
  const off = r.utc_offset_seconds
  const rec = r.recommended
  const req = r.requested
  const better = req && r.risk_reduction_pct && r.risk_reduction_pct > 0 && req.t !== rec.t
  return (
    <Card>
      <p className="text-sm text-muted">
        {r.origin.name} → {r.destination.name} · {r.route.distance_km.toFixed(0)} km · about{' '}
        {minutesToText(r.route.duration_min)} by {MODE_LABEL[r.mode].toLowerCase()}
      </p>
      {better ? (
        <h1 className="font-display mt-1 text-2xl font-semibold leading-tight text-ink sm:text-4xl">
          Leave at <span className="text-ice">{formatLocal(rec.t, off)}</span> instead of {formatLocal(req.t, off)}
          <ArrowRight className="mx-2 inline h-6 w-6 align-middle text-muted" aria-hidden="true" />
          <span className="text-risk-low">{r.risk_reduction_pct}% lower risk</span>
        </h1>
      ) : (
        <h1 className="font-display mt-1 text-2xl font-semibold leading-tight text-ink sm:text-3xl">
          Safest departure: <span className="text-ice">{formatDayTime(rec.t, off)}</span>
          {req && req.t === rec.t ? ' — your usual time is already the safest' : ''}
        </h1>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
        {req && (
          <span className="flex items-center gap-2 text-muted">
            Your time ({formatDayTime(req.t, off)}): <RiskBadge level={req.level} score={req.route_risk} size="sm" />
          </span>
        )}
        <span className="flex items-center gap-2 text-muted">
          Recommended ({formatDayTime(rec.t, off)}, arrive {formatLocal(rec.arrive_t, off)}):{' '}
          <RiskBadge level={rec.level} score={rec.route_risk} size="sm" />
        </span>
      </div>
    </Card>
  )
}

function alertsLink(req: RouteRequest, usual: string) {
  const p = new URLSearchParams({
    o_name: req.origin.name,
    o_lat: String(req.origin.lat),
    o_lon: String(req.origin.lon),
    d_name: req.destination.name,
    d_lat: String(req.destination.lat),
    d_lon: String(req.destination.lon),
    usual,
    mode: req.mode,
  })
  return `/alerts?${p.toString()}`
}

export default function RoutePage() {
  const [prefs, setPrefs] = usePrefs()
  const [origin, setOrigin] = useState<Place | null>(PRESETS[0].origin)
  const [destination, setDestination] = useState<Place | null>(PRESETS[0].destination)
  const [usual, setUsual] = useState(PRESETS[0].usual)
  const [windowHours, setWindowHours] = useState(12)
  const [lastRequest, setLastRequest] = useState<RouteRequest | null>(null)
  const [selectedT, setSelectedT] = useState<number | null>(null)
  const shareRef = useRef<HTMLDivElement>(null)

  const mutation = useMutation({
    mutationFn: (body: RouteRequest) => api.analyzeRoute(body),
    onSuccess: (r) => setSelectedT(r.requested?.t ?? r.recommended.t),
  })
  const r = mutation.data

  const run = (o: Place, d: Place, u: string) => {
    const body = buildRequest(o, d, prefs.mode, u, windowHours)
    setLastRequest(body)
    mutation.mutate(body)
  }
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (origin && destination) run(origin, destination, usual)
  }

  // Everything the map can show: all scanned departures plus the requested/recommended ones.
  const byT = useMemo(() => {
    const m = new Map<number, Departure>()
    if (!r) return m
    for (const d of r.departures) m.set(d.t, d)
    if (r.requested) m.set(r.requested.t, r.requested)
    m.set(r.recommended.t, r.recommended)
    return m
  }, [r])
  const selected = r && selectedT !== null ? byT.get(selectedT) : undefined
  const off = r?.utc_offset_seconds ?? 19800
  const selLabel = selected
    ? `${formatDayTime(selected.t, off)}${selected.t === r?.recommended.t ? ' (recommended)' : selected.t === r?.requested?.t ? ' (your time)' : ''}`
    : ''

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-display flex items-center gap-2 text-2xl font-semibold">
          <RouteIcon className="h-6 w-6 text-ice" aria-hidden="true" /> Route Guard
        </h1>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          We check fog and frost along the real road route for every departure time in your window, and tell you when to
          leave.
        </p>
      </header>

      <Card>
        <form onSubmit={onSubmit} className="space-y-4">
          <div className="grid gap-3 md:grid-cols-[1fr_auto_1fr] md:items-end">
            <LocationSearch label="From" value={origin} onSelect={setOrigin} />
            <Button
              variant="ghost"
              aria-label="Swap start and destination"
              className="justify-self-center"
              onClick={() => {
                setOrigin(destination)
                setDestination(origin)
              }}
            >
              <ArrowUpDown className="h-4 w-4 md:rotate-90" aria-hidden="true" />
            </Button>
            <LocationSearch label="To" value={destination} onSelect={setDestination} />
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <Select
              label="Vehicle"
              value={prefs.mode}
              onChange={(e) => setPrefs({ mode: e.target.value as Mode })}
              options={Object.entries(MODE_LABEL).map(([value, label]) => ({ value, label }))}
            />
            <label className="flex flex-col gap-1 text-xs font-medium text-muted">
              I usually leave at (IST)
              <input
                type="time"
                value={usual}
                onChange={(e) => setUsual(e.target.value)}
                required
                className="rounded-xl border border-white/15 bg-night-2 px-3 py-2 text-sm text-ink focus:border-ice focus:outline-none"
              />
            </label>
            <Select
              label="Scan window"
              value={String(windowHours)}
              onChange={(e) => setWindowHours(Number(e.target.value))}
              options={[
                { value: '6', label: '6 hours' },
                { value: '12', label: '12 hours' },
                { value: '24', label: '24 hours' },
              ]}
            />
            <Button type="submit" variant="primary" disabled={!origin || !destination || mutation.isPending}>
              {mutation.isPending ? 'Scanning departures…' : 'Find the safest time'}
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
            Try:
            {PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                className="rounded-full border border-white/15 px-3 py-1 font-medium hover:border-white/30 hover:text-ink"
                onClick={() => {
                  setOrigin(p.origin)
                  setDestination(p.destination)
                  setUsual(p.usual)
                  run(p.origin, p.destination, p.usual)
                }}
              >
                {p.label}
              </button>
            ))}
          </div>
        </form>
      </Card>

      {mutation.isPending && (
        <div className="space-y-4" aria-label="Scanning departures">
          <Skeleton className="h-28" />
          <Skeleton className="h-96" />
        </div>
      )}
      {mutation.isError && (
        <ErrorState message={mutation.error.message} onRetry={() => lastRequest && mutation.mutate(lastRequest)} />
      )}

      {r && !mutation.isPending && (
        <>
          {r.replay && <ReplayBanner replay={r.replay} />}
          <div ref={shareRef}>
            <ResultHeadline r={r} />
          </div>
          <div className="flex justify-end">
            <ShareButton
              target={shareRef}
              fileName={`wintershield-${r.origin.name}-${r.destination.name}.png`.replace(/\s+/g, '-').toLowerCase()}
              title={`${r.origin.name} → ${r.destination.name}: safest time to leave`}
            />
          </div>
          {r.route.source !== 'osrm' && (
            <p className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-muted">
              <Info className="h-4 w-4 shrink-0" aria-hidden="true" />
              Road routing is unavailable right now, so this uses a straight-line estimate of the route.
            </p>
          )}
          <div className="grid gap-4 lg:grid-cols-5">
            <Card className="lg:col-span-3">
              <CardTitle
                aside={
                  r.requested &&
                  r.requested.t !== r.recommended.t && (
                    <div className="inline-flex rounded-xl border border-white/15 bg-night-2 p-0.5 text-xs" role="group" aria-label="Map shows">
                      {[
                        { t: r.requested.t, label: 'Your time' },
                        { t: r.recommended.t, label: 'Recommended' },
                      ].map((o) => (
                        <button
                          key={o.label}
                          type="button"
                          aria-pressed={selectedT === o.t}
                          onClick={() => setSelectedT(o.t)}
                          className={`rounded-lg px-2.5 py-1 font-medium ${selectedT === o.t ? 'bg-ice text-night' : 'text-muted hover:text-ink'}`}
                        >
                          {o.label}
                        </button>
                      ))}
                    </div>
                  )
                }
              >
                Route risk if you leave {selLabel}
              </CardTitle>
              {selected && <RouteMap result={r} risks={selected.sample_risks} label={selLabel} />}
            </Card>
            <Card className="lg:col-span-2">
              <CardTitle>Risk by departure time</CardTitle>
              <DepartureChart
                departures={r.departures}
                offset={off}
                requestedT={r.requested?.t}
                recommendedT={r.recommended.t}
                selectedT={selectedT ?? r.recommended.t}
                onSelect={setSelectedT}
              />
            </Card>
          </div>
          <DriversList
            drivers={r.drivers}
            title={r.drivers_for === 'requested' ? 'What you would drive into at your usual time' : 'What is on the route'}
          />
          {lastRequest && <ActionPlanCard target={{ type: 'route', route_request: lastRequest }} title="Your trip plan" />}
          {lastRequest && (
            <Card className="flex flex-col items-start gap-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-sm text-ink">
                Get this check every night at 9 PM for this commute, with the safest time to leave tomorrow.
              </p>
              <Link
                to={alertsLink(lastRequest, usual)}
                className="inline-flex items-center gap-2 rounded-xl bg-ice px-4 py-2 text-sm font-medium text-night hover:bg-sky-200"
              >
                <BellRing className="h-4 w-4" aria-hidden="true" /> Alert me every night
              </Link>
            </Card>
          )}
        </>
      )}

      {mutation.isIdle && (
        <p className="text-sm text-muted">
          Pick a route and your usual departure time, or try a preset. Times are in India Standard Time.
        </p>
      )}
    </div>
  )
}
