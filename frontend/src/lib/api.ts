// Typed client for the WinterShield API. Every function throws ApiError on failure.
import type { Health } from './types'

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

function replayParam(): string | null {
  // Replay mode is driven by the page URL (?replay=fog-morning) so a demo link reproduces it.
  if (typeof window === 'undefined') return null
  return new URLSearchParams(window.location.search).get('replay')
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
}
