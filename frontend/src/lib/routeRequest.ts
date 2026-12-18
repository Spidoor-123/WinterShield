import { nextIstOccurrence, toIstIso } from './format'
import type { Mode, Place, RouteRequest } from './types'

export const ROUTE_PRESETS: { label: string; origin: Place; destination: Place; usual: string }[] = [
  {
    label: 'Agra → Delhi (Yamuna Expressway)',
    origin: { name: 'Agra', lat: 27.1767, lon: 78.0081 },
    destination: { name: 'New Delhi', lat: 28.6139, lon: 77.209 },
    usual: '06:00',
  },
  {
    label: 'Noida → Gurugram',
    origin: { name: 'Noida', lat: 28.5355, lon: 77.391 },
    destination: { name: 'Gurugram', lat: 28.4595, lon: 77.0266 },
    usual: '07:30',
  },
]

/** Scan from 2 h before the usual time (or from now, if that has passed) for `windowHours`. */
export function buildRouteRequest(
  origin: Place,
  destination: Place,
  mode: Mode,
  usual: string,
  windowHours: number,
): RouteRequest {
  const preferred = nextIstOccurrence(usual, 10)
  const earliestUnix = preferred.unix - 2 * 3600
  const nowUnix = Date.now() / 1000
  return {
    origin,
    destination,
    mode,
    preferred_departure: preferred.iso,
    earliest_departure: earliestUnix > nowUnix ? toIstIso(earliestUnix) : null,
    window_hours: windowHours,
    step_minutes: 30,
  }
}
