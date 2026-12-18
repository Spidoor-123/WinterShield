import { Pause, Play } from 'lucide-react'
import { useEffect, useId, useState } from 'react'
import { formatDayTime } from '../lib/format'
import { Button } from './ui/Button'

/** Hour slider with play/pause. Steps through `times[min..]`, looping back to `min`. */
export function TimeSlider({
  times,
  offset,
  value,
  min = 0,
  onChange,
}: {
  times: number[]
  offset: number
  value: number
  min?: number
  onChange: (i: number) => void
}) {
  const id = useId()
  const [playing, setPlaying] = useState(false)
  const max = times.length - 1

  useEffect(() => {
    if (!playing) return
    const t = setInterval(() => onChange(value >= max ? min : value + 1), 900)
    return () => clearInterval(t)
  }, [playing, value, min, max, onChange])

  return (
    <div className="flex items-center gap-3">
      <Button
        variant="secondary"
        className="!px-3"
        onClick={() => setPlaying((p) => !p)}
        aria-label={playing ? 'Pause animation' : 'Play the next 24 hours'}
      >
        {playing ? <Pause className="h-4 w-4" aria-hidden="true" /> : <Play className="h-4 w-4" aria-hidden="true" />}
      </Button>
      <div className="flex-1">
        <label htmlFor={id} className="mb-1 block text-xs font-medium text-muted">
          Forecast hour: <span className="font-display text-sm text-ink">{formatDayTime(times[value], offset)}</span> (IST)
        </label>
        <input
          id={id}
          type="range"
          min={min}
          max={max}
          step={1}
          value={value}
          onChange={(e) => {
            setPlaying(false)
            onChange(Number(e.target.value))
          }}
          aria-valuetext={formatDayTime(times[value], offset)}
          className="w-full accent-[var(--color-ice)]"
        />
      </div>
    </div>
  )
}
