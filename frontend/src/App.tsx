import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router'
import { AppShell } from './components/layout/AppShell'
import { Skeleton } from './components/ui/Skeleton'

// Each page is its own chunk: charts and the map library load only where they are used.
const LandingPage = lazy(() => import('./pages/LandingPage'))
const BriefPage = lazy(() => import('./pages/BriefPage'))
const RoutePage = lazy(() => import('./pages/RoutePage'))
const MapPage = lazy(() => import('./pages/MapPage'))
const AlertsPage = lazy(() => import('./pages/AlertsPage'))
const HowItWorksPage = lazy(() => import('./pages/HowItWorksPage'))
const NotFound = lazy(() => import('./pages/NotFound'))

function PageFallback() {
  return (
    <div className="space-y-4" aria-label="Loading page">
      <Skeleton className="h-12 w-2/3" />
      <Skeleton className="h-64" />
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          {(
            [
              ['', LandingPage],
              ['brief', BriefPage],
              ['route', RoutePage],
              ['map', MapPage],
              ['alerts', AlertsPage],
              ['how-it-works', HowItWorksPage],
              ['*', NotFound],
            ] as const
          ).map(([path, Page]) => (
            <Route
              key={path || 'index'}
              index={path === '' ? true : undefined}
              path={path === '' ? undefined : path}
              element={
                <Suspense fallback={<PageFallback />}>
                  <Page />
                </Suspense>
              }
            />
          ))}
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
