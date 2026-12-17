import { Sun } from 'lucide-react'
import { fmtNum, formatDay, formatLocal } from '../lib/format'
import type { PointBrief } from '../lib/types'
import { Card, CardTitle } from './ui/Card'

export function ClearAirCard({ brief }: { brief: PointBrief }) {
  const w = brief.clear_air_window
  const off = brief.location.utc_offset_seconds
  return (
    <Card>
      <CardTitle aside={<Sun className="h-5 w-5 text-risk-moderate" aria-hidden="true" />}>Clear Air Window</CardTitle>
      {w ? (
        <>
          <p className="font-display text-2xl font-semibold text-ink">
            {formatLocal(w.start_t, off)} – {formatLocal(w.end_t, off)}
          </p>
          <p className="text-sm text-muted">{formatDay(w.start_t, off)} · best 2 hours to be outside</p>
          <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-muted">Indicative AQI</dt>
              <dd className="font-display text-lg text-ink">{fmtNum(w.avg_naqi)}</dd>
            </div>
            <div>
              <dt className="text-muted">Feels like</dt>
              <dd className="font-display text-lg text-ink">{fmtNum(w.avg_apparent_c, 0, ' °C')}</dd>
            </div>
          </dl>
        </>
      ) : (
        <p className="text-sm text-muted">
          No safe outdoor window in the next 24 hours — every daytime hour has fog or poor air. Keep outdoor time short.
        </p>
      )}
    </Card>
  )
}
