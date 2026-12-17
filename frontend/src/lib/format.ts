// Time and value formatting. Times are always shown in the *location's* local time
// (unix seconds + utc offset from the API), never the browser's timezone.

function localParts(t: number, offset: number) {
  const d = new Date((t + offset) * 1000)
  return { h: d.getUTCHours(), m: d.getUTCMinutes(), day: d.getUTCDay(), date: d.getUTCDate() }
}

/** 1797562800, 19800 → "6:30 AM" */
export function formatLocal(t: number, offset: number): string {
  const { h, m } = localParts(t, offset)
  return `${h % 12 || 12}:${String(m).padStart(2, '0')} ${h < 12 ? 'AM' : 'PM'}`
}

/** Compact hour label for chart axes: "6 AM", "12 PM". */
export function formatHour(t: number, offset: number): string {
  const { h } = localParts(t, offset)
  return `${h % 12 || 12} ${h < 12 ? 'AM' : 'PM'}`
}

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

/** "Today", "Tomorrow" or the weekday, relative to `now` in the same local time. */
export function formatDay(t: number, offset: number, now: number = Date.now() / 1000): string {
  const day = (x: number) => Math.floor((x + offset) / 86400)
  const diff = day(t) - day(now)
  if (diff === 0) return 'Today'
  if (diff === 1) return 'Tomorrow'
  return DAYS[localParts(t, offset).day]
}

export function formatDayTime(t: number, offset: number, now?: number): string {
  return `${formatDay(t, offset, now)} ${formatLocal(t, offset)}`
}

/** Visibility in plain language. A typical car is ~4.5 m long. */
export function describeVisibility(m: number | null): string {
  if (m === null) return 'Visibility unknown'
  if (m >= 10000) return 'Visibility 10+ km — clear'
  if (m >= 1000) return `Visibility ${(m / 1000).toFixed(1)} km`
  const cars = Math.max(1, Math.round(m / 4.5 / 10) * 10)
  return `Visibility ${Math.round(m)} m — about ${cars} car lengths`
}

export function fmtNum(x: number | null | undefined, digits = 0, unit = ''): string {
  if (x === null || x === undefined || Number.isNaN(x)) return '—'
  return `${x.toFixed(digits)}${unit}`
}

export function minutesToText(min: number): string {
  const h = Math.floor(min / 60)
  const m = Math.round(min % 60)
  if (h === 0) return `${m} min`
  return m ? `${h} h ${m} min` : `${h} h`
}

/** Next occurrence of a "HH:MM" clock time in India (UTC+05:30) as an ISO string with offset.
 *  If that time has already passed today (or is within `minLeadMin`), use tomorrow. */
export function nextIstOccurrence(hhmm: string, minLeadMin = 0): { iso: string; unix: number } {
  const [h, m] = hhmm.split(':').map(Number)
  const IST = 330 * 60
  const nowUnix = Math.floor(Date.now() / 1000)
  const istDayStart = Math.floor((nowUnix + IST) / 86400) * 86400 - IST
  let unix = istDayStart + h * 3600 + m * 60
  if (unix < nowUnix + minLeadMin * 60) unix += 86400
  return { iso: toIstIso(unix), unix }
}

export function toIstIso(unix: number): string {
  const d = new Date((unix + 330 * 60) * 1000)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())}T${p(d.getUTCHours())}:${p(
    d.getUTCMinutes(),
  )}:00+05:30`
}
