import axios from 'axios'

const configuredApiBase = import.meta.env.VITE_API_BASE
const API_BASE = configuredApiBase
  ? (/^https?:\/\//.test(configuredApiBase) ? configuredApiBase : `https://${configuredApiBase}`).replace(/\/$/, '')
  : import.meta.env.DEV
    ? 'http://localhost:8000'
    : ''

const EXPORT_TIMEOUT_MS = 180000

const client = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
})

export async function checkHealth() {
  try {
    if (!API_BASE) return { status: 'offline', earth_engine: 'unavailable' }
    const { data } = await client.get('/health', { timeout: 6000 })
    return data
  } catch {
    return { status: 'offline', earth_engine: 'unavailable' }
  }
}

export async function fetchBenchmarks() {
  try {
    if (!API_BASE) throw new Error('API base unconfigured')
    const { data } = await client.get('/api/benchmarks', { timeout: 8000 })
    return data
  } catch (error) {
    throw new Error(extractMessage(error))
  }
}

function buildChangeBody(params) {
  return {
    aoi: params.aoi,
    year1: params.year1,
    year2: params.year2,
    cloud_threshold: params.cloudThreshold,
    include_wetland: params.includeWetland,
    season: params.season || 'dry_post_monsoon',
    cloud_mask_mode: params.cloudMaskMode || 'scl',
    k_min: params.kMin ?? 0.42,
    k_max: params.kMax ?? 1.0,
    confidence_margin: params.confidenceMargin ?? 0.02,
    min_pixels: params.minPixels ?? 11,
    normalize_periods: params.normalizePeriods ?? true,
    include_index_comparison: params.includeIndexComparison ?? false,
    include_spectral_layers: params.includeSpectralLayers ?? false,
  }
}

export async function runChangeDetection(params) {
  try {
    if (!API_BASE) throw new Error('VITE_API_BASE is not configured for this deployment.')
    const { data } = await client.post('/api/change-detection', buildChangeBody(params))
    return data
  } catch (error) {
    throw new Error(extractMessage(error))
  }
}

/**
 * Stream real-time pipeline stage progress over Server-Sent Events (SSE).
 * Falls back cleanly to standard POST if streaming isn't supported.
 */
export async function runChangeDetectionStream(params, { onProgress, signal } = {}) {
  if (!API_BASE) throw new Error('VITE_API_BASE is not configured for this deployment.')

  const response = await fetch(`${API_BASE}/api/change-detection/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(buildChangeBody(params)),
    signal,
  })

  if (!response.ok) {
    let msg = `Request failed with HTTP ${response.status}`
    try {
      const errData = await response.json()
      if (typeof errData?.detail === 'string') msg = errData.detail
      else if (Array.isArray(errData?.detail)) msg = errData.detail.map((d) => d.msg).join('; ')
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg)
  }

  if (!response.body) {
    return runChangeDetection(params)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finalResult = null

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const chunks = buffer.split('\n\n')
    buffer = chunks.pop() || ''

    for (const chunk of chunks) {
      const lines = chunk.split('\n')
      let eventName = 'message'
      let dataStr = ''
      for (const line of lines) {
        if (line.startsWith('event:')) eventName = line.slice(6).trim()
        else if (line.startsWith('data:')) dataStr += line.slice(5).trim()
      }
      if (!dataStr) continue
      const parsed = JSON.parse(dataStr)
      if (eventName === 'progress') {
        onProgress?.(parsed)
      } else if (eventName === 'result') {
        finalResult = parsed
      } else if (eventName === 'error') {
        throw new Error(parsed.detail || 'Analysis failed on Earth Engine.')
      }
    }
  }

  if (!finalResult) {
    throw new Error('Analysis stream closed before returning a result.')
  }
  return finalResult
}

export async function runTimeseries(params) {
  try {
    if (!API_BASE) throw new Error('VITE_API_BASE is not configured.')
    const { data } = await client.post('/api/timeseries', {
      aoi: params.aoi,
      start_year: params.startYear,
      end_year: params.endYear,
      cloud_threshold: params.cloudThreshold,
      season: params.season || 'dry_post_monsoon',
      cloud_mask_mode: params.cloudMaskMode || 'scl',
      k_min: params.kMin ?? 0.42,
      k_max: params.kMax ?? 1.0,
      normalize_periods: params.normalizePeriods ?? true,
      include_wetland: params.includeWetland ?? true,
    })
    return data
  } catch (error) {
    throw new Error(extractMessage(error))
  }
}

export async function inspectPoint(params) {
  try {
    if (!API_BASE) throw new Error('VITE_API_BASE is not configured.')
    const { data } = await client.post('/api/inspect-point', {
      lon: params.lon,
      lat: params.lat,
      year1: params.year1,
      year2: params.year2,
      aoi: params.aoi || null,
      cloud_threshold: params.cloudThreshold,
      season: params.season || 'dry_post_monsoon',
      cloud_mask_mode: params.cloudMaskMode || 'scl',
      k_min: params.kMin ?? 0.42,
      k_max: params.kMax ?? 1.0,
      confidence_margin: params.confidenceMargin ?? 0.02,
      normalize_periods: params.normalizePeriods ?? true,
    })
    return data
  } catch (error) {
    throw new Error(extractMessage(error))
  }
}

export async function runAccuracyAssessment(params) {
  try {
    if (!API_BASE) throw new Error('VITE_API_BASE is not configured.')
    const { data } = await client.post('/api/accuracy-assessment', {
      aoi: params.aoi,
      year: params.year,
      samples: params.samples || [],
      use_bhopal_reference: params.useBhopalReference || false,
      cloud_threshold: params.cloudThreshold,
      season: params.season || 'dry_post_monsoon',
      cloud_mask_mode: params.cloudMaskMode || 'scl',
      k_min: params.kMin ?? 0.42,
      k_max: params.kMax ?? 1.0,
    })
    return data
  } catch (error) {
    throw new Error(extractMessage(error))
  }
}

export async function downloadExport({ analysisId, exportUrls, format = 'shapefile' }, onStatus) {
  if (!API_BASE) throw new Error('VITE_API_BASE is not configured for this deployment.')

  if (format === 'csv') {
    if (!analysisId) throw new Error('CSV download requires an active live analysis session.')
    window.location.assign(`${API_BASE}/api/export-csv/${analysisId}`)
    return
  }

  const { data: job } = await client.post('/api/export', {
    analysis_id: analysisId || null,
    export_urls: exportUrls && Object.keys(exportUrls).length > 0 ? exportUrls : null,
    format,
  })
  let status = job
  const startedAt = Date.now()
  while (status.status === 'preparing') {
    if (Date.now() - startedAt > EXPORT_TIMEOUT_MS) {
      throw new Error(`The ${format} export timed out. Try a smaller area or run the analysis again.`)
    }
    await new Promise((resolve) => setTimeout(resolve, 1400))
    const { data } = await client.get(`/api/export/${job.job_id}`)
    status = data
    onStatus?.(status.detail || status.status)
  }
  if (status.status === 'error') throw new Error(status.detail)
  window.location.assign(`${API_BASE}${status.download_url}`)
}

export async function downloadShapefile(exportUrls, onStatus, analysisId = null) {
  return downloadExport({ analysisId, exportUrls, format: 'shapefile' }, onStatus)
}

export async function searchLocations(query) {
  if (!query || query.trim().length < 2) return []
  const url = `https://nominatim.openstreetmap.org/search?format=json&limit=5&q=${encodeURIComponent(query.trim())}`
  const resp = await fetch(url, { headers: { Accept: 'application/json' } })
  if (!resp.ok) return []
  const data = await resp.json()
  return data.map((item) => ({
    id: item.place_id,
    name: item.display_name,
    lat: Number(item.lat),
    lon: Number(item.lon),
    bounds: item.boundingbox
      ? [
          [Number(item.boundingbox[0]), Number(item.boundingbox[2])],
          [Number(item.boundingbox[1]), Number(item.boundingbox[3])],
        ]
      : null,
  }))
}

function extractMessage(error) {
  const detail = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg).join('; ')
  }
  if (error.code === 'ERR_NETWORK') {
    return 'Cannot reach the backend. Make sure it is running on ' + API_BASE
  }
  return error.message || 'Something went wrong.'
}
