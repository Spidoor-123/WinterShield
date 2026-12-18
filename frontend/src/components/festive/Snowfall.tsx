import { useEffect, useRef } from 'react'

type Flake = {
  x: number
  y: number
  r: number
  vy: number
  sway: number
  phase: number
  alpha: number
  crystal: boolean
  spin: number
  angle: number
}

function makeFlake(w: number, h: number, anywhere: boolean): Flake {
  const r = 0.6 + Math.random() ** 2 * 2.6
  return {
    x: Math.random() * w,
    y: anywhere ? Math.random() * h : -10,
    r,
    vy: 18 + r * 16 + Math.random() * 10, // px per second; bigger flakes look closer and fall faster
    sway: 8 + Math.random() * 22,
    phase: Math.random() * Math.PI * 2,
    alpha: 0.35 + Math.random() * 0.5,
    crystal: r > 2 && Math.random() < 0.55,
    spin: (Math.random() - 0.5) * 0.8,
    angle: Math.random() * Math.PI,
  }
}

function drawCrystal(ctx: CanvasRenderingContext2D, f: Flake, x: number) {
  const len = f.r * 2.6
  ctx.save()
  ctx.translate(x, f.y)
  ctx.rotate(f.angle)
  ctx.lineWidth = 0.9
  ctx.beginPath()
  for (let i = 0; i < 6; i++) {
    ctx.moveTo(0, 0)
    ctx.lineTo(len, 0)
    // two small barbs per arm
    ctx.moveTo(len * 0.55, 0)
    ctx.lineTo(len * 0.8, len * 0.22)
    ctx.moveTo(len * 0.55, 0)
    ctx.lineTo(len * 0.8, -len * 0.22)
    ctx.rotate(Math.PI / 3)
  }
  ctx.stroke()
  ctx.restore()
}

/** Gentle snowfall on one canvas over the page. Ignores the pointer and pauses in background tabs. */
export function Snowfall() {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return

    let w = 0
    let h = 0
    let flakes: Flake[] = []
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      w = window.innerWidth
      h = window.innerHeight
      canvas.width = Math.round(w * dpr)
      canvas.height = Math.round(h * dpr)
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      // About one flake per 14 000 px², capped so phones stay light.
      const target = Math.min(110, Math.max(28, Math.round((w * h) / 14000)))
      while (flakes.length < target) flakes.push(makeFlake(w, h, true))
      flakes = flakes.slice(0, target)
    }
    resize()
    window.addEventListener('resize', resize)

    let raf = 0
    let last = performance.now()
    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000)
      last = now
      ctx.clearRect(0, 0, w, h)
      for (const f of flakes) {
        f.y += f.vy * dt
        f.phase += dt * 0.9
        f.angle += f.spin * dt
        if (f.y > h + 10) Object.assign(f, makeFlake(w, h, false))
        const x = f.x + Math.sin(f.phase) * f.sway
        ctx.globalAlpha = f.alpha
        if (f.crystal) {
          ctx.strokeStyle = '#e8f7ff'
          drawCrystal(ctx, f, x)
        } else {
          ctx.fillStyle = '#ffffff'
          ctx.beginPath()
          ctx.arc(x, f.y, f.r, 0, Math.PI * 2)
          ctx.fill()
        }
      }
      ctx.globalAlpha = 1
      raf = requestAnimationFrame(tick)
    }
    const start = () => {
      cancelAnimationFrame(raf)
      last = performance.now()
      raf = requestAnimationFrame(tick)
    }
    const onVisibility = () => (document.hidden ? cancelAnimationFrame(raf) : start())
    document.addEventListener('visibilitychange', onVisibility)
    start()

    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resize)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [])

  return <canvas ref={ref} aria-hidden="true" className="pointer-events-none fixed inset-0 z-[1050] h-full w-full" />
}
