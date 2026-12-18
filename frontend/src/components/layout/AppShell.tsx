import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router'
import { FestiveLayer } from '../festive/FestiveLayer'
import { Footer } from './Footer'
import { NavBar } from './NavBar'

export function AppShell() {
  const { pathname } = useLocation()
  const isLanding = pathname === '/'
  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [pathname])

  return (
    <div className="relative isolate flex min-h-screen flex-col">
      <FestiveLayer />
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[2000] focus:rounded-full focus:bg-action focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to content
      </a>
      <NavBar />
      {/* The landing page runs full-bleed; app pages sit in a centred column. */}
      <main id="main" className={isLanding ? 'flex-1' : 'mx-auto w-full max-w-[1100px] flex-1 px-5 pb-20 pt-4'}>
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
