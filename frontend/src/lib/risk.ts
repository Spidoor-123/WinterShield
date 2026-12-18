import type { Level, Mode, Persona } from './types'

export const LEVEL_COLOR: Record<Level, string> = {
  low: '#30d158',
  moderate: '#ffd60a',
  high: '#ff9f0a',
  severe: '#ff453a',
}

export const LEVEL_LABEL: Record<Level, string> = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  severe: 'Severe',
}

export const LEVEL_BANDS: { from: number; to: number; level: Level }[] = [
  { from: 0, to: 25, level: 'low' },
  { from: 25, to: 50, level: 'moderate' },
  { from: 50, to: 75, level: 'high' },
  { from: 75, to: 100, level: 'severe' },
]

export function levelOf(score: number): Level {
  if (score <= 24) return 'low'
  if (score <= 49) return 'moderate'
  if (score <= 74) return 'high'
  return 'severe'
}

export const DOMINANT_LABEL: Record<string, string> = {
  fog: 'fog',
  road: 'fog on the road',
  air: 'polluted air',
  cold: 'cold',
  ice: 'frost on the road',
}

export const MODE_LABEL: Record<Mode, string> = {
  car: 'Car',
  two_wheeler: 'Two-wheeler',
  truck: 'Truck',
  bus: 'Bus',
}

export const PERSONAS: { id: Persona; label: string }[] = [
  { id: 'commuter', label: 'Daily commuter' },
  { id: 'two_wheeler_rider', label: 'Two-wheeler rider' },
  { id: 'truck_driver', label: 'Truck / bus driver' },
  { id: 'school_admin', label: 'School / office admin' },
  { id: 'parent', label: 'Parent / caregiver' },
  { id: 'elderly_sensitive', label: 'Elderly / health-sensitive' },
  { id: 'outdoor_worker', label: 'Outdoor worker' },
]

export const PRESET_CITIES = [
  { name: 'New Delhi', lat: 28.6139, lon: 77.209 },
  { name: 'Lucknow', lat: 26.8467, lon: 80.9462 },
  { name: 'Amritsar', lat: 31.634, lon: 74.8723 },
  { name: 'Patna', lat: 25.5941, lon: 85.1376 },
  { name: 'Kanpur', lat: 26.4499, lon: 80.3319 },
  { name: 'Shimla', lat: 31.1048, lon: 77.1734 },
]

/** CPCB National AQI categories (India), with colors tuned for the dark theme. */
export const AQI_BANDS: { max: number; label: string; color: string }[] = [
  { max: 50, label: 'Good', color: '#30d158' },
  { max: 100, label: 'Satisfactory', color: '#a3e635' },
  { max: 200, label: 'Moderate', color: '#ffd60a' },
  { max: 300, label: 'Poor', color: '#ff9f0a' },
  { max: 400, label: 'Very Poor', color: '#ff453a' },
  { max: 500, label: 'Severe', color: '#bf5af2' },
]

export function aqiBand(naqi: number) {
  return AQI_BANDS.find((b) => naqi <= b.max) ?? AQI_BANDS[AQI_BANDS.length - 1]
}
