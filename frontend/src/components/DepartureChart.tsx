import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { formatDayTime, formatLocal } from '../lib/format'
import { LEVEL_COLOR, LEVEL_LABEL } from '../lib/risk'
import type { Departure } from '../lib/types'

interface Props {
  departures: Departure[]
  offset: number
  requestedT?: number
  recommendedT: number
  selectedT: number
  onSelect: (t: number) => void
}

function Tip({ active, payload, offset }: { active?: boolean; payload?: { payload: Departure }[]; offset: number }) {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  return (
    <div className="rounded-xl border border-white/10 bg-night-2/95 p-3 text-xs shadow-xl">
      <p className="font-semibold text-ink">Leave {formatDayTime(d.t, offset)}</p>
      <p style={{ color: LEVEL_COLOR[d.level] }} className="font-semibold">
        Route risk {d.route_risk} · {LEVEL_LABEL[d.level]}
      </p>
      <p className="text-muted">
        Worst {d.max_risk} at km {d.worst_segment_km.toFixed(0)} ({d.dominant_cause}) · arrive {formatLocal(d.arrive_t, offset)}
      </p>
    </div>
  )
}

/** Route risk for every scanned departure. Click a bar (or use the select) to recolor the map. */
export function DepartureChart({ departures, offset, requestedT, recommendedT, selectedT, onSelect }: Props) {
  return (
    <div>
      <div className="h-56 w-full" role="img" aria-label="Route risk for each departure time">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={departures} margin={{ top: 8, right: 4, bottom: 0, left: -22 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
            <XAxis
              dataKey="t"
              tickFormatter={(t: number) => formatLocal(t, offset).replace(':00', '')}
              interval="preserveStartEnd"
              minTickGap={18}
              stroke="#94a3b8"
              fontSize={11}
              tickLine={false}
            />
            <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} stroke="#94a3b8" fontSize={11} tickLine={false} />
            <Tooltip content={<Tip offset={offset} />} cursor={{ fill: 'rgba(255,255,255,0.05)' }} />
            <Bar dataKey="route_risk" radius={[4, 4, 0, 0]} isAnimationActive={false}>
              {departures.map((d) => {
                const isRec = d.t === recommendedT
                const isReq = d.t === requestedT
                const isSel = d.t === selectedT
                return (
                  <Cell
                    key={d.t}
                    fill={LEVEL_COLOR[d.level]}
                    fillOpacity={isSel || isRec || isReq ? 1 : 0.55}
                    stroke={isSel ? '#e6edf7' : isRec ? '#7dd3fc' : 'none'}
                    strokeWidth={isSel || isRec ? 2 : 0}
                    cursor="pointer"
                    onClick={() => onSelect(d.t)}
                  />
                )
              })}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <label className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
        Show the map for departure
        <select
          className="rounded-lg border border-white/15 bg-night-2 px-2 py-1 text-sm text-ink"
          value={selectedT}
          onChange={(e) => onSelect(Number(e.target.value))}
        >
          {departures.map((d) => (
            <option key={d.t} value={d.t}>
              {formatDayTime(d.t, offset)} — risk {d.route_risk}
              {d.t === recommendedT ? ' (recommended)' : d.t === requestedT ? ' (your time)' : ''}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}
