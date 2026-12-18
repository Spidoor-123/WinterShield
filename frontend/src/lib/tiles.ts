// Basemap for every map. OpenStreetMap's standard tiles need no API key (CARTO's free basemap
// now does); the `dark-tiles` class darkens only the tile layer with a CSS filter, so the
// risk colors drawn on top stay true. OSM's tile policy allows light use with attribution.
export const TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
export const TILE_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
export const TILE_CLASS = 'dark-tiles'
