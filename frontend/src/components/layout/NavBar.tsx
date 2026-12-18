import { Menu, Snowflake, X } from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink } from 'react-router'
import { setFestive, useFestive } from '../../lib/festive'
import { Logo } from './Logo'

const LINKS = [
  { to: '/brief', label: 'Brief' },
  { to: '/route', label: 'Route Guard' },
  { to: '/map', label: 'Risk Map' },
  { to: '/alerts', label: 'Alerts' },
  { to: '/how-it-works', label: 'How it works' },
]

function linkClass({ isActive }: { isActive: boolean }) {
  return `text-[13px] transition-colors duration-200 ${isActive ? 'text-ink' : 'text-ink/70 hover:text-ink'}`
}

/** Thin, translucent bar that blurs the page beneath it. */
export function NavBar() {
  const [open, setOpen] = useState(false)
  const festive = useFestive()

  return (
    <header className="sticky top-0 z-[1000] border-b border-white/[0.08] bg-black/70 backdrop-blur-xl backdrop-saturate-150">
      <nav className="mx-auto flex h-12 max-w-[1024px] items-center justify-between gap-6 px-5" aria-label="Main">
        <Link to="/" className="flex items-center gap-2 text-ink/90 hover:text-ink" aria-label="WinterShield home" onClick={() => setOpen(false)}>
          <Logo className="h-[22px] w-[22px]" />
          <span className="text-[15px] font-semibold tracking-tight">WinterShield</span>
        </Link>
        <div className="hidden items-center gap-8 md:flex">
          {LINKS.map((l) => (
            <NavLink key={l.to} to={l.to} className={linkClass}>
              {l.label}
            </NavLink>
          ))}
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setFestive(!festive)}
            aria-pressed={festive}
            aria-label={festive ? 'Turn off snow and Santa' : 'Turn on snow and Santa'}
            title={festive ? 'Turn off snow and Santa' : 'Turn on snow and Santa'}
            className={`rounded-full p-2 transition-colors ${festive ? 'text-ice hover:text-white' : 'text-ink/50 hover:text-ink'}`}
          >
            <Snowflake className="h-[18px] w-[18px]" aria-hidden="true" />
          </button>
          <Link
            to="/route"
            className="hidden rounded-full bg-action px-3.5 py-1 text-xs font-medium text-white transition-colors hover:bg-[#3395ff] sm:inline-block"
          >
            Find my safest time
          </Link>
          <button
            type="button"
            className="rounded-full p-2 text-ink/80 hover:text-ink md:hidden"
            aria-label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
            onClick={() => setOpen((o) => !o)}
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </nav>
      {open && (
        <div className="border-t border-white/[0.08] px-5 pb-6 pt-2 md:hidden">
          {LINKS.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `block border-b border-white/[0.06] py-3.5 text-2xl font-semibold tracking-tight ${isActive ? 'text-ink' : 'text-ink/80'}`
              }
            >
              {l.label}
            </NavLink>
          ))}
        </div>
      )}
    </header>
  )
}
