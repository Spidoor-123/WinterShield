import { LEVEL_BANDS, LEVEL_COLOR, LEVEL_LABEL } from '../lib/risk'

export function LevelLegend() {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Risk levels">
      {LEVEL_BANDS.map((b) => (
        <li key={b.level} className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: LEVEL_COLOR[b.level] }} aria-hidden="true" />
          {LEVEL_LABEL[b.level]} {b.from}–{b.to === 100 ? 100 : b.to - 1}
        </li>
      ))}
    </ul>
  )
}
