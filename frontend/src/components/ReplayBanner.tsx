import { History } from 'lucide-react'
import type { Replay } from '../lib/types'

/** Replay data must never look live: always show this banner when the API reports replay. */
export function ReplayBanner({ replay }: { replay: Replay }) {
  const date = new Date(replay.captured_at)
  const when = Number.isNaN(date.getTime())
    ? replay.captured_at
    : date.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata' })
  return (
    <p
      role="status"
      className="flex items-center gap-2 rounded-xl border border-risk-moderate/40 bg-risk-moderate/10 px-3 py-2 text-sm text-ink"
    >
      <History className="h-4 w-4 shrink-0 text-risk-moderate" aria-hidden="true" />
      Replay: forecast captured on {when} IST — not live data.
    </p>
  )
}
