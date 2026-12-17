import { PERSONAS } from '../lib/risk'
import type { Persona } from '../lib/types'
import { Select } from './ui/Select'

export function PersonaPicker({ value, onChange }: { value: Persona; onChange: (p: Persona) => void }) {
  return (
    <Select
      label="I am a"
      value={value}
      onChange={(e) => onChange(e.target.value as Persona)}
      options={PERSONAS.map((p) => ({ value: p.id, label: p.label }))}
    />
  )
}
