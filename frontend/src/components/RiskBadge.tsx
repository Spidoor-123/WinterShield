import { AlertOctagon, AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import { LEVEL_COLOR, LEVEL_LABEL } from '../lib/risk'
import type { Level } from '../lib/types'

const ICON = { low: CheckCircle2, moderate: Info, high: AlertTriangle, severe: AlertOctagon }

/** Level shown with text + icon + color (never color alone). */
export function RiskBadge({ level, score, size = 'md' }: { level: Level; score?: number; size?: 'sm' | 'md' | 'lg' }) {
  const Icon = ICON[level]
  const color = LEVEL_COLOR[level]
  const pad = size === 'lg' ? 'px-3 py-1.5 text-base' : size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm'
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full font-semibold ${pad}`}
      style={{ color, backgroundColor: `${color}1f`, border: `1px solid ${color}55` }}
    >
      <Icon className={size === 'lg' ? 'h-5 w-5' : 'h-4 w-4'} aria-hidden="true" />
      {LEVEL_LABEL[level]}
      {score !== undefined && <span className="font-display tabular-nums">· {score}</span>}
    </span>
  )
}
