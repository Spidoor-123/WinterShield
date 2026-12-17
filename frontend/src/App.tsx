import { BrowserRouter, Route, Routes } from 'react-router'
import { AppShell } from './components/layout/AppShell'
import AlertsPage from './pages/AlertsPage'
import BriefPage from './pages/BriefPage'
import HowItWorksPage from './pages/HowItWorksPage'
import MapPage from './pages/MapPage'
import NotFound from './pages/NotFound'
import RoutePage from './pages/RoutePage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<BriefPage />} />
          <Route path="route" element={<RoutePage />} />
          <Route path="map" element={<MapPage />} />
          <Route path="alerts" element={<AlertsPage />} />
          <Route path="how-it-works" element={<HowItWorksPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
