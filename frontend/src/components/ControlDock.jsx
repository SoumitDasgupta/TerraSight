import { useState } from 'react'
import {
  ChevronDown,
  ChevronUp,
  Download,
  FileSpreadsheet,
  FlaskConical,
  Layers,
  MapPin,
  Play,
  RotateCcw,
  Sliders,
  Trash2,
  TrendingUp,
  Upload,
} from 'lucide-react'
import { BASEMAPS, RESULT_LAYERS, SWATCHES } from '../layers'
import {
  MAX_AOI_KM2,
  PRESETS,
  SEASONS,
  estimatePolygonAreaKm2,
  parseAoiGeoJson,
  seasonLabel,
  yearOptions,
} from '../presets'

const SAMPLE_CLASSES = [
  { id: 'built_up', label: 'Built-up', color: '#00e5ff' },
  { id: 'bare_soil', label: 'Bare soil', color: '#f59e0b' },
  { id: 'vegetation', label: 'Vegetation', color: '#22c55e' },
  { id: 'water', label: 'Water', color: '#1d7fe0' },
]

export default function ControlDock({
  activeTab,
  onTabChange,
  aoi,
  activeSiteId,
  year1,
  year2,
  season,
  cloudThreshold,
  cloudMaskMode,
  includeWetland,
  includeIndexComparison,
  includeSpectralLayers,
  kMin,
  kMax,
  confidenceMargin,
  minPixels,
  normalizePeriods,
  loading,
  tsLoading,
  accLoading,
  result,
  visibleLayers,
  layerOpacities,
  basemapId,
  exporting,
  exportStatus,
  sampleClass,
  samplePoints,
  onYearChange,
  onSeasonChange,
  onCloudThresholdChange,
  onCloudMaskModeChange,
  onIncludeWetlandChange,
  onIncludeIndexComparisonChange,
  onIncludeSpectralLayersChange,
  onAdvancedParamChange,
  onResetDefaults,
  onLoadPreset,
  onImportGeoJson,
  onRun,
  onRunTimeseries,
  onToggleLayer,
  onOpacityChange,
  onApplyLayerPreset,
  onBasemapChange,
  onExportFormat,
  onSampleClassChange,
  onLoadBhopalSamples,
  onClearSamples,
  onRemoveSample,
  onRunAccuracy,
  onEnterSampleMode,
}) {
  const [advancedOpen, setAdvancedOpen] = useState(false)
  const [geojsonOpen, setGeojsonOpen] = useState(false)
  const [geojsonText, setGeojsonText] = useState('')
  const [geojsonErr, setGeojsonErr] = useState('')

  const years = yearOptions(season)
  const aoiKm2 = estimatePolygonAreaKm2(aoi)
  const overCap = aoiKm2 > MAX_AOI_KM2
  const canRun = Boolean(aoi) && !loading && !overCap && year1 < year2

  const handleParseGeoJson = () => {
    setGeojsonErr('')
    try {
      const geom = parseAoiGeoJson(geojsonText)
      onImportGeoJson(geom)
      setGeojsonOpen(false)
      setGeojsonText('')
    } catch (err) {
      setGeojsonErr(err.message)
    }
  }

  const availableKeys = result?.tiles ? Object.keys(result.tiles) : []
  const layers = RESULT_LAYERS.filter(({ key }) => availableKeys.includes(key))

  return (
    <aside className="dock">
      <div className="dock-tabs" role="tablist" aria-label="Control sections">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'setup'}
          className={`dock-tab ${activeTab === 'setup' ? 'dock-tab--active' : ''}`}
          onClick={() => onTabChange('setup')}
        >
          <Sliders size={13} />
          <span>Configure</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'layers'}
          className={`dock-tab ${activeTab === 'layers' ? 'dock-tab--active' : ''}`}
          onClick={() => onTabChange('layers')}
        >
          <Layers size={13} />
          <span>Layers</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'validate'}
          className={`dock-tab ${activeTab === 'validate' ? 'dock-tab--active' : ''}`}
          onClick={() => onTabChange('validate')}
        >
          <FlaskConical size={13} />
          <span>Calibrate</span>
        </button>
      </div>

      <div className="dock-body">
        {activeTab === 'setup' && (
          <>
            <section className="panel">
              <div className="panel-head-row">
                <h2 className="panel-title">Study Area (AOI)</h2>
                <button
                  type="button"
                  className="ghost-mini-btn"
                  onClick={() => setGeojsonOpen((v) => !v)}
                >
                  <Upload size={11} />
                  <span>GeoJSON</span>
                </button>
              </div>

              <label className="field">
                <select
                  value={activeSiteId || 'custom'}
                  onChange={(e) => {
                    const found = PRESETS.find((p) => p.id === e.target.value)
                    if (found) onLoadPreset(found)
                  }}
                  disabled={loading}
                  aria-label="Select curated study site"
                >
                  {PRESETS.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.region})
                    </option>
                  ))}
                  {!activeSiteId && <option value="custom">Custom drawn polygon</option>}
                </select>
              </label>

              {geojsonOpen && (
                <div className="geojson-box">
                  <textarea
                    rows={3}
                    value={geojsonText}
                    onChange={(e) => setGeojsonText(e.target.value)}
                    placeholder='Paste GeoJSON Polygon / Feature {"type":"Polygon","coordinates":[...]}'
                  />
                  {geojsonErr && <p className="inline-err">{geojsonErr}</p>}
                  <div className="geojson-actions">
                    <button type="button" className="preset-button" onClick={handleParseGeoJson}>
                      Apply Polygon
                    </button>
                  </div>
                </div>
              )}

              <div className="aoi-meter-wrap">
                <div className="aoi-meter-meta">
                  <span className={aoi ? 'aoi-status aoi-status--set' : 'aoi-status'}>
                    {aoi ? 'Polygon ready' : 'Draw square/polygon on map'}
                  </span>
                  <span className={`num ${overCap ? 'text-danger' : ''}`}>
                    {aoi ? `${aoiKm2.toLocaleString()} / ${MAX_AOI_KM2.toLocaleString()} km²` : '0 km²'}
                  </span>
                </div>
                <div className="aoi-meter-bar">
                  <div
                    className={`aoi-meter-fill ${overCap ? 'aoi-meter-fill--over' : ''}`}
                    style={{ width: `${Math.min(100, (aoiKm2 / MAX_AOI_KM2) * 100)}%` }}
                  />
                </div>
                {overCap && (
                  <p className="inline-err">
                    Exceeds {MAX_AOI_KM2.toLocaleString()} km² synchronous budget. Draw a smaller AOI.
                  </p>
                )}
              </div>
            </section>

            <section className="panel">
              <h2 className="panel-title">Temporal Windows</h2>
              <div className="year-row">
                <label className="field field--before">
                  <span className="field-label">Before</span>
                  <select
                    value={year1}
                    onChange={(e) => onYearChange('year1', Number(e.target.value))}
                  >
                    {years
                      .filter((y) => y < year2)
                      .map((y) => (
                        <option key={y} value={y}>
                          {y}
                        </option>
                      ))}
                  </select>
                </label>

                <span className="year-arrow" aria-hidden="true">
                  →
                </span>

                <label className="field field--after">
                  <span className="field-label">After</span>
                  <select
                    value={year2}
                    onChange={(e) => onYearChange('year2', Number(e.target.value))}
                  >
                    {years
                      .filter((y) => y > year1)
                      .map((y) => (
                        <option key={y} value={y}>
                          {y}
                        </option>
                      ))}
                  </select>
                </label>
              </div>

              <label className="field mt-10">
                <span className="field-label">Matched Season Window</span>
                <select value={season} onChange={(e) => onSeasonChange(e.target.value)}>
                  {SEASONS.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </label>

              <p className="season-note">
                {seasonLabel(year1, season)} vs {seasonLabel(year2, season)}
              </p>
            </section>

            <section className="panel">
              <h2 className="panel-title">Pipeline &amp; Modules</h2>

              <label className="field">
                <span className="field-label">
                  Scene cloud limit <span className="slider-value">{cloudThreshold}%</span>
                </span>
                <input
                  type="range"
                  min="5"
                  max="90"
                  step="5"
                  value={cloudThreshold}
                  onChange={(e) => onCloudThresholdChange(Number(e.target.value))}
                />
              </label>

              <label className="field mt-10">
                <span className="field-label">Cloud Mask Engine</span>
                <select
                  value={cloudMaskMode}
                  onChange={(e) => onCloudMaskModeChange(e.target.value)}
                >
                  <option value="scl">SCL (Sen2Cor · Benchmark Default)</option>
                  <option value="cloud_score_plus">Cloud Score+ (Preserves Bright Roofs)</option>
                  <option value="hybrid">Hybrid (Cloud Score+ + SCL Shadow/Snow)</option>
                </select>
              </label>

              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={includeWetland}
                  onChange={(e) => onIncludeWetlandChange(e.target.checked)}
                />
                <span>Wetland distance-ring gradient (MNDWI)</span>
              </label>

              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={includeIndexComparison}
                  onChange={(e) => onIncludeIndexComparisonChange(e.target.checked)}
                />
                <span>Benchmark vs NDBI, NBI &amp; BAEI</span>
              </label>

              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={includeSpectralLayers}
                  onChange={(e) => onIncludeSpectralLayersChange(e.target.checked)}
                />
                <span>Include continuous AMCBI &amp; k-ratio layers</span>
              </label>

              <button
                type="button"
                className="accordion-toggle"
                onClick={() => setAdvancedOpen((v) => !v)}
              >
                <span>Scientific Calibration (k, Margin, MMU, PIF)</span>
                {advancedOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
              </button>

              {advancedOpen && (
                <div className="advanced-box">
                  <div className="param-grid">
                    <label className="field">
                      <span className="field-label">
                        k_min <span className="slider-value">{kMin.toFixed(2)}</span>
                      </span>
                      <input
                        type="range"
                        min="0.25"
                        max="0.70"
                        step="0.01"
                        value={kMin}
                        onChange={(e) => onAdvancedParamChange('kMin', Number(e.target.value))}
                      />
                    </label>
                    <label className="field">
                      <span className="field-label">
                        k_max <span className="slider-value">{kMax.toFixed(2)}</span>
                      </span>
                      <input
                        type="range"
                        min="0.80"
                        max="1.20"
                        step="0.02"
                        value={kMax}
                        onChange={(e) => onAdvancedParamChange('kMax', Number(e.target.value))}
                      />
                    </label>
                    <label className="field">
                      <span className="field-label">
                        Hysteresis <span className="slider-value">±{confidenceMargin.toFixed(2)}</span>
                      </span>
                      <input
                        type="range"
                        min="0"
                        max="0.06"
                        step="0.005"
                        value={confidenceMargin}
                        onChange={(e) =>
                          onAdvancedParamChange('confidenceMargin', Number(e.target.value))
                        }
                      />
                    </label>
                    <label className="field">
                      <span className="field-label">
                        MMU <span className="slider-value">{minPixels} px</span>
                      </span>
                      <input
                        type="range"
                        min="1"
                        max="25"
                        step="1"
                        value={minPixels}
                        onChange={(e) => onAdvancedParamChange('minPixels', Number(e.target.value))}
                      />
                    </label>
                  </div>

                  <label className="checkbox">
                    <input
                      type="checkbox"
                      checked={normalizePeriods}
                      onChange={(e) => onAdvancedParamChange('normalizePeriods', e.target.checked)}
                    />
                    <span>PIF radiometric normalisation (recommended)</span>
                  </label>

                  <button type="button" className="ghost-mini-btn mt-10" onClick={onResetDefaults}>
                    <RotateCcw size={11} />
                    <span>Restore L2A calibrated defaults</span>
                  </button>
                </div>
              )}

              <div className="cta-stack">
                <button type="button" className="run-button" onClick={onRun} disabled={!canRun}>
                  <Play size={14} />
                  <span>{loading ? 'Analysing imagery…' : 'Run Change Analysis'}</span>
                </button>

                <button
                  type="button"
                  className="preset-button"
                  onClick={onRunTimeseries}
                  disabled={!aoi || tsLoading || loading || overCap}
                  title="Compute year-by-year built-up trajectory across all completed seasons"
                >
                  <TrendingUp size={13} />
                  <span>
                    {tsLoading
                      ? 'Computing trajectory…'
                      : `Multi-Year Trajectory (${year1}–${year2})`}
                  </span>
                </button>
              </div>
            </section>
          </>
        )}

        {activeTab === 'layers' && (
          <>
            <section className="panel">
              <h2 className="panel-title">Basemap Canvas</h2>
              <div className="basemap-grid">
                {BASEMAPS.map((bm) => (
                  <button
                    key={bm.id}
                    type="button"
                    className={`basemap-chip ${basemapId === bm.id ? 'basemap-chip--active' : ''}`}
                    onClick={() => onBasemapChange(bm.id)}
                  >
                    {bm.short}
                  </button>
                ))}
              </div>
            </section>

            <section className="panel">
              <div className="panel-head-row">
                <h2 className="panel-title">Raster Overlays</h2>
                {layers.length > 0 && (
                  <div className="layer-preset-pills">
                    <button
                      type="button"
                      className="ghost-mini-btn"
                      onClick={() => onApplyLayerPreset('change')}
                    >
                      Change
                    </button>
                    <button
                      type="button"
                      className="ghost-mini-btn"
                      onClick={() => onApplyLayerPreset('footprint')}
                    >
                      Footprint
                    </button>
                    <button
                      type="button"
                      className="ghost-mini-btn"
                      onClick={() => onApplyLayerPreset('rgb')}
                    >
                      RGB
                    </button>
                  </div>
                )}
              </div>

              {layers.length === 0 ? (
                <p className="hint">
                  Run a live Earth Engine analysis to render interactive raster tile layers, or use
                  Swipe Compare mode.
                </p>
              ) : (
                <ul className="layer-list">
                  {layers.map(({ key, label, period }) => {
                    const year = period && result?.periods?.[period]?.year
                    const displayLabel = year
                      ? key.endsWith('_rgb')
                        ? `Satellite photo, ${year}`
                        : key.startsWith('water')
                          ? `Open water, ${year}`
                          : `Built-up (AMCBI), ${year}`
                      : label
                    const opacity = Math.round((layerOpacities?.[key] ?? 1) * 100)
                    return (
                      <li key={key} className="layer-card">
                        <label className="layer-item">
                          <input
                            type="checkbox"
                            checked={Boolean(visibleLayers[key])}
                            onChange={() => onToggleLayer(key)}
                          />
                          <span className="swatch" style={{ background: SWATCHES[key] }} />
                          <span className="layer-name">{displayLabel}</span>
                          <span className="layer-op-val num">{opacity}%</span>
                        </label>
                        {visibleLayers[key] && (
                          <input
                            type="range"
                            min="10"
                            max="100"
                            step="5"
                            value={opacity}
                            aria-label={`${displayLabel} opacity`}
                            onChange={(e) => onOpacityChange(key, Number(e.target.value) / 100)}
                            className="opacity-slider"
                          />
                        )}
                      </li>
                    )
                  })}
                </ul>
              )}
            </section>

            <section className="panel">
              <h2 className="panel-title">Export Studio</h2>
              {!result ? (
                <p className="hint">Run an analysis or load the Paper Benchmark to export data.</p>
              ) : (
                <div className="export-grid">
                  <button
                    type="button"
                    className="export-card-btn"
                    disabled={!result.analysis_id}
                    onClick={() => onExportFormat('csv')}
                    title="Download structured CSV metrics & wetland rings"
                  >
                    <FileSpreadsheet size={15} />
                    <div>
                      <strong>CSV Report</strong>
                      <span>Stats &amp; rings</span>
                    </div>
                  </button>

                  <button
                    type="button"
                    className="export-card-btn"
                    disabled={exporting || (!result.analysis_id && !Object.keys(result.export_urls || {}).length)}
                    onClick={() => onExportFormat('shapefile')}
                  >
                    <Download size={15} />
                    <div>
                      <strong>Shapefile (.shp)</strong>
                      <span>QGIS / ArcGIS ZIP</span>
                    </div>
                  </button>

                  <button
                    type="button"
                    className="export-card-btn"
                    disabled={exporting || !result.analysis_id}
                    onClick={() => onExportFormat('geojson')}
                  >
                    <Download size={15} />
                    <div>
                      <strong>GeoJSON</strong>
                      <span>Web vector polygons</span>
                    </div>
                  </button>

                  <button
                    type="button"
                    className="export-card-btn"
                    disabled={exporting || !result.analysis_id}
                    onClick={() => onExportFormat('geotiff')}
                  >
                    <Download size={15} />
                    <div>
                      <strong>GeoTIFF Stack</strong>
                      <span>10–30m raster bands</span>
                    </div>
                  </button>
                </div>
              )}
              {exporting && (
                <p className="season-note">{exportStatus || 'Preparing Earth Engine export…'}</p>
              )}
            </section>
          </>
        )}

        {activeTab === 'validate' && (
          <section className="panel">
            <h2 className="panel-title">Accuracy &amp; k Calibration</h2>
            <p className="hint">
              Drop ground-truth points on the map (or load validated Bhopal points) to compute
              SDI, Jeffries–Matusita, F1, Pontius Disagreement, and region-calibrated <code>k_min</code>.
            </p>

            <div className="class-picker">
              {SAMPLE_CLASSES.map((cls) => (
                <button
                  key={cls.id}
                  type="button"
                  className={`class-chip ${sampleClass === cls.id ? 'class-chip--active' : ''}`}
                  onClick={() => {
                    onSampleClassChange(cls.id)
                    onEnterSampleMode()
                  }}
                >
                  <span className="swatch" style={{ background: cls.color }} />
                  <span>{cls.label}</span>
                </button>
              ))}
            </div>

            <div className="sample-toolbar">
              <button type="button" className="preset-button" onClick={onLoadBhopalSamples}>
                <MapPin size={13} />
                <span>Load Bhopal Ref (16 pts)</span>
              </button>
              <button
                type="button"
                className="ghost-mini-btn"
                onClick={onClearSamples}
                disabled={samplePoints.length === 0}
              >
                <Trash2 size={12} />
                <span>Clear</span>
              </button>
            </div>

            <div className="sample-list">
              {samplePoints.length === 0 ? (
                <p className="hint">No pins yet. Click a class above, then click the map.</p>
              ) : (
                samplePoints.map((pt, i) => (
                  <div key={`${pt.lat}-${pt.lon}-${i}`} className="sample-row">
                    <span
                      className="swatch"
                      style={{
                        background:
                          SAMPLE_CLASSES.find((c) => c.id === pt.label)?.color || '#9e9e9e',
                      }}
                    />
                    <span className="sample-name">{pt.name || `Point ${i + 1}`}</span>
                    <span className="sample-coords num">
                      {pt.lat.toFixed(3)}, {pt.lon.toFixed(3)}
                    </span>
                    <button
                      type="button"
                      className="icon-mini-btn"
                      onClick={() => onRemoveSample(i)}
                      aria-label="Remove sample point"
                    >
                      ×
                    </button>
                  </div>
                ))
              )}
            </div>

            <button
              type="button"
              className="run-button"
              disabled={!aoi || samplePoints.length < 2 || accLoading}
              onClick={onRunAccuracy}
            >
              <FlaskConical size={14} />
              <span>{accLoading ? 'Evaluating samples…' : `Evaluate ${samplePoints.length} Points`}</span>
            </button>
          </section>
        )}
      </div>
    </aside>
  )
}
