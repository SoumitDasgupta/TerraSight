import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, X } from 'lucide-react'
import TopBar from './components/TopBar'
import ControlDock from './components/ControlDock'
import MapView from './components/MapView'
import AnalyticsDrawer from './components/AnalyticsDrawer'
import AnalysisOverlay from './components/AnalysisOverlay'
import EarthLoader from './components/EarthLoader'
import ResearchWorkspace from './components/ResearchWorkspace'
import CompareView from './components/CompareView'
import SourcesView from './components/SourcesView'
import {
  createProperty,
  deleteProperty,
  listProfiles,
  listProperties,
  loadDemoWorkspace,
  updateProperty,
} from './api/propertyClient'
import {
  checkHealth,
  downloadExport,
  fetchBenchmarks,
  inspectPoint,
  runAccuracyAssessment,
  runChangeDetectionStream,
  runTimeseries,
} from './api/client'
import {
  DEFAULT_OPACITIES,
  DEFAULT_VISIBILITY,
} from './layers'
import {
  DEFAULT_PRESET,
  estimatePolygonAreaKm2,
  latestCompleteYear,
  polygonBounds,
} from './presets'
import './App.css'

const DEFAULTS = {
  kMin: 0.42,
  kMax: 1.0,
  confidenceMargin: 0.02,
  minPixels: 11,
  normalizePeriods: true,
}

export default function App() {
  const [workspaceView, setWorkspaceView] = useState('research')
  const [properties, setProperties] = useState([])
  const [profiles, setProfiles] = useState([])
  const [selectedPropertyId, setSelectedPropertyId] = useState(null)

  const [health, setHealth] = useState(null)
  const [benchmarks, setBenchmarks] = useState(null)

  const [activeSiteId, setActiveSiteId] = useState(DEFAULT_PRESET.id)
  const [aoi, setAoi] = useState(DEFAULT_PRESET.aoi)
  const [year1, setYear1] = useState(DEFAULT_PRESET.year1)
  const [year2, setYear2] = useState(DEFAULT_PRESET.year2)
  const [season, setSeason] = useState('dry_post_monsoon')
  const [cloudThreshold, setCloudThreshold] = useState(20)
  const [cloudMaskMode, setCloudMaskMode] = useState('scl')
  const [includeWetland, setIncludeWetland] = useState(true)
  const [includeIndexComparison, setIncludeIndexComparison] = useState(true)
  const [includeSpectralLayers, setIncludeSpectralLayers] = useState(false)

  const [kMin, setKMin] = useState(DEFAULTS.kMin)
  const [kMax, setKMax] = useState(DEFAULTS.kMax)
  const [confidenceMargin, setConfidenceMargin] = useState(DEFAULTS.confidenceMargin)
  const [minPixels, setMinPixels] = useState(DEFAULTS.minPixels)
  const [normalizePeriods, setNormalizePeriods] = useState(DEFAULTS.normalizePeriods)

  const [result, setResult] = useState(null)
  const [history, setHistory] = useState([])
  const [activeHistoryId, setActiveHistoryId] = useState(null)
  const [timeseries, setTimeseries] = useState(null)
  const [probeResult, setProbeResult] = useState(null)
  const [accuracyResult, setAccuracyResult] = useState(null)

  const [basemapId, setBasemapId] = useState('dark_matter')
  const [visibleLayers, setVisibleLayers] = useState(DEFAULT_VISIBILITY)
  const [layerOpacities, setLayerOpacities] = useState(DEFAULT_OPACITIES)
  const [fitBounds, setFitBounds] = useState(DEFAULT_PRESET.bounds)
  const [mapMode, setMapMode] = useState('overlay')

  const [leftDockOpen, setLeftDockOpen] = useState(true)
  const [leftTab, setLeftTab] = useState('setup')
  const [rightDrawerOpen, setRightDrawerOpen] = useState(false)
  const [rightTab, setRightTab] = useState('overview')

  const [loading, setLoading] = useState(false)
  const [progressState, setProgressState] = useState(null)
  const [tsLoading, setTsLoading] = useState(false)
  const [probeLoading, setProbeLoading] = useState(false)
  const [accLoading, setAccLoading] = useState(false)
  const [tilesLoading, setTilesLoading] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [exportStatus, setExportStatus] = useState('')
  const [error, setError] = useState(null)

  const [probePoint, setProbePoint] = useState(null)
  const [sampleClass, setSampleClass] = useState('built_up')
  const [samplePoints, setSamplePoints] = useState([])

  const abortRef = useRef(null)

  useEffect(() => {
    checkHealth().then(setHealth)
    fetchBenchmarks()
      .then(setBenchmarks)
      .catch(() => {})
    listProperties()
      .then((res) => {
        const items = res.properties || []
        setProperties(items)
        if (items.length > 0) setSelectedPropertyId(items[0].id)
      })
      .catch(() => {})
    listProfiles()
      .then(setProfiles)
      .catch(() => {})
  }, [])

  const handleCreateProperty = async (payload) => {
    const created = await createProperty(payload)
    setProperties((prev) => [created, ...prev])
    setSelectedPropertyId(created.id)
  }

  const handleUpdateProperty = async (id, updates) => {
    const updated = await updateProperty(id, updates)
    setProperties((prev) => prev.map((p) => (p.id === id ? updated : p)))
  }

  const handleDeleteProperty = async (id) => {
    await deleteProperty(id)
    setProperties((prev) => {
      const next = prev.filter((p) => p.id !== id)
      if (selectedPropertyId === id) setSelectedPropertyId(next[0]?.id || null)
      return next
    })
  }

  const handleLoadDemo = async () => {
    const res = await loadDemoWorkspace()
    const items = res.properties || []
    setProperties(items)
    if (items.length > 0 && !selectedPropertyId) setSelectedPropertyId(items[0].id)
  }

  const handleAoiChange = useCallback((geometry) => {
    setAoi(geometry)
    setActiveSiteId(null)
    setError(null)
  }, [])

  const handleLoadPreset = (preset) => {
    setActiveSiteId(preset.id)
    setAoi(preset.aoi)
    setYear1(preset.year1)
    setYear2(preset.year2)
    setIncludeWetland(preset.includeWetland ?? true)
    setFitBounds([...preset.bounds])
    setError(null)
  }

  const handleFlyToLocation = (loc) => {
    if (loc.bounds) {
      setFitBounds(loc.bounds)
    } else {
      const pad = 0.06
      setFitBounds([
        [loc.lat - pad, loc.lon - pad],
        [loc.lat + pad, loc.lon + pad],
      ])
    }
  }

  const handleImportGeoJson = (geom) => {
    setAoi(geom)
    setActiveSiteId(null)
    const bounds = polygonBounds(geom)
    if (bounds) setFitBounds(bounds)
    setError(null)
  }

  const handleSeasonChange = (nextSeason) => {
    setSeason(nextSeason)
    const maxY = latestCompleteYear(nextSeason)
    if (year2 > maxY) setYear2(maxY)
    if (year1 >= maxY) setYear1(Math.max(2017, maxY - 1))
  }

  const handleAdvancedParamChange = (key, val) => {
    if (key === 'kMin') setKMin(val)
    else if (key === 'kMax') setKMax(val)
    else if (key === 'confidenceMargin') setConfidenceMargin(val)
    else if (key === 'minPixels') setMinPixels(val)
    else if (key === 'normalizePeriods') setNormalizePeriods(val)
  }

  const handleResetDefaults = () => {
    setKMin(DEFAULTS.kMin)
    setKMax(DEFAULTS.kMax)
    setConfidenceMargin(DEFAULTS.confidenceMargin)
    setMinPixels(DEFAULTS.minPixels)
    setNormalizePeriods(DEFAULTS.normalizePeriods)
  }

  const pushHistory = (entryResult, label) => {
    const id = entryResult.analysis_id || `ref-${Date.now()}`
    const item = { id, label, data: entryResult }
    setHistory((prev) => [item, ...prev.filter((h) => h.id !== id)].slice(0, 6))
    setActiveHistoryId(id)
  }

  const handleRun = async () => {
    if (abortRef.current) abortRef.current.abort()
    const controller = new AbortController()
    abortRef.current = controller

    setLoading(true)
    setError(null)
    setProgressState({ stage: 'validate_aoi', message: 'Initializing Earth Engine request…', progress: 5 })

    try {
      const data = await runChangeDetectionStream(
        {
          aoi,
          year1,
          year2,
          cloudThreshold,
          includeWetland,
          season,
          cloudMaskMode,
          kMin,
          kMax,
          confidenceMargin,
          minPixels,
          normalizePeriods,
          includeIndexComparison,
          includeSpectralLayers,
        },
        {
          signal: controller.signal,
          onProgress: (ev) => setProgressState(ev),
        }
      )
      setResult(data)
      setVisibleLayers(DEFAULT_VISIBILITY)
      setRightDrawerOpen(true)
      setRightTab('overview')
      const siteTag = activeSiteId ? activeSiteId.toUpperCase() : 'AOI'
      pushHistory(data, `${siteTag} ${year1}→${year2}`)
    } catch (err) {
      if (err.name !== 'AbortError') {
        setError(err.message)
      }
    } finally {
      setLoading(false)
      setProgressState(null)
    }
  }

  const handleCancelRun = () => {
    if (abortRef.current) abortRef.current.abort()
    setLoading(false)
    setProgressState(null)
  }

  const handleLoadBenchmarkPreview = async () => {
    setError(null)
    let benchData = benchmarks
    if (!benchData) {
      try {
        benchData = await fetchBenchmarks()
        setBenchmarks(benchData)
      } catch (err) {
        setError(err.message)
        return
      }
    }
    const bhoj = benchData?.bhoj_benchmark
    if (!bhoj) return
    handleLoadPreset(DEFAULT_PRESET)
    setResult(bhoj)
    setRightDrawerOpen(true)
    setRightTab('overview')
    pushHistory(bhoj, 'Bhoj Ref 17→24')
  }

  const handleRunTimeseries = async () => {
    setTsLoading(true)
    setError(null)
    setRightDrawerOpen(true)
    setRightTab('trajectory')
    try {
      const data = await runTimeseries({
        aoi,
        startYear: year1,
        endYear: year2,
        cloudThreshold,
        season,
        cloudMaskMode,
        kMin,
        kMax,
        normalizePeriods,
        includeWetland,
      })
      setTimeseries(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setTsLoading(false)
    }
  }

  const handleMapClick = async ({ lat, lon }) => {
    if (mapMode === 'sample') {
      setSamplePoints((prev) => [
        ...prev,
        { lon: Number(lon.toFixed(5)), lat: Number(lat.toFixed(5)), label: sampleClass },
      ])
      setLeftDockOpen(true)
      setLeftTab('validate')
      return
    }

    if (mapMode === 'probe') {
      setProbePoint({ lat, lon })
      setProbeLoading(true)
      setRightDrawerOpen(true)
      setRightTab('probe')
      setError(null)
      try {
        const data = await inspectPoint({
          lon,
          lat,
          year1,
          year2,
          aoi,
          cloudThreshold,
          season,
          cloudMaskMode,
          kMin,
          kMax,
          confidenceMargin,
          normalizePeriods,
        })
        setProbeResult(data)
      } catch (err) {
        setError(err.message)
      } finally {
        setProbeLoading(false)
      }
    }
  }

  const handleRunAccuracy = async () => {
    if (!aoi || samplePoints.length < 2) return
    setAccLoading(true)
    setError(null)
    setRightDrawerOpen(true)
    setRightTab('probe')
    try {
      const data = await runAccuracyAssessment({
        aoi,
        year: year2,
        samples: samplePoints,
        cloudThreshold,
        season,
        cloudMaskMode,
        kMin,
        kMax,
      })
      setAccuracyResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setAccLoading(false)
    }
  }

  const handleLoadBhopalSamples = () => {
    if (benchmarks?.bhopal_reference_samples) {
      setSamplePoints(benchmarks.bhopal_reference_samples)
      handleLoadPreset(DEFAULT_PRESET)
    }
  }

  const handleExportFormat = async (format) => {
    if (!result) return
    setExporting(true)
    setExportStatus(`Preparing ${format.toUpperCase()}…`)
    setError(null)
    try {
      await downloadExport(
        { analysisId: result.analysis_id, exportUrls: result.export_urls, format },
        setExportStatus
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setExporting(false)
      setExportStatus('')
    }
  }

  const handleApplyLayerPreset = (preset) => {
    if (preset === 'change') {
      setVisibleLayers({ ...DEFAULT_VISIBILITY, gain: true, loss: true, water: true })
    } else if (preset === 'footprint') {
      setVisibleLayers({
        ...DEFAULT_VISIBILITY,
        gain: false,
        loss: false,
        period1_amcbi: true,
        period2_amcbi: true,
        water: true,
      })
    } else if (preset === 'rgb') {
      setVisibleLayers({
        ...DEFAULT_VISIBILITY,
        period2_rgb: true,
        gain: true,
        loss: false,
        water: false,
      })
    }
  }

  const activeSiteName =
    activeSiteId === 'bhoj'
      ? 'Bhoj Wetland'
      : activeSiteId
        ? activeSiteId.charAt(0).toUpperCase() + activeSiteId.slice(1)
        : null
  const aoiKm2 = estimatePolygonAreaKm2(aoi)
  const hasTiles = Boolean(result?.tiles && Object.keys(result.tiles).length > 0)

  return (
    <div className="workbench">
      <TopBar
        workspaceView={workspaceView}
        onWorkspaceViewChange={setWorkspaceView}
        health={health}
        mapMode={mapMode}
        onMapModeChange={setMapMode}
        hasTiles={hasTiles}
        leftDockOpen={leftDockOpen}
        onToggleLeftDock={() => setLeftDockOpen((v) => !v)}
        rightDrawerOpen={rightDrawerOpen}
        onToggleRightDrawer={() => setRightDrawerOpen((v) => !v)}
        hasResult={Boolean(result || benchmarks || timeseries || probeResult || accuracyResult)}
        onSelectSite={handleLoadPreset}
        onFlyToLocation={handleFlyToLocation}
        onLoadBenchmarkPreview={handleLoadBenchmarkPreview}
        activeSiteName={activeSiteName}
      />

      {workspaceView === 'research' && (
        <ResearchWorkspace
          properties={properties}
          profiles={profiles}
          selectedId={selectedPropertyId}
          onSelectProperty={setSelectedPropertyId}
          onCreateProperty={handleCreateProperty}
          onUpdateProperty={handleUpdateProperty}
          onDeleteProperty={handleDeleteProperty}
          onLoadDemo={handleLoadDemo}
          onOpenCompare={() => setWorkspaceView('compare')}
          onOpenGisLab={() => setWorkspaceView('gis')}
        />
      )}

      {workspaceView === 'compare' && (
        <CompareView properties={properties} profiles={profiles} />
      )}

      {workspaceView === 'sources' && <SourcesView />}

      {workspaceView === 'gis' && (
      <div className="workspace">
        {leftDockOpen && (
          <ControlDock
            activeTab={leftTab}
            onTabChange={setLeftTab}
            aoi={aoi}
            activeSiteId={activeSiteId}
            year1={year1}
            year2={year2}
            season={season}
            cloudThreshold={cloudThreshold}
            cloudMaskMode={cloudMaskMode}
            includeWetland={includeWetland}
            includeIndexComparison={includeIndexComparison}
            includeSpectralLayers={includeSpectralLayers}
            kMin={kMin}
            kMax={kMax}
            confidenceMargin={confidenceMargin}
            minPixels={minPixels}
            normalizePeriods={normalizePeriods}
            loading={loading}
            tsLoading={tsLoading}
            accLoading={accLoading}
            result={result}
            visibleLayers={visibleLayers}
            layerOpacities={layerOpacities}
            basemapId={basemapId}
            exporting={exporting}
            exportStatus={exportStatus}
            sampleClass={sampleClass}
            samplePoints={samplePoints}
            onYearChange={(which, val) => (which === 'year1' ? setYear1(val) : setYear2(val))}
            onSeasonChange={handleSeasonChange}
            onCloudThresholdChange={setCloudThreshold}
            onCloudMaskModeChange={setCloudMaskMode}
            onIncludeWetlandChange={setIncludeWetland}
            onIncludeIndexComparisonChange={setIncludeIndexComparison}
            onIncludeSpectralLayersChange={setIncludeSpectralLayers}
            onAdvancedParamChange={handleAdvancedParamChange}
            onResetDefaults={handleResetDefaults}
            onLoadPreset={handleLoadPreset}
            onImportGeoJson={handleImportGeoJson}
            onRun={handleRun}
            onRunTimeseries={handleRunTimeseries}
            onToggleLayer={(key) =>
              setVisibleLayers((prev) => ({ ...prev, [key]: !prev[key] }))
            }
            onOpacityChange={(key, val) =>
              setLayerOpacities((prev) => ({ ...prev, [key]: val }))
            }
            onApplyLayerPreset={handleApplyLayerPreset}
            onBasemapChange={setBasemapId}
            onExportFormat={handleExportFormat}
            onSampleClassChange={setSampleClass}
            onLoadBhopalSamples={handleLoadBhopalSamples}
            onClearSamples={() => setSamplePoints([])}
            onRemoveSample={(idx) =>
              setSamplePoints((prev) => prev.filter((_, i) => i !== idx))
            }
            onRunAccuracy={handleRunAccuracy}
            onEnterSampleMode={() => setMapMode('sample')}
          />
        )}

        <main className="map-area">
          <MapView
            aoi={aoi}
            aoiKm2={aoiKm2}
            onAoiChange={handleAoiChange}
            tiles={result?.tiles}
            periods={result?.periods}
            visibleLayers={visibleLayers}
            layerOpacities={layerOpacities}
            basemapId={basemapId}
            fitBounds={fitBounds}
            mapMode={mapMode}
            probePoint={probePoint}
            samplePoints={samplePoints}
            onMapClick={handleMapClick}
            onTilesLoadingChange={setTilesLoading}
          />

          {error && (
            <div className="floating-alert" role="alert">
              <AlertTriangle size={15} />
              <span>{error}</span>
              <button
                type="button"
                className="icon-mini-btn"
                onClick={() => setError(null)}
                aria-label="Dismiss error"
              >
                <X size={14} />
              </button>
            </div>
          )}

          {!aoi && !loading && (
            <div className="map-empty">
              <strong>Draw an area</strong>
              <span>using the rectangle or polygon tool, or pick a site in Configure.</span>
            </div>
          )}

          {tilesLoading && !loading && (
            <div className="tile-status" role="status">
              <EarthLoader size={20} />
              <span>Streaming tiles</span>
            </div>
          )}

          {loading && (
            <AnalysisOverlay
              includeWetland={includeWetland}
              progressState={progressState}
              onCancel={handleCancelRun}
            />
          )}
        </main>

        {rightDrawerOpen && (
          <AnalyticsDrawer
            activeTab={rightTab}
            onTabChange={setRightTab}
            result={result}
            history={history}
            activeHistoryId={activeHistoryId}
            onSelectHistory={(item) => {
              setResult(item.data)
              setActiveHistoryId(item.id)
            }}
            paperBenchmark={benchmarks?.bhoj_benchmark?.paper_benchmark}
            timeseries={timeseries}
            tsLoading={tsLoading}
            onRunTimeseries={handleRunTimeseries}
            probeResult={probeResult}
            probeLoading={probeLoading}
            accuracyResult={accuracyResult}
            hasAoi={Boolean(aoi)}
            kMin={kMin}
            onEnterProbeMode={() => setMapMode('probe')}
            onApplySuggestedKMin={(suggested) => {
              setKMin(suggested)
              setLeftDockOpen(true)
              setLeftTab('setup')
            }}
            onClose={() => setRightDrawerOpen(false)}
          />
        )}
      </div>
      )}
    </div>
  )
}
