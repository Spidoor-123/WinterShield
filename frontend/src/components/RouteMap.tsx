import 'leaflet/dist/leaflet.css'
import { useEffect, useMemo } from 'react'
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { LEVEL_COLOR, levelOf } from '../lib/risk'
import { TILE_ATTR, TILE_CLASS, TILE_URL } from '../lib/tiles'
import type { RouteResult } from '../lib/types'
import { LevelLegend } from './LevelLegend'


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
          <TileLayer url={TILE_URL} attribution={TILE_ATTR} className={TILE_CLASS} maxZoom={19} />
          <FitBounds points={geometry} />
          {/* dark casing under the colored line keeps it readable on any tile */}
          <Polyline positions={geometry} pathOptions={{ color: '#000000', weight: 9, opacity: 0.9 }} />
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
          <CircleMarker center={origin} radius={7} pathOptions={{ color: '#f5f5f7', fillColor: '#000000', fillOpacity: 1, weight: 3 }}>
            <Tooltip direction="top" offset={[0, -6]} permanent>
              {result.origin.name || 'Start'}
            </Tooltip>
          </CircleMarker>
          <CircleMarker center={dest} radius={7} pathOptions={{ color: '#64d2ff', fillColor: '#64d2ff', fillOpacity: 1, weight: 3 }}>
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
