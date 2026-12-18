import { useSyncExternalStore } from 'react'

/** Seasonal decorations (snow, mist, Santa's sleigh). On by default; the choice is saved in this browser. */
const KEY = 'wintershield.festive'
const listeners = new Set<() => void>()

function read(): boolean {
  try {
    return localStorage.getItem(KEY) !== 'off'
  } catch {
    return true
  }
}

let current = typeof window === 'undefined' ? true : read()

export function setFestive(on: boolean) {
  current = on
  try {
    localStorage.setItem(KEY, on ? 'on' : 'off')
  } catch {
    // Private mode: keep the choice for this visit only.
  }
  listeners.forEach((l) => l())
}

function subscribe(l: () => void) {
  listeners.add(l)
  return () => listeners.delete(l)
}

export function useFestive(): boolean {
  return useSyncExternalStore(subscribe, () => current, () => true)
}

const motionQuery = '(prefers-reduced-motion: reduce)'

function subscribeMotion(l: () => void) {
  const mq = window.matchMedia(motionQuery)
  mq.addEventListener('change', l)
  return () => mq.removeEventListener('change', l)
}

/** True when the visitor asked the OS for less motion: decorations then stay still or hidden. */
export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribeMotion, () => window.matchMedia(motionQuery).matches, () => false)
}
