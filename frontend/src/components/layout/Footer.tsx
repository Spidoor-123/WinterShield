import { useQuery } from '@tanstack/react-query'
import { api } from '../../lib/api'

function ApiStatus() {
  const { data, isError, isLoading } = useQuery({
    queryKey: ['health'],
    queryFn: api.health,
    staleTime: 60_000,
    retry: 1,
  })
  const dot = isLoading ? 'bg-slate-500' : isError ? 'bg-risk-severe' : 'bg-risk-low'
  const label = isLoading
    ? 'Checking API…'
    : isError
      ? 'API unreachable'
      : `API ok · ${data?.store === 'dynamodb' ? 'DynamoDB' : 'in-memory store'} · AI ${
          data?.gemini_configured ? 'Gemini' : 'rules fallback'
        }`
  return (
    <span className="inline-flex items-center gap-2" role="status">
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden="true" />
      {label}
    </span>
  )
}

export function Footer() {
  return (
    <footer className="mt-16 border-t border-white/10">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-6 text-xs text-muted md:flex-row md:items-center md:justify-between">
        <p>
          Weather &amp; air quality:{' '}
          <a className="text-ice hover:underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">
            Open-Meteo
          </a>{' '}
          (CC BY 4.0) · Routing:{' '}
          <a className="text-ice hover:underline" href="https://project-osrm.org/" target="_blank" rel="noreferrer">
            OSRM
          </a>{' '}
          /{' '}
          <a
            className="text-ice hover:underline"
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noreferrer"
          >
            © OpenStreetMap contributors
          </a>{' '}
          · Tiles ©{' '}
          <a className="text-ice hover:underline" href="https://carto.com/attributions" target="_blank" rel="noreferrer">
            CARTO
          </a>
        </p>
        <div className="flex items-center gap-4">
          <ApiStatus />
          <span className="rounded-md border border-white/10 px-2 py-1 font-medium text-ink">Built on AWS</span>
        </div>
      </div>
    </footer>
  )
}
