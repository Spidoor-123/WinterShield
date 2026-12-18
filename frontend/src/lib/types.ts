// Shapes returned by the WinterShield API (mirror backend/src/app).

export type Level = 'low' | 'moderate' | 'high' | 'severe'
export type Mode = 'car' | 'two_wheeler' | 'truck' | 'bus'
export type Language = 'en' | 'hi'
export type Persona =
  | 'commuter'
  | 'two_wheeler_rider'
  | 'truck_driver'
  | 'school_admin'
  | 'parent'
  | 'elderly_sensitive'
  | 'outdoor_worker'

export interface Health {
  status: string
  env: string
  gemini_configured: boolean
  store: 'memory' | 'dynamodb'
  version: string
}

export interface Place {
  name: string
  admin1?: string | null
  country?: string | null
  lat: number
  lon: number
}

export interface Replay {
  name: string
  captured_at: string
}

export interface HourRow {
  t: number
  local_hour: number
  temp_c: number | null
  apparent_c: number | null
  dew_c: number | null
  rh: number | null
  wind_kmh: number | null
  visibility_m: number | null
  precip_mm: number | null
  cloud_pct: number | null
  pm25: number | null
  pm10: number | null
  naqi: number | null
  aqi_category: string | null
  fog: number
  ice: number
  road: number
  air: number
  cold: number
  overall: number
  level: Level
  dominant: 'fog' | 'road' | 'air' | 'cold'
}

export interface PointBrief {
  location: { lat: number; lon: number; utc_offset_seconds: number }
  generated_at: string
  replay: Replay | null
  now: HourRow | null
  peak_next_24h: { overall: number; level: Level; t: number; dominant: HourRow['dominant'] } | null
  hourly: HourRow[]
  drivers: string[]
  clear_air_window: { start_t: number; end_t: number; avg_naqi: number | null; avg_apparent_c: number | null; score: number } | null
  worst_window: { start_t: number; end_t: number; avg_overall: number } | null
}

export interface RouteRequest {
  origin: Place
  destination: Place
  mode: Mode
  earliest_departure?: string | null
  preferred_departure?: string | null
  window_hours?: number
  step_minutes?: 15 | 30 | 60
}

export interface Departure {
  t: number
  depart_at: string
  arrive_t: number
  arrive_at: string
  route_risk: number
  max_risk: number
  level: Level
  worst_segment_km: number
  dominant_cause: 'fog' | 'ice'
  sample_risks: number[]
}

export interface Segment {
  i: number
  risk: number
  level: Level
}

export interface RouteResult {
  origin: Place
  destination: Place
  mode: Mode
  utc_offset_seconds: number
  generated_at: string
  replay: Replay | null
  route: { geometry: [number, number][]; distance_km: number; duration_min: number; source: 'osrm' | 'straight_line_fallback' }
  samples: { lat: number; lon: number; km: number; gi: number }[]
  departures: Departure[]
  recommended: Departure & { segments: Segment[] }
  requested: (Departure & { segments: Segment[] }) | null
  risk_reduction_pct: number | null
  drivers: string[]
  drivers_for: 'requested' | 'earliest'
}

export interface ActionItem {
  priority: number
  when: string
  action: string
  why: string
  category: 'travel' | 'health' | 'home' | 'work' | 'kids'
}

export interface ActionPlan {
  headline: string
  overall_level: Level
  summary: string
  best_time: string
  actions: ActionItem[]
  avoid: string[]
  emergency_note: string
  language: Language
}

export interface ActionPlanResponse {
  plan: ActionPlan
  source: 'gemini' | 'rules'
  model: string | null
  cached: boolean
  generated_at: string
  reason?: string
}

export type ActionPlanRequest =
  | { type: 'place'; lat: number; lon: number; name?: string; mode: Mode; persona: Persona; language: Language }
  | { type: 'route'; route_request: RouteRequest; persona: Persona; language: Language }

export interface GridPoint {
  lat: number
  lon: number
  fog: (number | null)[]
  naqi: (number | null)[]
}

export interface GridData {
  generated_at: string
  generated_t: number
  step: number
  bbox: { lat_min: number; lat_max: number; lon_min: number; lon_max: number }
  utc_offset_seconds: number
  times: number[]
  aq_available: boolean
  points: GridPoint[]
  replay: Replay | null
}

export type SubscriptionStatus = 'local' | 'pending_confirmation' | 'confirmed' | 'missing' | 'unknown'

export interface SubscribeRequest {
  email: string
  origin: Place
  destination: Place
  usual_departure: string
  mode: Mode
  persona: Persona
  language: Language
}

export interface Subscription {
  id: string
  email_masked: string
  origin: Place
  destination: Place
  usual_departure: string
  mode: Mode
  persona: Persona
  language: Language
  created_at: string
  last_sent_at: string | null
  status: SubscriptionStatus
  channel: 'sns' | 'outbox'
}

export interface TestAlertResult {
  channel: 'sns' | 'outbox'
  message_id: string | null
  subject: string
  body: string
  plan_source: 'gemini' | 'rules'
  recommended_departure: string
  route_risk: number
  status: SubscriptionStatus
}

export interface OutboxMessage {
  id: string
  at: string
  subscription_id: string
  to: string
  subject: string
  body: string
}
