import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BellRing, CheckCircle2, Clock, Inbox, MailCheck, MailWarning, RefreshCw, Send, Trash2 } from 'lucide-react'
import { type FormEvent, useCallback, useState, useSyncExternalStore } from 'react'
import { useSearchParams } from 'react-router'
import { LanguageToggle } from '../components/LanguageToggle'
import { LocationSearch } from '../components/LocationSearch'
import { PersonaPicker } from '../components/PersonaPicker'
import { Button } from '../components/ui/Button'
import { Card, CardTitle } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { Select } from '../components/ui/Select'
import { Skeleton } from '../components/ui/Skeleton'
import { usePrefs } from '../hooks/usePrefs'
import { ApiError, api } from '../lib/api'
import { MODE_LABEL } from '../lib/risk'
import type { Language, Mode, Persona, Place, Subscription, SubscriptionStatus, TestAlertResult } from '../lib/types'

// ---------------------------------------------------------------- saved subscription ids (localStorage)

const KEY = 'wintershield.alerts'
const listeners = new Set<() => void>()
let cached: string[] | null = null

function readIds(): string[] {
  if (cached) return cached
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    cached = Array.isArray(v) ? v.filter((x) => typeof x === 'string') : []
  } catch {
    cached = []
  }
  return cached as string[]
}

function writeIds(ids: string[]) {
  cached = ids
  try {
    localStorage.setItem(KEY, JSON.stringify(ids))
  } catch {
    /* private mode */
  }
  listeners.forEach((l) => l())
}

const EMPTY: string[] = []
function useSavedIds(): [string[], (id: string) => void, (id: string) => void] {
  const ids = useSyncExternalStore(
    (fn) => {
      listeners.add(fn)
      return () => listeners.delete(fn)
    },
    readIds,
    () => EMPTY,
  )
  const add = useCallback((id: string) => writeIds([id, ...readIds().filter((x) => x !== id)]), [])
  const remove = useCallback((id: string) => writeIds(readIds().filter((x) => x !== id)), [])
  return [ids, add, remove]
}

// ---------------------------------------------------------------- helpers

function placeFromParams(p: URLSearchParams, prefix: 'o' | 'd'): Place | null {
  const lat = Number(p.get(`${prefix}_lat`))
  const lon = Number(p.get(`${prefix}_lon`))
  if (!p.has(`${prefix}_lat`) || !p.has(`${prefix}_lon`) || Number.isNaN(lat) || Number.isNaN(lon)) return null
  return { name: p.get(`${prefix}_name`) || 'Selected place', lat, lon }
}

const STATUS: Record<SubscriptionStatus, { label: string; tone: string; Icon: typeof MailCheck }> = {
  local: { label: 'Local demo — messages go to the outbox below', tone: 'text-ice', Icon: Inbox },
  pending_confirmation: { label: 'Waiting for you to confirm the email from AWS', tone: 'text-risk-moderate', Icon: MailWarning },
  confirmed: { label: 'Active — you will get an email every night at 9 PM IST', tone: 'text-risk-low', Icon: MailCheck },
  missing: { label: 'The email subscription no longer exists. Unsubscribe and subscribe again.', tone: 'text-risk-severe', Icon: MailWarning },
  unknown: { label: 'Status unavailable right now', tone: 'text-muted', Icon: Clock },
}

const inputCls =
  'rounded-xl border border-white/15 bg-night-2 px-3 py-2 text-sm text-ink placeholder:text-muted/60 focus:border-ice focus:outline-none'

// ---------------------------------------------------------------- subscribe form

function SubscribeForm({ onCreated }: { onCreated: (s: Subscription) => void }) {
  const [params] = useSearchParams()
  const [prefs] = usePrefs()
  const [email, setEmail] = useState('')
  const [origin, setOrigin] = useState<Place | null>(() => placeFromParams(params, 'o'))
  const [destination, setDestination] = useState<Place | null>(() => placeFromParams(params, 'd'))
  const [usual, setUsual] = useState(() => (/^\d{2}:\d{2}$/.test(params.get('usual') ?? '') ? params.get('usual')! : '07:30'))
  const [mode, setMode] = useState<Mode>(() => {
    const m = params.get('mode')
    return m && m in MODE_LABEL ? (m as Mode) : prefs.mode
  })
  const [persona, setPersona] = useState<Persona>(prefs.persona)
  const [language, setLanguage] = useState<Language>(prefs.language)

  const mutation = useMutation({
    mutationFn: api.subscribe,
    onSuccess: (s) => {
      onCreated(s)
      setEmail('')
    },
  })

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (!origin || !destination) return
    mutation.mutate({ email: email.trim(), origin, destination, usual_departure: usual, mode, persona, language })
  }

  return (
    <Card>
      <CardTitle>Alert me every night for my commute</CardTitle>
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="grid gap-3 md:grid-cols-2">
          <LocationSearch label="From" value={origin} onSelect={setOrigin} />
          <LocationSearch label="To" value={destination} onSelect={setDestination} />
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex min-w-[16rem] flex-1 flex-col gap-1 text-xs font-medium text-muted">
            Email
            <input
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className={inputCls}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            I usually leave at (IST)
            <input type="time" required value={usual} onChange={(e) => setUsual(e.target.value)} className={inputCls} />
          </label>
          <Select
            label="Vehicle"
            value={mode}
            onChange={(e) => setMode(e.target.value as Mode)}
            options={Object.entries(MODE_LABEL).map(([value, label]) => ({ value, label }))}
          />
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <PersonaPicker value={persona} onChange={setPersona} />
          <LanguageToggle value={language} onChange={setLanguage} />
          <Button type="submit" variant="primary" disabled={!origin || !destination || !email || mutation.isPending}>
            <BellRing className="h-4 w-4" aria-hidden="true" />
            {mutation.isPending ? 'Subscribing…' : 'Subscribe'}
          </Button>
        </div>
        {mutation.isError && <ErrorState message={mutation.error.message} />}
        {mutation.isSuccess &&
          (mutation.data.channel === 'sns' ? (
            <p role="status" className="flex items-start gap-2 rounded-xl border border-risk-moderate/30 bg-risk-moderate/10 p-3 text-sm text-ink">
              <MailWarning className="mt-0.5 h-4 w-4 shrink-0 text-risk-moderate" aria-hidden="true" />
              <span>
                Almost done: check your inbox (and spam folder) for an email from <b>AWS Notifications</b> and click{' '}
                <b>Confirm subscription</b>. Alerts start after you confirm.
              </span>
            </p>
          ) : (
            <p role="status" className="flex items-start gap-2 rounded-xl border border-ice/30 bg-ice/10 p-3 text-sm text-ink">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-ice" aria-hidden="true" />
              Subscribed. The API is running locally without AWS, so alerts are written to the outbox below instead of
              being emailed.
            </p>
          ))}
        <p className="text-xs text-muted">
          We store only your email and this commute, only to send these alerts. Every email has an unsubscribe link.
        </p>
      </form>
    </Card>
  )
}

// ---------------------------------------------------------------- one subscription

function TestResult({ r }: { r: TestAlertResult }) {
  return (
    <div className="mt-3 rounded-xl border border-white/10 bg-night-2/60 p-3">
      <p className="text-xs text-muted">
        {r.channel === 'sns' ? 'Sent by Amazon SNS' : 'Written to the outbox'} · plan by{' '}
        {r.plan_source === 'gemini' ? 'Gemini' : 'rule-based fallback'}
      </p>
      <p className="mt-1 text-sm font-semibold text-ink">{r.subject}</p>
      <pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap font-sans text-xs leading-relaxed text-muted">{r.body}</pre>
    </div>
  )
}

function SubscriptionCard({ id, onGone }: { id: string; onGone: (id: string) => void }) {
  const qc = useQueryClient()
  const q = useQuery({
    queryKey: ['alert', id],
    queryFn: () => api.getAlert(id),
    retry: (n, err) => !(err instanceof ApiError && err.status === 404) && n < 2,
  })
  const test = useMutation({
    mutationFn: () => api.testAlert(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['alert', id] })
      qc.invalidateQueries({ queryKey: ['outbox'] })
    },
  })
  const del = useMutation({ mutationFn: () => api.deleteAlert(id), onSuccess: () => onGone(id) })

  if (q.isPending) return <Skeleton className="h-28" />
  if (q.isError) {
    if (q.error instanceof ApiError && q.error.status === 404) {
      return (
        <Card className="flex items-center justify-between gap-3 text-sm text-muted">
          This alert no longer exists.
          <Button variant="ghost" onClick={() => onGone(id)}>
            Remove
          </Button>
        </Card>
      )
    }
    return <ErrorState message={q.error.message} onRetry={() => q.refetch()} />
  }

  const s = q.data
  const st = STATUS[s.status] ?? STATUS.unknown
  return (
    <Card>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="font-display text-lg font-semibold text-ink">
            {s.origin.name} → {s.destination.name}
          </p>
          <p className="text-sm text-muted">
            Leaves around {s.usual_departure} IST · {MODE_LABEL[s.mode]} · {s.language === 'hi' ? 'हिन्दी' : 'English'} ·{' '}
            {s.email_masked}
          </p>
          <p className={`mt-2 flex items-center gap-1.5 text-sm font-medium ${st.tone}`}>
            <st.Icon className="h-4 w-4" aria-hidden="true" /> {st.label}
          </p>
          {s.last_sent_at && (
            <p className="mt-1 text-xs text-muted">Last sent {new Date(s.last_sent_at).toLocaleString()}</p>
          )}
          <p className="mt-1 text-xs text-muted/70">Subscription id: {s.id}</p>
        </div>
        <div className="flex flex-wrap gap-2 sm:justify-end">
          {s.status === 'pending_confirmation' && (
            <Button onClick={() => q.refetch()} disabled={q.isFetching}>
              <RefreshCw className={`h-4 w-4 ${q.isFetching ? 'animate-spin' : ''}`} aria-hidden="true" /> I confirmed it
            </Button>
          )}
          <Button
            variant="primary"
            onClick={() => test.mutate()}
            disabled={test.isPending || s.status === 'pending_confirmation' || s.status === 'missing'}
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            {test.isPending ? 'Checking your route…' : 'Send test alert now'}
          </Button>
          <Button variant="ghost" onClick={() => del.mutate()} disabled={del.isPending}>
            <Trash2 className="h-4 w-4" aria-hidden="true" /> Unsubscribe
          </Button>
        </div>
      </div>
      {test.isError && (
        <div className="mt-3">
          <ErrorState message={test.error.message} />
        </div>
      )}
      {del.isError && (
        <div className="mt-3">
          <ErrorState message={del.error.message} />
        </div>
      )}
      {test.data && <TestResult r={test.data} />}
    </Card>
  )
}

// ---------------------------------------------------------------- local outbox

function Outbox() {
  const q = useQuery({ queryKey: ['outbox'], queryFn: api.outbox, refetchInterval: 15_000 })
  if (q.isPending) return <Skeleton className="h-24" />
  if (q.isError) return null // 404 on AWS: there is no outbox there
  return (
    <Card>
      <CardTitle aside={<span className="text-xs text-muted">local mode only</span>}>
        <span className="flex items-center gap-2">
          <Inbox className="h-4 w-4 text-ice" aria-hidden="true" /> Outbox — what the emails would say
        </span>
      </CardTitle>
      {q.data.length === 0 ? (
        <p className="text-sm text-muted">Nothing sent yet. Subscribe, then press “Send test alert now”.</p>
      ) : (
        <ul className="space-y-2">
          {q.data.map((m) => (
            <li key={m.id}>
              <details className="rounded-xl border border-white/10 bg-night-2/60 p-3">
                <summary className="cursor-pointer text-sm text-ink">
                  <span className="font-semibold">{m.subject}</span>
                  <span className="ml-2 text-xs text-muted">
                    to {m.to} · {new Date(m.at).toLocaleString()}
                  </span>
                </summary>
                <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-muted">{m.body}</pre>
              </details>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

// ---------------------------------------------------------------- page

export default function AlertsPage() {
  const [ids, add, remove] = useSavedIds()
  const health = useQuery({ queryKey: ['health'], queryFn: api.health, staleTime: 60_000 })
  const qc = useQueryClient()

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-display flex items-center gap-2 text-2xl font-semibold">
          <BellRing className="h-6 w-6 text-ice" aria-hidden="true" /> Nightly commute alerts
        </h1>
        <p className="mt-1 max-w-2xl text-sm text-muted">
          Every night at 9 PM IST, a scheduled AWS Lambda checks fog and frost along your route for tomorrow morning and
          emails you the safest time to leave, with a short plan.
        </p>
      </header>

      <SubscribeForm
        onCreated={(s) => {
          qc.setQueryData(['alert', s.id], s)
          add(s.id)
        }}
      />

      {ids.length > 0 && (
        <section className="space-y-3" aria-label="Your alerts on this device">
          <h2 className="font-display text-lg font-semibold">Your alerts on this device</h2>
          {ids.map((id) => (
            <SubscriptionCard key={id} id={id} onGone={remove} />
          ))}
        </section>
      )}

      {health.data && health.data.env !== 'aws' && <Outbox />}
    </div>
  )
}
