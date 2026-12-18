import { useEffect, useState } from 'react'

function Reindeer({ x, y, delay, lead = false }: { x: number; y: number; delay: number; lead?: boolean }) {
  const style = { animationDelay: `${delay}s` }
  return (
    <g transform={`translate(${x} ${y})`}>
      <g className="deer-bob" style={style}>
        {/* back legs */}
        <g className="deer-legs-back" style={style} stroke="#7a4e2c" strokeWidth="2.4" strokeLinecap="round" fill="none">
          <path d="M-12 3 L-21 10 L-25 8" />
          <path d="M-8 4 L-15 12" />
        </g>
        {/* front legs */}
        <g className="deer-legs-front" style={style} stroke="#7a4e2c" strokeWidth="2.4" strokeLinecap="round" fill="none">
          <path d="M11 3 L20 10 L25 8" />
          <path d="M7 4 L15 12" />
        </g>
        <path d="M-17 -3 l-5 -4" stroke="#c99566" strokeWidth="2.6" strokeLinecap="round" />
        <ellipse cx="0" cy="0" rx="17" ry="7.5" fill="#a8703f" />
        <ellipse cx="1" cy="3" rx="11" ry="3.4" fill="#c99566" />
        <path d="M10 -5 L16 -3 L23 -15 L17 -18 Z" fill="#a8703f" />
        <ellipse cx="24" cy="-17" rx="6.8" ry="3.9" fill="#a8703f" transform="rotate(14 24 -17)" />
        <path d="M18 -21 l-2 -3" stroke="#7a4e2c" strokeWidth="2" strokeLinecap="round" />
        {/* antlers */}
        <path
          d="M20 -20 l-3 -9 m1.2 3.6 l-4.5 -1.2 m3 -3.4 l-1.6 -3.4 M23 -20 l1.5 -8.5 m-0.6 3.4 l4.2 -2.2"
          stroke="#e2c48f"
          strokeWidth="1.6"
          strokeLinecap="round"
          fill="none"
        />
        <circle cx="25" cy="-18.5" r="1" fill="#1a1a1a" />
        {lead ? (
          <>
            <circle cx="30.5" cy="-15.5" r="5" fill="#ff453a" opacity="0.35" className="nose-glow" />
            <circle cx="30.5" cy="-15.5" r="2.1" fill="#ff453a" />
          </>
        ) : (
          <circle cx="30.3" cy="-15.6" r="1.5" fill="#3b2414" />
        )}
        {/* harness */}
        <path d="M-6 -6 Q 0 -2 9 -5" stroke="#d4a72c" strokeWidth="1.6" fill="none" />
        <circle cx="2" cy="-3.6" r="1.2" fill="#ffd60a" />
      </g>
    </g>
  )
}

function SleighArt() {
  return (
    <svg viewBox="-70 -40 400 105" className="h-auto w-[220px] sm:w-[320px]" aria-hidden="true">
      {/* sparkle trail */}
      <g fill="#fff6c8">
        {[
          [-8, 38, 2.2, 0],
          [-24, 30, 1.6, 0.3],
          [-38, 40, 1.3, 0.6],
          [-50, 32, 1.1, 0.9],
          [-62, 37, 0.9, 1.2],
          [-18, 44, 1.2, 0.45],
          [-44, 26, 1, 0.75],
        ].map(([x, y, r, d]) => (
          <circle key={`${x}-${y}`} cx={x} cy={y} r={r} className="twinkle" style={{ animationDelay: `${d}s` }} />
        ))}
      </g>

      {/* reins and traces */}
      <path d="M77 9 Q 120 16 150 22 Q 180 25 210 21 Q 240 24 268 18" stroke="#d4a72c" strokeWidth="1.2" fill="none" />
      <path d="M100 30 Q 125 28 146 25" stroke="#d4a72c" strokeWidth="1.4" fill="none" />

      <Reindeer x={160} y={26} delay={0.25} />
      <Reindeer x={218} y={22} delay={0.12} />
      <Reindeer x={276} y={18} delay={0} lead />

      {/* gift sack and a present */}
      <circle cx="20" cy="12" r="12" fill="#8a5a33" />
      <path d="M12 2 Q 20 -6 28 2" stroke="#6b4426" strokeWidth="2.4" fill="none" strokeLinecap="round" />
      <rect x="29" y="4" width="11" height="11" rx="1.5" fill="#30d158" />
      <path d="M34.5 4 v11 M29 9.5 h11" stroke="#ffd60a" strokeWidth="1.6" />

      {/* Santa */}
      <path d="M66 9 Q 74 8 77 12" stroke="#d0202f" strokeWidth="5" strokeLinecap="round" fill="none" />
      <circle cx="78" cy="12.5" r="2.6" fill="#1c1c1e" />
      <ellipse cx="60" cy="14" rx="13" ry="12" fill="#d0202f" />
      <rect x="47.5" y="15" width="25" height="3.2" fill="#1c1c1e" />
      <rect x="57.5" y="14.6" width="4" height="4" fill="#ffd60a" />
      <circle cx="63" cy="-3" r="6.2" fill="#f2c9a7" />
      <path d="M56.5 -2 Q 60 12 70 -2 Q 66 2.5 63 2.5 Q 60 2.5 56.5 -2 Z" fill="#ffffff" />
      <path d="M57 -6 Q 61 -19 72 -15 Q 68 -11 70.5 -6 Z" fill="#d0202f" />
      <path d="M56 -6 Q 63.5 -9 71.5 -6" stroke="#ffffff" strokeWidth="3.6" strokeLinecap="round" fill="none" />
      <circle cx="72.5" cy="-15" r="2.5" fill="#ffffff" />
      <circle cx="65.5" cy="-4" r="0.9" fill="#1a1a1a" />

      {/* sleigh body */}
      <path
        d="M4 4 Q -2 30 14 44 L 88 45 Q 100 44 103 29 L 106 21 Q 96 25 86 25 L 34 26 Q 16 26 12 8 Q 10 2 4 4 Z"
        fill="#c8102e"
      />
      <path d="M14 44 L 88 45 Q 100 44 103 29" stroke="#ffd60a" strokeWidth="1.6" fill="none" />
      <path d="M4 4 Q 0 -3 8 -4" stroke="#ffd60a" strokeWidth="2" strokeLinecap="round" fill="none" />
      <path d="M40 33 q 8 -6 16 0 q 8 6 16 0" stroke="#ffd60a" strokeWidth="1.2" fill="none" opacity="0.8" />

      {/* runners */}
      <path d="M24 45 L 22 54 M 78 45 L 80 54" stroke="#d4a72c" strokeWidth="2" />
      <path d="M-4 47 Q -10 54 2 55 L 96 55 Q 110 55 112 44" stroke="#e2b93b" strokeWidth="2.6" fill="none" strokeLinecap="round" />
    </svg>
  )
}

/** Santa's sleigh crosses the sky about every 20 seconds, at a random height. */
export function SantaSleigh() {
  const [flight, setFlight] = useState<{ id: number; top: number } | null>(null)

  useEffect(() => {
    let id = 0
    let timer = window.setTimeout(function launch() {
      id += 1
      setFlight({ id, top: 10 + Math.random() * 16 })
      // Each crossing takes 16 s; the next one follows 2-7 s after it ends.
      timer = window.setTimeout(launch, 18000 + Math.random() * 5000)
    }, 1500)
    return () => window.clearTimeout(timer)
  }, [])

  if (!flight) return null
  return (
    <div
      key={flight.id}
      aria-hidden="true"
      className="sleigh-flight pointer-events-none fixed left-0 -z-[5]"
      style={{ top: `${flight.top}vh` }}
      onAnimationEnd={(e) => e.target === e.currentTarget && setFlight(null)}
    >
      <div className="sleigh-bob drop-shadow-[0_0_14px_rgba(255,214,10,0.25)]">
        <SleighArt />
      </div>
    </div>
  )
}
