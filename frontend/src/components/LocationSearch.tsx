import { useQuery } from '@tanstack/react-query'
import { Loader2, MapPin, Search } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { api } from '../lib/api'
import type { Place } from '../lib/types'

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const id = setTimeout(() => setV(value), ms)
    return () => clearTimeout(id)
  }, [value, ms])
  return v
}

function placeLabel(p: Place) {
  return [p.name, p.admin1, p.country].filter(Boolean).join(', ')
}

/** Accessible combobox: type ≥ 2 letters, arrow keys to move, Enter to pick. */
export function LocationSearch({
  label,
  placeholder = 'Search a city or town',
  value,
  onSelect,
}: {
  label: string
  placeholder?: string
  value?: Place | null
  onSelect: (p: Place) => void
}) {
  const id = useId()
  const [text, setText] = useState(value?.name ?? '')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const boxRef = useRef<HTMLDivElement>(null)
  const q = useDebounced(text.trim(), 250)

  // When the selected place changes from outside (preset chip, URL, swap), show its name.
  const valueKey = value ? `${value.name}|${value.lat}|${value.lon}` : ''
  const [lastKey, setLastKey] = useState(valueKey)
  if (valueKey !== lastKey) {
    setLastKey(valueKey)
    setText(value?.name ?? '')
  }

  const { data = [], isFetching, isError } = useQuery({
    queryKey: ['geocode', q.toLowerCase()],
    queryFn: () => api.geocode(q),
    enabled: open && q.length >= 2 && q !== value?.name,
    staleTime: 24 * 3600_000,
  })

  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (!boxRef.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const pick = (p: Place) => {
    onSelect(p)
    setText(p.name)
    setOpen(false)
  }

  const showList = open && q.length >= 2 && q !== value?.name
  return (
    <div className="relative" ref={boxRef}>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-muted">
        {label}
      </label>
      <div className="flex items-center gap-2 rounded-xl border border-white/15 bg-night-2 px-3 focus-within:border-ice">
        <Search className="h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
        <input
          id={id}
          role="combobox"
          aria-expanded={showList}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          autoComplete="off"
          className="w-full bg-transparent py-2 text-sm text-ink placeholder:text-slate-500 focus:outline-none"
          placeholder={placeholder}
          value={text}
          onChange={(e) => {
            setText(e.target.value)
            setOpen(true)
            setActive(0)
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => {
            if (!showList || !data.length) return
            if (e.key === 'ArrowDown') {
              e.preventDefault()
              setActive((a) => (a + 1) % data.length)
            } else if (e.key === 'ArrowUp') {
              e.preventDefault()
              setActive((a) => (a - 1 + data.length) % data.length)
            } else if (e.key === 'Enter') {
              e.preventDefault()
              pick(data[active])
            } else if (e.key === 'Escape') {
              setOpen(false)
            }
          }}
        />
        {isFetching && <Loader2 className="h-4 w-4 shrink-0 animate-spin text-muted" aria-label="Searching" />}
      </div>
      {showList && (
        <ul
          id={`${id}-list`}
          role="listbox"
          className="absolute z-[1100] mt-1 max-h-72 w-full overflow-auto rounded-xl border border-white/10 bg-night-2 py-1 shadow-xl"
        >
          {isError && <li className="px-3 py-2 text-sm text-muted">Search is unavailable right now.</li>}
          {!isError && !isFetching && data.length === 0 && (
            <li className="px-3 py-2 text-sm text-muted">No places found.</li>
          )}
          {data.map((p, i) => (
            <li
              key={`${p.lat},${p.lon}`}
              role="option"
              aria-selected={i === active}
              className={`flex cursor-pointer items-center gap-2 px-3 py-2 text-sm ${i === active ? 'bg-white/10' : ''}`}
              onMouseEnter={() => setActive(i)}
              onMouseDown={(e) => {
                e.preventDefault()
                pick(p)
              }}
            >
              <MapPin className="h-4 w-4 shrink-0 text-ice" aria-hidden="true" />
              {placeLabel(p)}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
