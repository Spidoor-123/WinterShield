import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { CircleMarker, MapContainer, Popup, Rectangle, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { Link } from 'react-router'
import { aqiBand, LEVEL_COLOR, LEVEL_LABEL, levelOf, PRESET_CITIES } from '../lib/risk'
import type { GridData } from '../lib/types'

const TILE_URL = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
const TILE_ATTR =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'

export type GridLayer = 'fog' | 'aqi'

function FitGrid({ bbox, step }: { bbox: GridData['bbox']; step: number }) {
  const map = useMap()
  useEffect(() => {
    const h = step / 2
    map.fitBounds(
      [
        [bbox.lat_min - h, bbox.lon_min - h],
        [bbox.lat_max + h, bbox.lon_max + h],
      ],
      { padding: [8, 8] },
    )
  }, [map, bbox, step])
  return null
}

function cellStyle(layer: GridLayer, fog: number | null, naqi: number | null) {
  if (layer === 'fog') {
    if (fog === null) return null
    const color = LEVEL_COLOR[levelOf(fog)]
    // Low fog stays faint so the foggy belt stands out.
    return { color, fillColor: color, fillOpacity: fog < 25 ? 0.07 : 0.2 + 0.45 * (fog / 100) }
  }
  if (naqi === null) return null
  const color = aqiBand(naqi).color
  return { color, fillColor: color, fillOpacity: 0.45 }
}

/** North India grid: one 1° × 1° cell per point, colored by fog score or Indian AQI at hour `idx`. */
export function GridMap({ grid, idx, layer }: { grid: GridData; idx: number; layer: GridLayer }) {
  const h = grid.step / 2
  return (
    <div
      className="h-[26rem] overflow-hidden rounded-xl border border-white/10 sm:h-[32rem]"
      role="img"
      aria-label={`Map of North India colored by ${layer === 'fog' ? 'fog risk' : 'air quality index'}`}
    >
      <MapContainer center={[28, 80.5]} zoom={5} scrollWheelZoom={false} className="h-full w-full">
        <TileLayer url={TILE_URL} attribution={TILE_ATTR} subdomains="abcd" maxZoom={12} />
        <FitGrid bbox={grid.bbox} step={grid.step} />
        {grid.points.map((p) => {
          const fog = p.fog[idx] ?? null
          const naqi = p.naqi[idx] ?? null
          const style = cellStyle(layer, fog, naqi)
          if (!style) return null
          return (
            <Rectangle
              key={`${p.lat},${p.lon}`}
              bounds={[
                [p.lat - h, p.lon - h],
                [p.lat + h, p.lon + h],
              ]}
              pathOptions={{ ...style, weight: 0.5, opacity: 0.35 }}
            >
              <Popup>
                <div className="space-y-1 text-sm">
                  <p className="font-semibold">
                    {p.lat.toFixed(1)}°N, {p.lon.toFixed(1)}°E
                  </p>
                  <p>
                    Fog risk: {fog ?? '—'}
                    {fog !== null && ` (${LEVEL_LABEL[levelOf(fog)]})`}
                  </p>
                  <p>
                    AQI (India): {naqi ?? '—'}
                    {naqi !== null && ` (${aqiBand(naqi).label})`}
                  </p>
                  <Link to={`/?lat=${p.lat}&lon=${p.lon}&name=${encodeURIComponent(`${p.lat}°N, ${p.lon}°E`)}`}>
                    Open brief here →
                  </Link>
                </div>
              </Popup>
            </Rectangle>
          )
        })}
        {PRESET_CITIES.map((c) => (
          <CircleMarker
            key={c.name}
            center={[c.lat, c.lon]}
            radius={3}
            interactive={false}
            pathOptions={{ color: '#e6edf7', fillColor: '#e6edf7', fillOpacity: 1, weight: 1 }}
          >
            <Tooltip permanent direction="right" offset={[4, 0]} className="city-label">
              {c.name}
            </Tooltip>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  )
}
