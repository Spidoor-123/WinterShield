// Typed client for the WinterShield API. Every function throws ApiError on failure.
import type {
  ActionPlanRequest,
  ActionPlanResponse,
  GridData,
  Health,
  Mode,
  OutboxMessage,
  Place,
  PointBrief,
  RouteRequest,
  RouteResult,
  SubscribeRequest,
  Subscription,
  TestAlertResult,
} from './types'

export const API_URL: string = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  status: number
  code: string
  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

const REPLAY_KEY = 'wintershield.replay'

/** Replay mode is driven by the page URL (?replay=fog-morning) so a demo link reproduces it.
 *  It sticks for the browser tab while navigating between pages; ?replay=off turns it off. */
export function replayParam(): string | null {
  if (typeof window === 'undefined') return null
  const fromUrl = new URLSearchParams(window.location.search).get('replay')
  try {
    if (fromUrl === 'off') sessionStorage.removeItem(REPLAY_KEY)
    else if (fromUrl) sessionStorage.setItem(REPLAY_KEY, fromUrl)
    return sessionStorage.getItem(REPLAY_KEY)
  } catch {
    return fromUrl && fromUrl !== 'off' ? fromUrl : null
  }
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('content-type', 'application/json')
  const replay = replayParam()
  if (replay) headers.set('x-replay', replay)

  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, 'network_error', 'Could not reach the WinterShield API. Check your connection.')
  }
  const text = await res.text()
  let body: unknown = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = null
  }
  if (!res.ok) {
    const err = (body as { error?: { code?: string; message?: string } } | null)?.error
    throw new ApiError(res.status, err?.code ?? 'http_error', err?.message ?? `Request failed (${res.status})`)
  }
  return body as T
}

export const api = {
  health: () => request<Health>('/api/health'),
  geocode: (q: string) => request<Place[]>(`/api/geocode?q=${encodeURIComponent(q)}`),
  riskPoint: (lat: number, lon: number, mode: Mode) =>
    request<PointBrief>(`/api/risk/point?lat=${lat.toFixed(4)}&lon=${lon.toFixed(4)}&mode=${mode}`),
  analyzeRoute: (body: RouteRequest) =>
    request<RouteResult>('/api/route/analyze', { method: 'POST', body: JSON.stringify(body) }),
  actionPlan: (body: ActionPlanRequest) =>
    request<ActionPlanResponse>('/api/ai/action-plan', { method: 'POST', body: JSON.stringify(body) }),
  grid: () => request<GridData>('/api/map/grid'),
  subscribe: (body: SubscribeRequest) =>
    request<Subscription>('/api/alerts/subscribe', { method: 'POST', body: JSON.stringify(body) }),
  getAlert: (id: string) => request<Subscription>(`/api/alerts/${encodeURIComponent(id)}`),
  deleteAlert: (id: string) => request<null>(`/api/alerts/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  testAlert: (id: string) =>
    request<TestAlertResult>(`/api/alerts/${encodeURIComponent(id)}/test`, { method: 'POST' }),
  outbox: () => request<OutboxMessage[]>('/api/alerts/outbox'),
}
