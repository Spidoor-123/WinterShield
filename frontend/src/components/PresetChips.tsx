import { PRESET_CITIES } from '../lib/risk'
import type { Place } from '../lib/types'

export function PresetChips({ onPick, active }: { onPick: (p: Place) => void; active?: string }) {
  return (
    <div className="flex flex-wrap gap-2" aria-label="Quick picks">
      {PRESET_CITIES.map((c) => (
        <button
          key={c.name}
          type="button"
          onClick={() => onPick(c)}
          aria-pressed={active === c.name}
          className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
            active === c.name
              ? 'border-ice bg-ice/15 text-ice'
              : 'border-white/15 text-muted hover:border-white/30 hover:text-ink'
          }`}
        >
          {c.name}
        </button>
      ))}
    </div>
  )
}
