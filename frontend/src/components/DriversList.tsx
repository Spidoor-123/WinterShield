import { Activity } from 'lucide-react'
import { Card, CardTitle } from './ui/Card'

export function DriversList({ drivers, title = 'Why the risk is what it is' }: { drivers: string[]; title?: string }) {
  return (
    <Card>
      <CardTitle>{title}</CardTitle>
      {drivers.length ? (
        <ul className="space-y-2">
          {drivers.map((d) => (
            <li key={d} className="flex gap-2 text-sm leading-relaxed text-ink/90">
              <Activity className="mt-0.5 h-4 w-4 shrink-0 text-ice" aria-hidden="true" />
              {d}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">No significant risk drivers right now.</p>
      )}
    </Card>
  )
}
