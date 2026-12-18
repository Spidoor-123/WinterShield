import { useQuery } from '@tanstack/react-query'
import { CloudFog, Map as MapIcon, Wind } from 'lucide-react'
import { useCallback, useMemo, useState } from 'react'
import { GridMap, type GridLayer } from '../components/GridMap'
import { LevelLegend } from '../components/LevelLegend'
import { ReplayBanner } from '../components/ReplayBanner'
import { TimeSlider } from '../components/TimeSlider'
import { Button } from '../components/ui/Button'
import { Card, CardTitle } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { Skeleton } from '../components/ui/Skeleton'
import { api, replayParam } from '../lib/api'
import { formatDayTime } from '../lib/format'
import { AQI_BANDS, aqiBand } from '../lib/risk'
import type { GridData } from '../lib/types'

function minutesAgo(t: number): string {
  const min = Math.max(0, Math.round((Date.now() / 1000 - t) / 60))
  if (min < 1) return 'just now'
  if (min < 60) return `${min} min ago`
  const h = Math.floor(min / 60)
  return `${h} h ${min % 60} min ago`
}

/** Index of the hour containing "now" (hours already over are not shown). In replay, "now" is
 *  the capture time. */
function firstCurrentIndex(grid: GridData): number {
  const now = grid.replay ? grid.generated_t : Date.now() / 1000
  const i = grid.times.findIndex((t) => t + 3600 > now)
  return i === -1 ? grid.times.length - 1 : i
}

function stats(grid: GridData, idx: number) {
  let dense = 0
  let worstAqi: number | null = null
  let veryPoor = 0
  for (const p of grid.points) {
    const f = p.fog[idx]
    const a = p.naqi[idx]
    if (f !== null && f !== undefined && f >= 75) dense++
    if (a !== null && a !== undefined) {
      worstAqi = worstAqi === null ? a : Math.max(worstAqi, a)
      if (a > 300) veryPoor++
    }
  }
  return { dense, worstAqi, veryPoor }
}

function AqiLegend() {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Indian AQI categories">
      {AQI_BANDS.map((b, i) => (
        <li key={b.label} className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: b.color }} aria-hidden="true" />
          {b.label} {i === 0 ? 0 : AQI_BANDS[i - 1].max + 1}–{b.max}
        </li>
      ))}
    </ul>
  )
}

export default function MapPage() {
  const grid = useQuery({ queryKey: ['grid', replayParam()], queryFn: api.grid, staleTime: 5 * 60_000 })
  const health = useQuery({ queryKey: ['health'], queryFn: api.health, staleTime: 60_000 })
  const [layer, setLayer] = useState<GridLayer>('fog')
  const [picked, setPicked] = useState<number | null>(null)

  const g = grid.data
  const minIdx = g ? firstCurrentIndex(g) : 0
  const idx = g ? Math.max(minIdx, Math.min(picked ?? minIdx, g.times.length - 1)) : 0
  const onChange = useCallback((i: number) => setPicked(i), [])

  // Hour with the most dense-fog cells: the "jump to worst" shortcut.
  const peakFogIdx = useMemo(() => {
    if (!g) return null
    let best = -1
    let bestCount = 0
    for (let i = minIdx; i < g.times.length; i++) {
      const n = stats(g, i).dense
      if (n > bestCount) {
        best = i
        bestCount = n
      }
    }
    return best >= 0 ? best : null
  }, [g, minIdx])

  const s = g ? stats(g, idx) : null
  const isAws = health.data?.env === 'aws'

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-display flex items-center gap-2 text-2xl font-semibold">
          <MapIcon className="h-6 w-6 text-ice" aria-hidden="true" /> Risk Map — North India
        </h1>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          Fog risk and air quality for the next 24 hours across the Indo-Gangetic plain, on a 1° grid (about 100 km per
          cell). Click a cell for its numbers.
        </p>
      </header>

      {grid.isPending && (
        <div className="space-y-4" aria-label="Loading map">
          <Skeleton className="h-16" />
          <Skeleton className="h-[26rem]" />
        </div>
      )}
      {grid.isError && <ErrorState message={grid.error.message} onRetry={() => grid.refetch()} />}

      {g && s && (
        <>
          {g.replay && <ReplayBanner replay={g.replay} />}
          <Card>
            <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
              <div className="flex flex-wrap items-end gap-3">
                <div className="inline-flex rounded-xl border border-white/15 bg-night-2 p-0.5" role="group" aria-label="Map layer">
                  {(
                    [
                      { id: 'fog', label: 'Fog', Icon: CloudFog },
                      { id: 'aqi', label: 'AQI', Icon: Wind },
                    ] as const
                  ).map(({ id, label, Icon }) => (
                    <button
                      key={id}
                      type="button"
                      aria-pressed={layer === id}
                      onClick={() => setLayer(id)}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
                        layer === id ? 'bg-ice text-night' : 'text-muted hover:text-ink'
                      }`}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" /> {label}
                    </button>
                  ))}
                </div>
                {layer === 'fog' && peakFogIdx !== null && peakFogIdx !== idx && (
                  <Button variant="ghost" onClick={() => setPicked(peakFogIdx)}>
                    Jump to worst fog hour ({formatDayTime(g.times[peakFogIdx], g.utc_offset_seconds)})
                  </Button>
                )}
              </div>
              <div className="w-full lg:max-w-md">
                <TimeSlider times={g.times} offset={g.utc_offset_seconds} value={idx} min={minIdx} onChange={onChange} />
              </div>
            </div>
          </Card>

          <Card>
            <CardTitle
              aside={
                <span className="text-xs text-muted">
                  {g.replay
                    ? 'Captured forecast (replay)'
                    : `Updated ${minutesAgo(g.generated_t)} ${isAws ? 'by a scheduled AWS Lambda (every 3 h)' : '(local mode: computed on demand)'}`}
                </span>
              }
            >
              {layer === 'fog'
                ? s.dense > 0
                  ? `Dense fog likely in ${s.dense} of ${g.points.length} cells`
                  : 'No dense fog expected at this hour'
                : s.worstAqi !== null
                  ? `Worst AQI ${s.worstAqi} (${aqiBand(s.worstAqi).label})${s.veryPoor ? ` · ${s.veryPoor} cells Very Poor or worse` : ''}`
                  : 'Air quality data unavailable'}
            </CardTitle>
            <GridMap grid={g} idx={idx} layer={layer} />
            <div className="mt-2 flex flex-col gap-1">
              {layer === 'fog' ? <LevelLegend /> : <AqiLegend />}
              {layer === 'aqi' && !g.aq_available && (
                <p className="text-xs text-muted">The air-quality feed failed during the last scan; showing fog only.</p>
              )}
              <p className="text-xs text-muted">
                Fog risk is WinterShield's physics score (dew-point spread, humidity, wind, model visibility). AQI is the
                Indian NAQI computed from forecast PM2.5/PM10 — indicative, not a CPCB station reading.
              </p>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
