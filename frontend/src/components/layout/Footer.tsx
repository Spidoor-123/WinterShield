import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../../lib/api'

function ApiStatus() {
  const { data, isError, isLoading } = useQuery({
    queryKey: ['health'],
    queryFn: api.health,
    staleTime: 60_000,
    retry: 1,
  })
  const dot = isLoading ? 'bg-muted' : isError ? 'bg-risk-severe' : 'bg-risk-low'
  const label = isLoading
    ? 'Checking service…'
    : isError
      ? 'Service unreachable'
      : `All systems normal · ${data?.store === 'dynamodb' ? 'DynamoDB' : 'local store'} · AI by ${
          data?.gemini_configured ? 'Gemini' : 'rules'
        }`
  return (
    <span className="inline-flex items-center gap-2" role="status">
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden="true" />
      {label}
    </span>
  )
}

const ext = 'hover:underline underline-offset-2'

export function Footer() {
  return (
    <footer className="bg-[#0a0a0a] text-xs text-muted">
      <div className="mx-auto max-w-[1024px] px-5 py-10">
        <p className="border-b border-white/[0.08] pb-5 leading-relaxed">
          Risk scores are forecasts, not guarantees. Fog can form faster than any model predicts — always drive to the
          conditions you see. Air quality is an indicative CPCB-scale index computed from forecast PM2.5 and PM10.
        </p>
        <div className="grid grid-cols-2 gap-8 py-8 sm:grid-cols-4">
          <div>
            <h3 className="mb-3 font-semibold text-ink/90">Explore</h3>
            <ul className="space-y-2.5">
              {[
                ['/brief', 'Brief'],
                ['/route', 'Route Guard'],
                ['/map', 'Risk Map'],
                ['/alerts', 'Alerts'],
              ].map(([to, label]) => (
                <li key={to}>
                  <Link to={to} className={ext}>
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="mb-3 font-semibold text-ink/90">Learn</h3>
            <ul className="space-y-2.5">
              <li>
                <Link to="/how-it-works" className={ext}>
                  How it works
                </Link>
              </li>
              <li>
                <Link to="/how-it-works" className={ext}>
                  Privacy
                </Link>
              </li>
            </ul>
          </div>
          <div>
            <h3 className="mb-3 font-semibold text-ink/90">Data</h3>
            <ul className="space-y-2.5">
              <li>
                <a className={ext} href="https://open-meteo.com/" target="_blank" rel="noreferrer">
                  Open-Meteo (CC BY 4.0)
                </a>
              </li>
              <li>
                <a className={ext} href="https://project-osrm.org/" target="_blank" rel="noreferrer">
                  OSRM routing
                </a>
              </li>
              <li>
                <a className={ext} href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
                  © OpenStreetMap contributors
                </a>
              </li>
            </ul>
          </div>
          <div>
            <h3 className="mb-3 font-semibold text-ink/90">Built on AWS</h3>
            <ul className="space-y-2.5">
              <li>Lambda · API Gateway</li>
              <li>DynamoDB · SNS</li>
              <li>EventBridge Scheduler</li>
              <li>Amplify Hosting</li>
            </ul>
          </div>
        </div>
        <div className="flex flex-col gap-3 border-t border-white/[0.08] pt-5 sm:flex-row sm:items-center sm:justify-between">
          <p>WinterShield · Built for Winter Hacks 2026</p>
          <ApiStatus />
        </div>
      </div>
    </footer>
  )
}
