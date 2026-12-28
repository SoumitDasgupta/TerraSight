import axios from 'axios'

const configuredApiBase = import.meta.env.VITE_API_BASE
const API_BASE = configuredApiBase
  ? (/^https?:\/\//.test(configuredApiBase) ? configuredApiBase : `https://${configuredApiBase}`).replace(/\/$/, '')
  : import.meta.env.DEV
    ? 'http://localhost:8000'
    : ''

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
  timeout: 18000,
})

export function getPropertiesCsvUrl() {
  return `${API_BASE}/api/reports/properties/csv`
}

function extractMsg(err) {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => `${(d.loc || []).slice(-1)[0] || 'field'}: ${d.msg}`).join('; ')
  if (err?.code === 'ERR_NETWORK') return `Backend unreachable at ${API_BASE || '(unconfigured)'}.`
  return err?.message || 'Request failed.'
}

export async function listProperties() {
  try {
    const { data } = await api.get('/api/properties')
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function createProperty(payload) {
  try {
    const { data } = await api.post('/api/properties', payload)
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function updateProperty(id, updates) {
  try {
    const { data } = await api.patch(`/api/properties/${encodeURIComponent(id)}`, updates)
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function deleteProperty(id) {
  try {
    const { data } = await api.delete(`/api/properties/${encodeURIComponent(id)}`)
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function loadDemoWorkspace() {
  try {
    const { data } = await api.post('/api/properties/load-demo')
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function listProfiles() {
  try {
    const { data } = await api.get('/api/profiles')
    return data.profiles || []
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function geocodeLocation(query) {
  try {
    const { data } = await api.get('/api/geocode', { params: { q: query } })
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function fetchNearbyPois(lat, lon, radiusM = 2000) {
  try {
    const { data } = await api.get('/api/pois', {
      params: { lat, lon, radius_m: radiusM },
      timeout: 20000,
    })
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function scoreProperty(payload) {
  try {
    const { data } = await api.post('/api/score', payload)
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function compareProperties(payload) {
  try {
    const { data } = await api.post('/api/compare', payload)
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function fetchSourcesRegistry() {
  try {
    const { data } = await api.get('/api/sources')
    return data.sources || []
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}

export async function fetchIntegrationsStatus() {
  try {
    const { data } = await api.get('/api/integrations')
    return data
  } catch (err) {
    throw new Error(extractMsg(err))
  }
}
