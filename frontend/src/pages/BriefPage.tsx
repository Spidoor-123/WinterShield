import { useQuery } from '@tanstack/react-query'
import { Car, CloudFog, LocateFixed, Snowflake, Wind } from 'lucide-react'
import { useCallback } from 'react'
import { useSearchParams } from 'react-router'
import { ActionPlanCard } from '../components/ActionPlanCard'
import { ClearAirCard } from '../components/ClearAirCard'
import { DriversList } from '../components/DriversList'
import { LevelLegend } from '../components/LevelLegend'
import { LocationSearch } from '../components/LocationSearch'
import { PresetChips } from '../components/PresetChips'
import { ReplayBanner } from '../components/ReplayBanner'
import { RiskBadge } from '../components/RiskBadge'
import { RiskGauge } from '../components/RiskGauge'
import { TimelineChart } from '../components/TimelineChart'
import { Button } from '../components/ui/Button'
import { Card, CardTitle } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { ErrorState } from '../components/ui/ErrorState'
import { Select } from '../components/ui/Select'
import { Skeleton } from '../components/ui/Skeleton'
import { useGeolocation } from '../hooks/useGeolocation'
import { usePrefs } from '../hooks/usePrefs'
import { api, replayParam } from '../lib/api'
import { describeVisibility, fmtNum, formatDayTime, formatLocal } from '../lib/format'
import { DOMINANT_LABEL, LEVEL_LABEL, MODE_LABEL, PRESET_CITIES } from '../lib/risk'
import type { Mode, Place, PointBrief } from '../lib/types'

const DEFAULT = PRESET_CITIES[0]

/** Location lives in the URL (/?lat=..&lon=..&name=..) so a shared link reproduces the view. */
function usePlaceParam(): [Place, (p: Place) => void] {
  const [params, setParams] = useSearchParams()
  const lat = Number(params.get('lat'))
  const lon = Number(params.get('lon'))
  const valid = params.has('lat') && params.has('lon') && Math.abs(lat) <= 90 && Math.abs(lon) <= 180
  const place: Place = valid ? { name: params.get('name') || 'Selected location', lat, lon } : DEFAULT
  const setPlace = useCallback(
    (p: Place) => {
      setParams((prev) => {
        const next = new URLSearchParams(prev)
        next.set('lat', p.lat.toFixed(4))
        next.set('lon', p.lon.toFixed(4))
        next.set('name', p.name)
        return next
      })
    },
    [setParams],
  )
  return [place, setPlace]
}

function Headline({ brief, place }: { brief: PointBrief; place: Place }) {
  const off = brief.location.utc_offset_seconds
  const peak = brief.peak_next_24h
  const now = brief.now
  if (!peak || !now) return null
  return (
    <Card className="overflow-hidden">
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm text-muted">
            {place.name} · now {formatLocal(now.t, off)}
          </p>
          <h1 className="font-display mt-1 text-2xl font-semibold leading-tight text-ink sm:text-3xl">
            Peak risk {peak.overall} ({LEVEL_LABEL[peak.level]}) at {formatDayTime(peak.t, off)}
            <span className="text-muted"> — {DOMINANT_LABEL[peak.dominant]}</span>
          </h1>
          {brief.worst_window && (
            <p className="mt-2 text-sm text-muted">
              Worst stretch: {formatLocal(brief.worst_window.start_t, off)}–{formatLocal(brief.worst_window.end_t, off)}{' '}
              (average {brief.worst_window.avg_overall})
            </p>
          )}
        </div>
        <div className="flex flex-col items-start gap-1 md:items-end">
          <span className="text-xs uppercase tracking-wide text-muted">Next 24 h</span>
          <RiskBadge level={peak.level} score={peak.overall} size="lg" />
          <span className="text-xs text-muted">
            Right now: {LEVEL_LABEL[now.level]} ({now.overall})
          </span>
        </div>
      </div>
    </Card>
  )
}

function Gauges({ brief, mode }: { brief: PointBrief; mode: Mode }) {
  const r = brief.now
  if (!r) return null
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <RiskGauge label="Fog / visibility" icon={CloudFog} score={r.fog} detail={describeVisibility(r.visibility_m)} />
      <RiskGauge
        label="Road"
        icon={Car}
        score={r.road}
        detail={`${MODE_LABEL[mode]} · ${r.ice > r.fog ? 'frost risk' : 'fog-driven'}${r.local_hour >= 20 || r.local_hour <= 6 ? ', night' : ''}`}
      />
      <RiskGauge
        label="Air (AQI)"
        icon={Wind}
        score={r.air}
        value={fmtNum(r.naqi)}
        detail={`${r.aqi_category ?? 'No data'} · indicative AQI (CPCB scale) from hourly forecast`}
      />
      <RiskGauge
        label="Cold"
        icon={Snowflake}
        score={r.cold}
        value={fmtNum(r.apparent_c, 0, '°')}
        detail={`Feels like ${fmtNum(r.apparent_c, 1, ' °C')} · actual ${fmtNum(r.temp_c, 1, ' °C')}`}
      />
    </div>
  )
}

function BriefSkeleton() {
  return (
    <div className="space-y-4" aria-label="Loading brief">
      <Skeleton className="h-32" />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-44" />
        ))}
      </div>
      <Skeleton className="h-80" />
    </div>
  )
}

export default function BriefPage() {
  const [place, setPlace] = usePlaceParam()
  const [prefs, setPrefs] = usePrefs()
  const geo = useGeolocation(useCallback((lat, lon) => setPlace({ name: 'My location', lat, lon }), [setPlace]))

  const query = useQuery({
    queryKey: ['risk', place.lat.toFixed(3), place.lon.toFixed(3), prefs.mode, replayParam()],
    queryFn: () => api.riskPoint(place.lat, place.lon, prefs.mode),
  })
  const brief = query.data

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Brief" title={<>Today, hour by hour.<br /><span className="text-muted">{place.name}.</span></>} />
      <section aria-label="Choose a location" className="space-y-3 pt-2">
        <div className="flex flex-col gap-3 md:flex-row md:items-end">
          <div className="md:max-w-md md:flex-1">
            <LocationSearch label="Where are you?" value={place} onSelect={setPlace} />
          </div>
          <div className="flex items-end gap-3">
            <Button onClick={geo.locate} disabled={geo.status === 'locating'}>
              <LocateFixed className="h-4 w-4" aria-hidden="true" />
              {geo.status === 'locating' ? 'Locating…' : 'Use my location'}
            </Button>
            <Select
              label="Vehicle"
              value={prefs.mode}
              onChange={(e) => setPrefs({ mode: e.target.value as Mode })}
              options={Object.entries(MODE_LABEL).map(([value, label]) => ({ value, label }))}
            />
          </div>
        </div>
        {geo.status === 'error' && <p className="text-sm text-risk-high">{geo.error}</p>}
        <PresetChips onPick={setPlace} active={place.name} />
      </section>

      {brief?.replay && <ReplayBanner replay={brief.replay} />}

      {query.isPending && <BriefSkeleton />}
      {query.isError && <ErrorState message={query.error.message} onRetry={() => query.refetch()} />}

      {brief && (
        <>
          <Headline brief={brief} place={place} />
          <Gauges brief={brief} mode={prefs.mode} />
          <Card>
            <CardTitle aside={<LevelLegend />}>Next 48 hours</CardTitle>
            <TimelineChart rows={brief.hourly} offset={brief.location.utc_offset_seconds} />
          </Card>
          <div className="grid gap-4 md:grid-cols-2">
            <DriversList drivers={brief.drivers} />
            <ClearAirCard brief={brief} />
          </div>
          <ActionPlanCard target={{ type: 'place', lat: place.lat, lon: place.lon, name: place.name }} />
        </>
      )}
    </div>
  )
}
