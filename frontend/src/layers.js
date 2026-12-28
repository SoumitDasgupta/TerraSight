// Shared basemap & result layer definitions.
// Colors stay 1:1 synchronized with backend/app/services/change_detection.py and App.css.

export const BASEMAPS = [
  {
    id: 'dark_matter',
    name: 'Dark Telemetry',
    short: 'Dark',
    url: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
    attribution: '&copy; OpenStreetMap &copy; CARTO',
    maxZoom: 20,
  },
  {
    id: 'satellite',
    name: 'Esri Satellite',
    short: 'Satellite',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Esri, Maxar, Earthstar Geographics',
    maxZoom: 19,
  },
  {
    id: 'osm',
    name: 'OpenStreetMap',
    short: 'Street',
    url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19,
  },
]

export const SWATCHES = {
  period1_rgb: '#e6a100',
  period2_rgb: '#00b4d8',
  amcbi_continuous: '#06b6d4',
  k_ratio: '#eab308',
  wetland_rings: '#f59e0b',
  water: '#1d7fe0',
  water_p2: '#38bdf8',
  ndbi_p2: '#f97316',
  nbi_p2: '#a855f7',
  baei_p2: '#ec4899',
  period1_amcbi: '#ffc300',
  period2_amcbi: '#00e5ff',
  loss: '#9e9e9e',
  gain: '#ff2d2d',
}

export const RESULT_LAYERS = [
  { key: 'period1_rgb', label: 'Satellite photo, before', period: 'period1', group: 'imagery', zIndex: 150, defaultOpacity: 1 },
  { key: 'period2_rgb', label: 'Satellite photo, after', period: 'period2', group: 'imagery', zIndex: 160, defaultOpacity: 1 },
  { key: 'amcbi_continuous', label: 'AMCBI continuous index', group: 'spectral', zIndex: 175, defaultOpacity: 0.78 },
  { key: 'k_ratio', label: 'Constraint ratio k (Blue/SWIR1)', group: 'spectral', zIndex: 180, defaultOpacity: 0.78 },
  { key: 'wetland_rings', label: 'Shoreline buffer rings', group: 'wetland', zIndex: 195, defaultOpacity: 0.32 },
  { key: 'water', label: 'Open water (Before)', period: 'period1', group: 'wetland', zIndex: 205, defaultOpacity: 0.72 },
  { key: 'water_p2', label: 'Open water (After)', period: 'period2', group: 'wetland', zIndex: 212, defaultOpacity: 0.65 },
  { key: 'ndbi_p2', label: 'NDBI built-up (After)', group: 'benchmark', zIndex: 215, defaultOpacity: 0.55 },
  { key: 'nbi_p2', label: 'NBI built-up (After)', group: 'benchmark', zIndex: 216, defaultOpacity: 0.55 },
  { key: 'baei_p2', label: 'BAEI built-up (After)', group: 'benchmark', zIndex: 217, defaultOpacity: 0.55 },
  { key: 'period1_amcbi', label: 'Built-up, before', period: 'period1', group: 'amcbi', zIndex: 220, defaultOpacity: 0.72 },
  { key: 'period2_amcbi', label: 'Built-up, after', period: 'period2', group: 'amcbi', zIndex: 230, defaultOpacity: 0.72 },
  { key: 'loss', label: 'No longer detected (instability)', group: 'change', zIndex: 240, defaultOpacity: 1 },
  { key: 'gain', label: 'New built-up (gain)', group: 'change', zIndex: 250, defaultOpacity: 1 },
]

export const DEFAULT_VISIBILITY = {
  period1_rgb: false,
  period2_rgb: false,
  amcbi_continuous: false,
  k_ratio: false,
  wetland_rings: false,
  water: true,
  water_p2: false,
  ndbi_p2: false,
  nbi_p2: false,
  baei_p2: false,
  period1_amcbi: false,
  period2_amcbi: false,
  gain: true,
  loss: true,
}

export const DEFAULT_OPACITIES = Object.fromEntries(
  RESULT_LAYERS.map((layer) => [layer.key, layer.defaultOpacity])
)
