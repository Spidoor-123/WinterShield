import type { Language } from '../lib/types'

const OPTIONS: { value: Language; label: string; full: string }[] = [
  { value: 'en', label: 'EN', full: 'English' },
  { value: 'hi', label: 'हिं', full: 'Hindi' },
]

export function LanguageToggle({ value, onChange }: { value: Language; onChange: (l: Language) => void }) {
  return (
    <fieldset className="flex flex-col gap-1">
      <legend className="mb-1 text-xs font-medium text-muted">Language</legend>
      <div className="inline-flex rounded-xl border border-white/15 bg-night-2 p-0.5">
        {OPTIONS.map((o) => (
          <button
            key={o.value}
            type="button"
            aria-pressed={value === o.value}
            aria-label={o.full}
            onClick={() => onChange(o.value)}
            className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
              value === o.value ? 'bg-ice text-night' : 'text-muted hover:text-ink'
            }`}
          >
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  )
}
