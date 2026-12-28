// Sentinel-2 L2A opens 2017-03-28, so November 2017 is the earliest complete season.
export const EARLIEST_YEAR = 2017
export const MAX_AOI_KM2 = 3000

export const SEASONS = [
  {
    id: 'dry_post_monsoon',
    label: 'Post-monsoon dry (Nov–Feb)',
    shortLabel: 'Nov–Feb',
    endMonth: 2,
    note: 'Default 4-month post-monsoon dry season minimizing phenology drift.',
  },
  {
    id: 'winter_peak',
    label: 'Winter peak dry (Jan–Feb)',
    shortLabel: 'Jan–Feb',
    endMonth: 2,
    note: 'Peak mid-winter dry contrast from Paper Fig. 6.',
  },
  {
    id: 'dry_extended',
    label: 'Extended dry (Nov–Mar)',
    shortLabel: 'Nov–Mar',
    endMonth: 3,
    note: '5-month window for regions with frequent mid-winter cloud cover.',
  },
  {
    id: 'pre_monsoon',
    label: 'Pre-monsoon dry (Mar–May)',
    shortLabel: 'Mar–May',
    endMonth: 5,
    note: 'Matched pre-monsoon window for arid or monsoon-shifted basins.',
  },
]

export function latestCompleteYear(season = 'dry_post_monsoon', today = new Date()) {
  const def = SEASONS.find((s) => s.id === season) || SEASONS[0]
  // getMonth() is zero-based; e.g. Feb = 1, March = 2 (> endMonth 2 => >= 3 i.e. April for endMonth 3).
  return today.getMonth() >= def.endMonth ? today.getFullYear() - 1 : today.getFullYear() - 2
}

export function yearOptions(season = 'dry_post_monsoon') {
  const latest = latestCompleteYear(season)
  return Array.from({ length: Math.max(1, latest - EARLIEST_YEAR + 1) }, (_, i) => EARLIEST_YEAR + i)
}

export function seasonLabel(year, season = 'dry_post_monsoon') {
  if (season === 'winter_peak') return `Jan–Feb ${year + 1}`
  if (season === 'dry_extended') return `Nov ${year}–Mar ${year + 1}`
  if (season === 'pre_monsoon') return `Mar–May ${year + 1}`
  return `Nov ${year}–Feb ${year + 1}`
}

export function drySeasonLabel(year) {
  return seasonLabel(year, 'dry_post_monsoon')
}

export const PRESETS = [
  {
    id: 'bhoj',
    name: 'Bhoj Wetland, Bhopal',
    region: 'Madhya Pradesh',
    climate: 'Ramsar Wetland · Sub-tropical humid',
    note: 'Upper and Lower Lakes plus the urban belt around them: the Ramsar site and its margin.',
    aoi: {
      type: 'Polygon',
      coordinates: [
        [
          [77.22, 23.18],
          [77.48, 23.18],
          [77.48, 23.32],
          [77.22, 23.32],
          [77.22, 23.18],
        ],
      ],
    },
    bounds: [
      [23.18, 77.22],
      [23.32, 77.48],
    ],
    year1: 2017,
    year2: 2024,
    includeWetland: true,
  },
  {
    id: 'vembanad',
    name: 'Vembanad Lake, Kerala',
    region: 'Kerala',
    climate: 'Tropical monsoon · Coastal wetland',
    note: 'Paper test site 1: urban pockets interspersed with dense paddy and coastal backwaters.',
    aoi: {
      type: 'Polygon',
      coordinates: [[[76.26, 9.52], [76.48, 9.52], [76.48, 9.76], [76.26, 9.76], [76.26, 9.52]]],
    },
    bounds: [
      [9.52, 76.26],
      [9.76, 76.48],
    ],
    year1: 2018,
    year2: 2024,
    includeWetland: true,
  },
  {
    id: 'nainital',
    name: 'Nainital, Uttarakhand',
    region: 'Lesser Himalaya',
    climate: 'High-relief humid (~2000 m)',
    note: 'Paper test site 2: steep forested slopes and Nainital Lake.',
    aoi: {
      type: 'Polygon',
      coordinates: [[[79.40, 29.34], [79.51, 29.34], [79.51, 29.43], [79.40, 29.43], [79.40, 29.34]]],
    },
    bounds: [
      [29.34, 79.40],
      [29.43, 79.51],
    ],
    year1: 2018,
    year2: 2024,
    includeWetland: true,
  },
  {
    id: 'udaipur',
    name: 'Udaipur Lakes, Rajasthan',
    region: 'Rajasthan',
    climate: 'Tropical arid · Rock/soil',
    note: 'Paper validation site: Fateh Sagar & Pichola lakes amidst bright rock and bare soil.',
    aoi: {
      type: 'Polygon',
      coordinates: [[[73.63, 24.53], [73.76, 24.53], [73.76, 24.64], [73.63, 24.64], [73.63, 24.53]]],
    },
    bounds: [
      [24.53, 73.63],
      [24.64, 73.76],
    ],
    year1: 2017,
    year2: 2024,
    includeWetland: true,
  },
  {
    id: 'hyderabad',
    name: 'Hyderabad, Telangana',
    region: 'Deccan Plateau',
    climate: 'Sub-tropical steppe',
    note: 'Paper validation site: Hussainsagar Lake & rapid urban corridor growth.',
    aoi: {
      type: 'Polygon',
      coordinates: [[[78.32, 17.34], [78.55, 17.34], [78.55, 17.50], [78.32, 17.50], [78.32, 17.34]]],
    },
    bounds: [
      [17.34, 78.32],
      [17.50, 78.55],
    ],
    year1: 2017,
    year2: 2024,
    includeWetland: true,
  },
  {
    id: 'bengaluru',
    name: 'Bengaluru, Karnataka',
    region: 'Karnataka',
    climate: 'Sub-tropical steppe',
    note: 'Paper validation site: Bellandur/Varthur wetland margin and fast outer sprawl.',
    aoi: {
      type: 'Polygon',
      coordinates: [[[77.52, 12.88], [77.74, 12.88], [77.74, 13.06], [77.52, 13.06], [77.52, 12.88]]],
    },
    bounds: [
      [12.88, 77.52],
      [13.06, 77.74],
    ],
    year1: 2017,
    year2: 2024,
    includeWetland: true,
  },
  {
    id: 'nashik',
    name: 'Nashik, Maharashtra',
    region: 'Maharashtra',
    climate: 'Sub-tropical humid',
    note: 'Paper validation site: high bare-rock outcrops testing soil elimination.',
    aoi: {
      type: 'Polygon',
      coordinates: [[[73.71, 19.93], [73.88, 19.93], [73.88, 20.06], [73.71, 20.06], [73.71, 19.93]]],
    },
    bounds: [
      [19.93, 73.71],
      [20.06, 73.88],
    ],
    year1: 2017,
    year2: 2024,
    includeWetland: false,
  },
]

export const DEFAULT_PRESET = PRESETS[0]

/**
 * Spherical geodesic polygon area in km^2 (Chamberlain & Duquette formula)
 * so the user sees exact AOI size before calling the backend.
 */
export function estimatePolygonAreaKm2(aoi) {
  const ring = aoi?.coordinates?.[0]
  if (!Array.isArray(ring) || ring.length < 3) return 0
  const R = 6371.0088 // Earth mean radius in km
  const rad = Math.PI / 180
  let total = 0
  for (let i = 0; i < ring.length; i++) {
    const [lon1, lat1] = ring[i]
    const [lon2, lat2] = ring[(i + 1) % ring.length]
    total += (lon2 - lon1) * rad * (2 + Math.sin(lat1 * rad) + Math.sin(lat2 * rad))
  }
  return Math.round((Math.abs(total * R * R) / 2) * 10) / 10
}

export function polygonBounds(aoi) {
  const ring = aoi?.coordinates?.[0]
  if (!Array.isArray(ring) || ring.length === 0) return null
  let minLat = 90
  let maxLat = -90
  let minLon = 180
  let maxLon = -180
  for (const [lon, lat] of ring) {
    if (lat < minLat) minLat = lat
    if (lat > maxLat) maxLat = lat
    if (lon < minLon) minLon = lon
    if (lon > maxLon) maxLon = lon
  }
  return [
    [minLat, minLon],
    [maxLat, maxLon],
  ]
}

export function parseAoiGeoJson(rawText) {
  const parsed = JSON.parse(rawText)
  let geom = parsed
  if (parsed?.type === 'FeatureCollection') {
    geom = parsed.features?.[0]?.geometry
  } else if (parsed?.type === 'Feature') {
    geom = parsed.geometry
  }
  if (geom?.type === 'MultiPolygon' && geom.coordinates?.[0]) {
    geom = { type: 'Polygon', coordinates: geom.coordinates[0] }
  }
  if (geom?.type !== 'Polygon' || !Array.isArray(geom.coordinates?.[0]) || geom.coordinates[0].length < 4) {
    throw new Error('GeoJSON must contain a valid Polygon (or Feature/FeatureCollection with Polygon).')
  }
  return geom
}
