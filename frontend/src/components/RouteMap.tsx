import 'leaflet/dist/leaflet.css'
import { useEffect, useMemo } from 'react'
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { LEVEL_COLOR, levelOf } from '../lib/risk'
import type { RouteResult } from '../lib/types'
import { LevelLegend } from './LevelLegend'

const TILE_URL = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
const TILE_ATTR =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap()
  useEffect(() => {
    if (points.length > 1) map.fitBounds(points, { padding: [28, 28] })
  }, [map, points])
  return null
}

/** Route polyline cut at the sample points; each piece colored by the risk at the chosen departure. */
export function RouteMap({ result, risks, label }: { result: RouteResult; risks: number[]; label: string }) {
  const { geometry } = result.route
  const pieces = useMemo(() => {
    const s = result.samples
    return s.slice(0, -1).map((a, i) => {
      const b = s[i + 1]
      const inner = geometry.slice(a.gi + 1, b.gi + 1)
      const path: [number, number][] = [[a.lat, a.lon], ...inner, [b.lat, b.lon]]
      const risk = Math.max(risks[i] ?? 0, risks[i + 1] ?? 0)
      return { path, risk, kmFrom: a.km, kmTo: b.km }
    })
  }, [result.samples, geometry, risks])

  const origin = geometry[0]
  const dest = geometry[geometry.length - 1]
  return (
    <div>
      <div
        className="h-72 overflow-hidden rounded-xl border border-white/10 sm:h-96"
        role="img"
        aria-label={`Map of the route from ${result.origin.name} to ${result.destination.name}, colored by risk for ${label}`}
      >
        <MapContainer center={origin} zoom={8} scrollWheelZoom={false} className="h-full w-full">
          <TileLayer url={TILE_URL} attribution={TILE_ATTR} subdomains="abcd" maxZoom={19} />
          <FitBounds points={geometry} />
          {/* dark casing under the colored line keeps it readable on any tile */}
          <Polyline positions={geometry} pathOptions={{ color: '#0b1220', weight: 9, opacity: 0.9 }} />
          {pieces.map((p, i) => (
            <Polyline
              key={`${i}-${p.risk}`}
              positions={p.path}
              pathOptions={{ color: LEVEL_COLOR[levelOf(p.risk)], weight: 5, opacity: 0.95, lineCap: 'round' }}
            >
              <Tooltip sticky>
                km {p.kmFrom.toFixed(0)}–{p.kmTo.toFixed(0)} · risk {p.risk}
              </Tooltip>
            </Polyline>
          ))}
          <CircleMarker center={origin} radius={7} pathOptions={{ color: '#e6edf7', fillColor: '#0b1220', fillOpacity: 1, weight: 3 }}>
            <Tooltip direction="top" offset={[0, -6]} permanent>
              {result.origin.name || 'Start'}
            </Tooltip>
          </CircleMarker>
          <CircleMarker center={dest} radius={7} pathOptions={{ color: '#7dd3fc', fillColor: '#7dd3fc', fillOpacity: 1, weight: 3 }}>
            <Tooltip direction="top" offset={[0, -6]} permanent>
              {result.destination.name || 'End'}
            </Tooltip>
          </CircleMarker>
        </MapContainer>
      </div>
      <div className="mt-2">
        <LevelLegend />
      </div>
    </div>
  )
}
