import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { describeVisibility, fmtNum, formatDayTime, formatHour } from '../lib/format'
import { LEVEL_BANDS, LEVEL_COLOR, LEVEL_LABEL } from '../lib/risk'
import type { HourRow } from '../lib/types'

const SERIES = [
  { key: 'overall', name: 'Overall', color: '#f5f5f7', width: 2.5 },
  { key: 'fog', name: 'Fog', color: '#64d2ff', width: 1.5 },
  { key: 'air', name: 'Air', color: '#c084fc', width: 1.5 },
  { key: 'cold', name: 'Cold', color: '#60a5fa', width: 1.5 },
] as const

interface TipProps {
  active?: boolean
  payload?: { payload: HourRow }[]
  offset: number
}

function Tip({ active, payload, offset }: TipProps) {
  if (!active || !payload?.length) return null
  const r = payload[0].payload
  return (
    <div className="rounded-xl border border-white/10 bg-night-2/95 p-3 text-xs shadow-xl">
      <p className="mb-1 font-semibold text-ink">{formatDayTime(r.t, offset)}</p>
      <p style={{ color: LEVEL_COLOR[r.level] }} className="font-semibold">
        Overall {r.overall} · {LEVEL_LABEL[r.level]}
      </p>
      <ul className="mt-1 space-y-0.5 text-muted">
        <li>
          Fog {r.fog} · {describeVisibility(r.visibility_m)}
        </li>
        <li>
          Air {r.air} · AQI {fmtNum(r.naqi)} {r.aqi_category ?? ''}
        </li>
        <li>
          Cold {r.cold} · feels like {fmtNum(r.apparent_c, 1, ' °C')}
        </li>
        <li>
          Humidity {fmtNum(r.rh, 0, '%')} · wind {fmtNum(r.wind_kmh, 0, ' km/h')}
        </li>
      </ul>
    </div>
  )
}

/** 48-hour risk timeline with level bands in the background and a "now" marker. */
export function TimelineChart({ rows, offset }: { rows: HourRow[]; offset: number }) {
  if (!rows.length) return null
  const now = rows[0].t
  return (
    <div>
      <div className="h-64 w-full sm:h-72" role="img" aria-label="48-hour risk timeline for fog, air, cold and overall risk">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
            {LEVEL_BANDS.map((b) => (
              <ReferenceArea key={b.level} y1={b.from} y2={b.to} fill={LEVEL_COLOR[b.level]} fillOpacity={0.06} stroke="none" />
            ))}
            <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
            <XAxis
              dataKey="t"
              type="number"
              domain={['dataMin', 'dataMax']}
              tickFormatter={(t: number) => formatHour(t, offset)}
              ticks={rows.filter((r) => r.local_hour % 6 === 0).map((r) => r.t)}
              stroke="#86868b"
              fontSize={11}
              tickLine={false}
            />
            <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} stroke="#86868b" fontSize={11} tickLine={false} />
            <Tooltip content={<Tip offset={offset} />} />
            <ReferenceLine x={now} stroke="#64d2ff" strokeDasharray="4 4" label={{ value: 'now', fill: '#64d2ff', fontSize: 11, position: 'insideTopLeft' }} />
            {SERIES.map((s) => (
              <Line
                key={s.key}
                dataKey={s.key}
                name={s.name}
                stroke={s.color}
                strokeWidth={s.width}
                dot={false}
                type="monotone"
                isAnimationActive={false}
              />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {SERIES.map((s) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <span className="h-0.5 w-4 rounded" style={{ backgroundColor: s.color }} aria-hidden="true" />
            {s.name}
          </li>
        ))}
      </ul>
    </div>
  )
}
