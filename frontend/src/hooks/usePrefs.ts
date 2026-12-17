import { useCallback, useSyncExternalStore } from 'react'
import type { Language, Mode, Persona } from '../lib/types'

export interface Prefs {
  persona: Persona
  language: Language
  mode: Mode
}

const KEY = 'wintershield.prefs'
const DEFAULTS: Prefs = { persona: 'commuter', language: 'en', mode: 'car' }
const listeners = new Set<() => void>()
let cache: Prefs | null = null

function read(): Prefs {
  if (cache) return cache
  try {
    cache = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? '{}') }
  } catch {
    cache = DEFAULTS
  }
  return cache as Prefs
}

function subscribe(fn: () => void) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

/** Persona, language and vehicle mode, shared across pages and persisted in localStorage. */
export function usePrefs(): [Prefs, (patch: Partial<Prefs>) => void] {
  const prefs = useSyncExternalStore(subscribe, read, () => DEFAULTS)
  const update = useCallback((patch: Partial<Prefs>) => {
    cache = { ...read(), ...patch }
    try {
      localStorage.setItem(KEY, JSON.stringify(cache))
    } catch {
      /* private mode: keep in memory only */
    }
    listeners.forEach((l) => l())
  }, [])
  return [prefs, update]
}
