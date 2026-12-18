import { useFestive, useReducedMotion } from '../../lib/festive'
import { SantaSleigh } from './SantaSleigh'
import { Snowfall } from './Snowfall'

/** Seasonal decorations. Purely visual: never takes clicks, hidden from screen readers,
 *  and switched off by the snowflake button in the nav or by "reduce motion". */
export function FestiveLayer() {
  const on = useFestive()
  const reduced = useReducedMotion()
  if (!on) return null
  return (
    <>
      {/* Low mist that drifts behind the content. */}
      <div aria-hidden="true" className="winter-mist pointer-events-none fixed inset-x-0 bottom-0 -z-10 h-[38vh] overflow-hidden">
        <div className="winter-mist-layer" />
        <div className="winter-mist-layer slow" />
      </div>
      {!reduced && <Snowfall />}
      {!reduced && <SantaSleigh />}
    </>
  )
}
