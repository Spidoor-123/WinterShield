import type { LucideIcon } from 'lucide-react'
import { LEVEL_COLOR, LEVEL_LABEL, levelOf } from '../lib/risk'

const R = 42
const ARC = Math.PI * R // half-circle length

/** Semicircle gauge 0–100. The level is spelled out under the number, not just colored. */
export function RiskGauge({
  label,
  score,
  value,
  detail,
  icon: Icon,
}: {
  label: string
  score: number
  value?: string // big text in the middle; defaults to the score
  detail: string // one plain-language line under the gauge
  icon: LucideIcon
}) {
  const level = levelOf(score)
  const color = LEVEL_COLOR[level]
  const filled = (Math.max(0, Math.min(100, score)) / 100) * ARC
  return (
    <figure
      className="flex flex-col items-center rounded-2xl border border-white/10 bg-white/[0.04] p-3 text-center sm:p-4"
      aria-label={`${label}: ${score} out of 100, ${LEVEL_LABEL[level]}. ${detail}`}
    >
      <figcaption className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted">
        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
        {label}
      </figcaption>
      <svg viewBox="0 0 100 58" className="mt-1 w-full max-w-[150px]" aria-hidden="true">
        <path d={`M8 50 A${R} ${R} 0 0 1 92 50`} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="9" strokeLinecap="round" />
        <path
          d={`M8 50 A${R} ${R} 0 0 1 92 50`}
          fill="none"
          stroke={color}
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={`${filled} ${ARC}`}
          style={{ transition: 'stroke-dasharray 600ms ease' }}
        />
        <text x="50" y="47" textAnchor="middle" className="font-display" fontSize="19" fontWeight="700" fill="#e6edf7">
          {value ?? score}
        </text>
      </svg>
      <span className="text-sm font-semibold" style={{ color }}>
        {LEVEL_LABEL[level]}
      </span>
      <span className="mt-1 text-xs leading-snug text-muted">{detail}</span>
    </figure>
  )
}
