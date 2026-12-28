import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Circle,
  CircleMarker,
  MapContainer,
  ScaleControl,
  TileLayer,
  Tooltip,
  useMap,
} from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import {
  AlertTriangle,
  Bookmark,
  BookmarkCheck,
  Download,
  Edit3,
  ExternalLink,
  Layers,
  MapPin,
  Plus,
  Printer,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react'
import EvidenceBadge from './EvidenceBadge'
import PropertyFormModal from './PropertyFormModal'
import {
  fetchNearbyPois,
  geocodeLocation,
  getPropertiesCsvUrl,
  scoreProperty,
} from '../api/propertyClient'

const POI_META = {
  school: { label: 'Schools', color: '#38bdf8' },
  hospital: { label: 'Healthcare', color: '#f87171' },
  transit: { label: 'Transit', color: '#a78bfa' },
  shop: { label: 'Shops', color: '#fbbf24' },
  park: { label: 'Parks', color: '#34d399' },
  road: { label: 'Major Roads', color: '#94a3b8' },
}

const BHOJ_ZONES = [
  { band: '0–500 m', growth: '−2.0%', base: '3.71 km²', note: 'Shoreline belt — highest statutory/FTL scrutiny' },
  { band: '500–1000 m', growth: '+7.0%', base: '5.24 km²', note: 'Buffer belt — verify wetland rules & drainage' },
  { band: '1000–2000 m', growth: '+11.6%', base: '11.44 km²', note: 'Transition belt — moderate regional expansion' },
  { band: '>2000 m', growth: '+17.4%', base: '34.43 km²', note: 'Outer urban belt — fastest modeled growth' },
]

function MapFlyController({ center, zoom }) {
  const map = useMap()
  useEffect(() => {
    if (center && Number.isFinite(center[0]) && Number.isFinite(center[1])) {
      map.flyTo(center, zoom, { duration: 0.6 })
    }
  }, [map, center, zoom])
  return null
}

function formatMoney(val, currency = 'INR') {
  if (val == null || !Number.isFinite(Number(val))) return '—'
  const num = Number(val)
  if (currency === 'INR') {
    if (num >= 10000000) return `₹${(num / 10000000).toFixed(2)} Cr`
    if (num >= 100000) return `₹${(num / 100000).toFixed(1)} L`
    return `₹${num.toLocaleString('en-IN')}`
  }
  return `${currency} ${num.toLocaleString()}`
}

export default function ResearchWorkspace({
  properties,
  profiles,
  selectedId,
  onSelectProperty,
  onCreateProperty,
  onUpdateProperty,
  onDeleteProperty,
  onLoadDemo,
  onOpenCompare,
  onOpenGisLab,
}) {
  const selected = useMemo(
    () => properties.find((p) => p.id === selectedId) || properties[0] || null,
    [properties, selectedId]
  )

  const [detailTab, setDetailTab] = useState('score')
  const [profileId, setProfileId] = useState('family_living')
  const [customWeights, setCustomWeights] = useState(null)
  const [targetBudget, setTargetBudget] = useState('15000000')
  const [targetArea, setTargetArea] = useState('2200')
  const [radiusM, setRadiusM] = useState(2000)

  const [scoreResult, setScoreResult] = useState(null)
  const [scoreLoading, setScoreLoading] = useState(false)
  const [poiData, setPoiData] = useState(null)
  const [poiLoading, setPoiLoading] = useState(false)
  const [activePoiCats, setActivePoiCats] = useState({
    school: true,
    hospital: true,
    transit: true,
    shop: true,
    park: true,
    road: false,
  })
  const [showRadiusRing, setShowRadiusRing] = useState(true)

  const [searchQ, setSearchQ] = useState('')
  const [searchState, setSearchState] = useState(null)
  const [searching, setSearching] = useState(false)
  const [searchCoords, setSearchCoords] = useState(null)

  const [modalOpen, setModalOpen] = useState(false)
  const [editingProp, setEditingProp] = useState(null)
  const [actionError, setActionError] = useState('')

  const [mapTarget, setMapTarget] = useState({
    center: selected ? [selected.lat, selected.lon] : [23.235, 77.412],
    zoom: 13,
  })

  useEffect(() => {
    if (selected) {
      setMapTarget({ center: [selected.lat, selected.lon], zoom: 14 })
    }
  }, [selected?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const activeWeights = useMemo(() => {
    if (customWeights) return customWeights
    const p = profiles.find((x) => x.id === profileId)
    return (
      p?.weights || {
        daily_amenities: 20,
        connectivity: 20,
        urban_context: 20,
        environmental_screening: 20,
        affordability_fit: 20,
      }
    )
  }, [customWeights, profiles, profileId])

  const runScore = useCallback(
    async (prop, opts = {}) => {
      if (!prop) {
        setScoreResult(null)
        return
      }
      setScoreLoading(true)
      try {
        const res = await scoreProperty({
          property_id: prop.id,
          profile_id: opts.profileId ?? profileId,
          custom_weights: opts.customWeights !== undefined ? opts.customWeights : customWeights,
          target_budget: targetBudget ? Number(targetBudget) : null,
          target_area_sqft: targetArea ? Number(targetArea) : null,
          fetch_live_pois: false,
        })
        setScoreResult(res)
      } catch (err) {
        setActionError(err.message)
      } finally {
        setScoreLoading(false)
      }
    },
    [profileId, customWeights, targetBudget, targetArea]
  )

  useEffect(() => {
    if (selected) {
      runScore(selected)
    } else {
      setScoreResult(null)
    }
  }, [selected?.id, profileId, runScore]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleFetchPois = async () => {
    if (!selected) return
    setPoiLoading(true)
    setActionError('')
    try {
      const data = await fetchNearbyPois(selected.lat, selected.lon, radiusM)
      setPoiData(data)
      await runScore(selected)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setPoiLoading(false)
    }
  }

  const handleSearchSubmit = async (e) => {
    e.preventDefault()
    if (!searchQ.trim()) return
    setSearching(true)
    setSearchState(null)
    try {
      const data = await geocodeLocation(searchQ.trim())
      setSearchState(data)
    } catch (err) {
      setSearchState({
        status: 'unavailable',
        results: [],
        message: err.message,
      })
    } finally {
      setSearching(false)
    }
  }

  const handleSelectSearchResult = (item) => {
    setMapTarget({ center: [item.lat, item.lon], zoom: 15 })
    setSearchCoords({ lat: item.lat, lon: item.lon })
    setSearchState(null)
  }

  const handleWeightChange = (dim, value) => {
    setCustomWeights({ ...activeWeights, [dim]: Number(value) })
  }

  const handleEvidenceCardClick = (factorId) => {
    if (factorId === 'daily_amenities') {
      setDetailTab('amenities')
      setActivePoiCats((prev) => ({ ...prev, school: true, hospital: true, shop: true, park: true }))
    } else if (factorId === 'connectivity') {
      setDetailTab('amenities')
      setActivePoiCats((prev) => ({ ...prev, transit: true, road: true }))
    } else if (factorId === 'urban_context' || factorId === 'environmental_screening') {
      setDetailTab('change')
    }
  }

  const visiblePois = useMemo(() => {
    if (!poiData?.items) return []
    return poiData.items.filter((i) => activePoiCats[i.category])
  }, [poiData, activePoiCats])

  const shortlistedCount = properties.filter((p) => p.shortlisted).length

  return (
    <div className="ts-shell">
      {/* Left Sidebar: Property Workspace */}
      <aside className="ts-sidebar no-print" aria-label="Property workspace">
        <div className="ts-onboard-banner">
          <div className="ts-card-head">
            <strong style={{ fontSize: 12 }}>Know the location beyond the listing.</strong>
            <EvidenceBadge status="demo" compact labelOverride="Pilot Ready" />
          </div>
          <p className="ts-sidebar-sub">
            Select a demo site below or add your own property. No paid API keys required for core due diligence.
          </p>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            <button type="button" className="ts-btn ts-btn--sm ts-btn--primary" onClick={() => { setEditingProp(null); setModalOpen(true) }}>
              <Plus size={12} /> Add Property
            </button>
            <button type="button" className="ts-btn ts-btn--sm" onClick={onLoadDemo}>
              <Sparkles size={12} /> Restore Demo
            </button>
            <button type="button" className="ts-btn ts-btn--sm" onClick={onOpenCompare}>
              Compare ({shortlistedCount})
            </button>
          </div>
        </div>

        <div className="ts-sidebar-header">
          <div className="ts-sidebar-title-row">
            <h2 className="ts-sidebar-title">Saved Properties ({properties.length})</h2>
            <a className="ts-btn ts-btn--sm" href={getPropertiesCsvUrl()} download>
              <Download size={11} /> CSV
            </a>
          </div>
        </div>

        <div className="ts-list">
          {properties.length === 0 ? (
            <div className="ts-card">
              <strong style={{ fontSize: 12 }}>No saved properties yet</strong>
              <p className="ts-sidebar-sub">Add a property or click &ldquo;Restore Demo&rdquo; to load Bhopal / Bhoj Wetland samples.</p>
            </div>
          ) : (
            properties.map((prop) => {
              const isSelected = selected?.id === prop.id
              return (
                <div
                  key={prop.id}
                  className={`ts-prop-card ${isSelected ? 'ts-prop-card--active' : ''}`}
                  role="button"
                  tabIndex={0}
                  onClick={() => onSelectProperty(prop.id)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault()
                      onSelectProperty(prop.id)
                    }
                  }}
                  aria-pressed={isSelected}
                >
                  <div className="ts-prop-card-top">
                    <span className="ts-prop-name">{prop.name}</span>
                    <button
                      type="button"
                      className="ts-btn ts-btn--sm"
                      style={{ padding: '2px 5px' }}
                      aria-label={prop.shortlisted ? 'Remove from shortlist' : 'Pin to shortlist'}
                      title={prop.shortlisted ? 'Shortlisted' : 'Pin to shortlist'}
                      onClick={(e) => {
                        e.stopPropagation()
                        onUpdateProperty(prop.id, { shortlisted: !prop.shortlisted })
                      }}
                    >
                      {prop.shortlisted ? <BookmarkCheck size={12} color="#2dd4bf" /> : <Bookmark size={12} />}
                    </button>
                  </div>

                  <div className="ts-prop-meta">
                    <span>{formatMoney(prop.price, prop.currency)}</span>
                    {prop.area_sqft ? <span>{Number(prop.area_sqft).toLocaleString()} sq ft</span> : null}
                    {prop.price_per_sqft ? <span>₹{Math.round(prop.price_per_sqft).toLocaleString()}/sf</span> : null}
                  </div>

                  <div className="ts-prop-badges">
                    <EvidenceBadge status={prop.data_source} compact />
                    <span className="ev-badge ev-badge--compact" style={{ color: '#9eb3b0', borderColor: '#2d4753' }}>
                      {prop.property_type.replace('_', ' ')}
                    </span>
                    {prop.shortlisted && (
                      <span className="ev-badge ev-badge--compact ev-badge--live">Shortlisted</span>
                    )}
                  </div>
                </div>
              )
            })
          )}
        </div>
      </aside>

      {/* Center Map Pane */}
      <section className="ts-map-pane no-print" aria-label="Interactive location map">
        <form className="ts-map-search-bar" onSubmit={handleSearchSubmit}>
          <div className="ts-map-search-input-wrap">
            <Search size={14} color="#9eb3b0" />
            <input
              type="text"
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Search address, locality, or '23.25, 77.41'…"
              aria-label="Search property address or coordinates"
            />
            <button type="submit" className="ts-btn ts-btn--sm" disabled={searching}>
              {searching ? '…' : 'Go'}
            </button>
          </div>
          {searchState && (
            <div className="ts-map-search-results">
              <div style={{ padding: '6px 10px', borderBottom: '1px solid #20333c', display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 10.5, color: '#9eb3b0' }}>
                <span>{searchState.message}</span>
                <EvidenceBadge status={searchState.status} compact />
              </div>
              {searchState.results?.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  className="ts-map-search-item"
                  onClick={() => handleSelectSearchResult(r)}
                >
                  <span style={{ fontSize: 12, fontWeight: 600 }}>{r.name}</span>
                  <span style={{ fontSize: 10.5, color: '#9eb3b0' }}>{r.display_name}</span>
                </button>
              ))}
              {searchCoords && searchState.results?.length === 0 && (
                <button
                  type="button"
                  className="ts-map-search-item"
                  onClick={() => { setEditingProp(null); setModalOpen(true) }}
                >
                  + Add property at searched coordinates
                </button>
              )}
            </div>
          )}
        </form>

        <MapContainer
          center={mapTarget.center}
          zoom={mapTarget.zoom}
          style={{ width: '100%', height: '100%', background: '#081014' }}
          zoomControl={true}
        >
          <TileLayer
            url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; CARTO'
            maxZoom={19}
          />
          <MapFlyController center={mapTarget.center} zoom={mapTarget.zoom} />
          <ScaleControl position="bottomright" imperial={false} />

          {selected && showRadiusRing && (
            <Circle
              center={[selected.lat, selected.lon]}
              radius={radiusM}
              pathOptions={{
                color: '#2dd4bf',
                weight: 1.5,
                dashArray: '5 5',
                fillColor: '#2dd4bf',
                fillOpacity: 0.05,
              }}
            />
          )}

          {visiblePois.map((poi) => (
            <CircleMarker
              key={poi.id}
              center={[poi.lat, poi.lon]}
              radius={4.5}
              pathOptions={{
                color: '#081014',
                weight: 1,
                fillColor: POI_META[poi.category]?.color || '#cbd5e1',
                fillOpacity: 0.9,
              }}
            >
              <Tooltip direction="top" offset={[0, -5]}>
                <strong>{poi.name}</strong> ({poi.category} · {poi.distance_m} m)
              </Tooltip>
            </CircleMarker>
          ))}

          {searchCoords && (
            <CircleMarker
              center={[searchCoords.lat, searchCoords.lon]}
              radius={7}
              pathOptions={{ color: '#f59e0b', weight: 2, fillColor: '#fbbf24', fillOpacity: 0.5 }}
            >
              <Tooltip direction="top" permanent>
                Searched point
              </Tooltip>
            </CircleMarker>
          )}

          {properties.map((p) => {
            const active = selected?.id === p.id
            return (
              <CircleMarker
                key={p.id}
                center={[p.lat, p.lon]}
                radius={active ? 10 : 7}
                eventHandlers={{ click: () => onSelectProperty(p.id) }}
                pathOptions={{
                  color: active ? '#f0fdfa' : '#081014',
                  weight: active ? 2.5 : 1.5,
                  fillColor: active ? '#2dd4bf' : p.shortlisted ? '#38bdf8' : '#94a3b8',
                  fillOpacity: 0.95,
                }}
              >
                <Tooltip direction="top" offset={[0, -8]} permanent={active}>
                  {p.name}
                </Tooltip>
              </CircleMarker>
            )
          })}
        </MapContainer>

        {/* Bottom POI filter chips */}
        <div className="ts-map-poi-bar" role="group" aria-label="POI layer toggles">
          <button
            type="button"
            className={`ts-chip ${showRadiusRing ? 'ts-chip--active' : ''}`}
            onClick={() => setShowRadiusRing((v) => !v)}
          >
            {radiusM / 1000} km ring
          </button>
          {Object.entries(POI_META).map(([cat, meta]) => (
            <button
              key={cat}
              type="button"
              className={`ts-chip ${activePoiCats[cat] ? 'ts-chip--active' : ''}`}
              onClick={() => setActivePoiCats((prev) => ({ ...prev, [cat]: !prev[cat] }))}
            >
              <span
                aria-hidden="true"
                style={{ width: 7, height: 7, borderRadius: '50%', background: meta.color, display: 'inline-block' }}
              />
              {meta.label}
            </button>
          ))}
        </div>
      </section>

      {/* Right Property Detail & Evidence Panel */}
      <aside className="ts-detail-pane" aria-label="Selected property details">
        {!selected ? (
          <div className="ts-detail-body">
            <div className="ts-card">
              <strong>Select a property to inspect evidence</strong>
              <p className="ts-sidebar-sub">Pick a candidate from the list or map to view transparent scoring, amenities, urban-change timeline, and report brief.</p>
            </div>
          </div>
        ) : (
          <>
            <div className="ts-detail-header">
              <div className="ts-card-head">
                <div style={{ minWidth: 0 }}>
                  <h2 style={{ margin: 0, fontSize: 15, lineHeight: 1.3 }}>{selected.name}</h2>
                  <div style={{ fontSize: 11, color: '#9eb3b0', marginTop: 2 }}>
                    <MapPin size={10} style={{ verticalAlign: 'middle', marginRight: 3 }} />
                    {selected.address || selected.city || `${selected.lat.toFixed(4)}, ${selected.lon.toFixed(4)}`}
                  </div>
                </div>
                <div className="no-print" style={{ display: 'flex', gap: 4 }}>
                  <button
                    type="button"
                    className="ts-btn ts-btn--sm"
                    aria-label="Edit property"
                    onClick={() => { setEditingProp(selected); setModalOpen(true) }}
                  >
                    <Edit3 size={12} />
                  </button>
                  <button
                    type="button"
                    className="ts-btn ts-btn--sm ts-btn--danger"
                    aria-label="Delete property"
                    onClick={() => onDeleteProperty(selected.id)}
                  >
                    <Trash2 size={12} />
                  </button>
                </div>
              </div>
              <div className="ts-prop-badges">
                <EvidenceBadge status={selected.data_source} />
                <span className="ev-badge ev-badge--compact" style={{ color: '#cbd5e1', borderColor: '#2d4753' }}>
                  {formatMoney(selected.price, selected.currency)}
                </span>
                {selected.area_sqft ? (
                  <span className="ev-badge ev-badge--compact" style={{ color: '#cbd5e1', borderColor: '#2d4753' }}>
                    {Number(selected.area_sqft).toLocaleString()} sq ft
                  </span>
                ) : null}
              </div>
            </div>

            <div className="ts-detail-tabs no-print" role="tablist" aria-label="Property analysis sections">
              {[
                { id: 'score', label: 'Evidence & Score' },
                { id: 'amenities', label: 'Amenities' },
                { id: 'change', label: 'Change & Env' },
                { id: 'brief', label: 'Research Brief' },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  aria-selected={detailTab === t.id}
                  className="ts-detail-tab"
                  onClick={() => setDetailTab(t.id)}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="ts-detail-body">
              {actionError && (
                <div className="ts-disclaimer" role="alert">
                  <AlertTriangle size={14} style={{ flexShrink: 0 }} />
                  <span>{actionError}</span>
                </div>
              )}

              {detailTab === 'score' && (
                <>
                  {/* Decision profile controls */}
                  <div className="ts-card">
                    <div className="ts-card-head">
                      <span className="ts-card-label">Decision Profile</span>
                      {customWeights && (
                        <button
                          type="button"
                          className="ts-btn ts-btn--sm"
                          onClick={() => setCustomWeights(null)}
                        >
                          Reset weights
                        </button>
                      )}
                    </div>
                    <select
                      className="ts-select"
                      aria-label="Choose decision profile"
                      value={profileId}
                      onChange={(e) => {
                        setProfileId(e.target.value)
                        setCustomWeights(null)
                      }}
                    >
                      {profiles.map((p) => (
                        <option key={p.id} value={p.id}>{p.name}</option>
                      ))}
                    </select>
                    <div className="ts-form-grid">
                      <div className="ts-field">
                        <label htmlFor="target-budget">Target budget (INR)</label>
                        <input
                          id="target-budget"
                          className="ts-input"
                          type="number"
                          value={targetBudget}
                          onChange={(e) => setTargetBudget(e.target.value)}
                        />
                      </div>
                      <div className="ts-field">
                        <label htmlFor="target-area">Target area (sq ft)</label>
                        <input
                          id="target-area"
                          className="ts-input"
                          type="number"
                          value={targetArea}
                          onChange={(e) => setTargetArea(e.target.value)}
                        />
                      </div>
                    </div>

                    <details style={{ fontSize: 11, color: '#9eb3b0' }}>
                      <summary style={{ cursor: 'pointer', fontWeight: 600 }}>Adjust factor weights</summary>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 8 }}>
                        {Object.entries(activeWeights).map(([dim, val]) => (
                          <div key={dim} className="ts-slider-row">
                            <div className="ts-slider-head">
                              <span>{dim.replaceAll('_', ' ')}</span>
                              <span className="num">{Math.round(val)}%</span>
                            </div>
                            <input
                              type="range"
                              min="0"
                              max="60"
                              step="1"
                              value={val}
                              onChange={(e) => handleWeightChange(dim, e.target.value)}
                            />
                          </div>
                        ))}
                      </div>
                    </details>

                    <button
                      type="button"
                      className="ts-btn ts-btn--primary"
                      disabled={scoreLoading}
                      onClick={() => runScore(selected)}
                    >
                      <RefreshCw size={12} /> {scoreLoading ? 'Scoring…' : 'Recalculate Score'}
                    </button>
                  </div>

                  {/* Score Hero: suitability SEPARATE from evidence coverage */}
                  {scoreResult && (
                    <>
                      <div className="ts-score-hero">
                        <div className="ts-card">
                          <span className="ts-sidebar-sub">Suitability Score</span>
                          <div className="ts-card-value">
                            {scoreResult.overall_score != null ? `${Math.round(scoreResult.overall_score)}/100` : 'Unscored'}
                          </div>
                          <div className="ts-meter">
                            <div
                              className={`ts-meter-fill ${scoreResult.overall_score == null ? 'ts-meter-fill--unknown' : scoreResult.overall_score < 60 ? 'ts-meter-fill--warn' : ''}`}
                              style={{ width: `${scoreResult.overall_score ?? 0}%` }}
                            />
                          </div>
                        </div>
                        <div className="ts-card">
                          <span className="ts-sidebar-sub">Evidence Coverage</span>
                          <div className="ts-card-value">{Math.round(scoreResult.coverage_pct)}%</div>
                          <span className="ts-sidebar-sub">
                            {scoreResult.unknown_count} of {scoreResult.total_factors} factors unknown
                          </span>
                        </div>
                      </div>

                      <div className="ts-alert-info">{scoreResult.summary}</div>

                      {/* Clickable Location Evidence Cards */}
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        <span style={{ fontSize: 11, fontWeight: 600, color: '#9eb3b0', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                          Location Evidence Cards (click to inspect)
                        </span>
                        {scoreResult.factors.map((f) => (
                          <div
                            key={f.id}
                            className="ts-card ts-card--clickable"
                            role="button"
                            tabIndex={0}
                            onClick={() => handleEvidenceCardClick(f.id)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter' || e.key === ' ') handleEvidenceCardClick(f.id)
                            }}
                          >
                            <div className="ts-card-head">
                              <span className="ts-card-label">{f.label}</span>
                              <EvidenceBadge status={f.status} compact />
                            </div>
                            <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 8 }}>
                              <strong style={{ fontSize: 15 }}>
                                {f.score != null ? `${Math.round(f.score)}/100` : 'Unknown'}
                              </strong>
                              <span className="ts-sidebar-sub">
                                Weight {Math.round(f.weight_pct)}%
                                {f.contribution != null ? ` · +${f.contribution.toFixed(1)} pts` : ' · excluded'}
                              </span>
                            </div>
                            <div className="ts-meter">
                              <div
                                className={`ts-meter-fill ${f.score == null ? 'ts-meter-fill--unknown' : f.score < 60 ? 'ts-meter-fill--warn' : ''}`}
                                style={{ width: `${f.score ?? 0}%` }}
                              />
                            </div>
                            <div className="ts-card-foot">
                              <span style={{ color: '#e2e8f0' }}>{f.evidence}</span>
                              <span>Source: {f.source}</span>
                              {f.timestamp && <span>Period/Date: {f.timestamp}</span>}
                              <span style={{ color: '#fcd34d' }}>Limit: {f.limitations}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                </>
              )}

              {detailTab === 'amenities' && (
                <>
                  <div className="ts-card">
                    <div className="ts-card-head">
                      <span className="ts-card-label">Nearby Amenities (OpenStreetMap)</span>
                      {poiData && <EvidenceBadge status={poiData.status} compact />}
                    </div>
                    <div className="ts-form-grid">
                      <select
                        className="ts-select"
                        aria-label="POI search radius"
                        value={radiusM}
                        onChange={(e) => setRadiusM(Number(e.target.value))}
                      >
                        <option value={1000}>1 km radius</option>
                        <option value={2000}>2 km radius</option>
                        <option value={3000}>3 km radius</option>
                      </select>
                      <button
                        type="button"
                        className="ts-btn ts-btn--primary"
                        disabled={poiLoading}
                        onClick={handleFetchPois}
                      >
                        <RefreshCw size={12} /> {poiLoading ? 'Fetching…' : 'Load Live POIs'}
                      </button>
                    </div>
                    <p className="ts-sidebar-sub">
                      Uses public Overpass API with 7-day local SQLite caching. Reports straight-line distance — not routing ETA.
                    </p>
                  </div>

                  {poiData ? (
                    <>
                      <div className="ts-grid-2">
                        {Object.entries(POI_META).map(([cat, meta]) => {
                          const s = poiData.summary?.[cat]
                          return (
                            <div key={cat} className="ts-card" style={{ padding: '8px 10px' }}>
                              <div className="ts-card-head">
                                <span style={{ fontSize: 11, fontWeight: 600, color: meta.color }}>{meta.label}</span>
                                <span className="num" style={{ fontSize: 11, color: '#9eb3b0' }}>
                                  {s?.count != null ? `${s.count} found` : 'unknown'}
                                </span>
                              </div>
                              <div style={{ fontSize: 11.5 }}>
                                {s?.nearest_m != null ? `${s.nearest_m} m — ${s.nearest_name}` : 'None mapped / unavailable'}
                              </div>
                            </div>
                          )
                        })}
                      </div>
                      <div className="ts-disclaimer">
                        <AlertTriangle size={13} style={{ flexShrink: 0 }} />
                        <span>{poiData.limitations}</span>
                      </div>
                    </>
                  ) : (
                    <div className="ts-card">
                      <span className="ts-sidebar-sub">Click &ldquo;Load Live POIs&rdquo; to query nearby schools, hospitals, transit stops, shops, parks, and major roads.</span>
                    </div>
                  )}
                </>
              )}

              {detailTab === 'change' && (
                <>
                  <div className="ts-card">
                    <div className="ts-card-head">
                      <span className="ts-card-label">Urban Change Timeline (2017–2024)</span>
                      <EvidenceBadge status="modeled" compact labelOverride="Screening" />
                    </div>
                    <p className="ts-sidebar-sub">
                      Validated Copernicus Sentinel-2 L2A (AMCBI, normalized upper bound) built-up change for the wider Bhoj Wetland / Bhopal pilot area.
                    </p>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', padding: '6px 0' }}>
                      <div>
                        <div className="ts-sidebar-sub">2017 Dry Season</div>
                        <strong style={{ fontSize: 16 }}>54.85 km²</strong>
                      </div>
                      <span style={{ color: '#2dd4bf', fontWeight: 700 }}>→ +13.9% →</span>
                      <div style={{ textAlign: 'right' }}>
                        <div className="ts-sidebar-sub">2024 Dry Season</div>
                        <strong style={{ fontSize: 16 }}>62.45 km²</strong>
                      </div>
                    </div>
                    <div className="ts-card-foot">
                      <span>Imagery: Nov 2017–Feb 2018 vs Nov 2024–Feb 2025 (10 m resolution)</span>
                      <span>Uncertainty: ±10 percentage points (normalized residual bias).</span>
                    </div>
                  </div>

                  <div className="ts-card">
                    <div className="ts-card-head">
                      <span className="ts-card-label">Environmental &amp; Resilience Screening</span>
                      <EvidenceBadge status="modeled" compact labelOverride="Historic/Screening" />
                    </div>
                    <p className="ts-sidebar-sub">
                      Distance-to-water encroachment gradient (Bhoj Wetland MNDWI mask). Screening context only — never a parcel-level certification.
                    </p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                      {BHOJ_ZONES.map((z) => (
                        <div key={z.band} style={{ padding: '6px 8px', borderRadius: 6, background: '#091318', border: '1px solid #20333c' }}>
                          <div className="ts-card-head">
                            <strong style={{ fontSize: 11.5 }}>{z.band} from water</strong>
                            <span style={{ fontSize: 11.5, fontWeight: 700, color: z.growth.startsWith('−') ? '#5eead4' : '#fcd34d' }}>
                              {z.growth}
                            </span>
                          </div>
                          <div className="ts-sidebar-sub">{z.note} (2017 built-up: {z.base})</div>
                        </div>
                      ))}
                    </div>
                    <button type="button" className="ts-btn ts-btn--primary" onClick={onOpenGisLab}>
                      <Layers size={13} /> Open Full Sentinel-2 GIS Lab <ExternalLink size={11} />
                    </button>
                  </div>

                  <div className="ts-disclaimer">
                    <AlertTriangle size={14} style={{ flexShrink: 0 }} />
                    <span>
                      Screening-level regional evidence only. Does NOT certify parcel appreciation,
                      building legality, Full Tank Level (FTL) compliance, zoning, or flood insurance risk.
                    </span>
                  </div>
                </>
              )}

              {detailTab === 'brief' && (
                <>
                  <div className="ts-card">
                    <div className="ts-card-head">
                      <span className="ts-card-label">Shareable Property Research Brief</span>
                      <span className="ts-sidebar-sub">{new Date().toLocaleDateString()}</span>
                    </div>
                    <p className="ts-sidebar-sub">
                      Generates a clean printable report for PDF saving or sharing with family, buyers, or clients.
                    </p>
                    <div className="no-print" style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <button type="button" className="ts-btn ts-btn--primary" onClick={() => window.print()}>
                        <Printer size={12} /> Print / Save PDF
                      </button>
                      <a className="ts-btn" href={getPropertiesCsvUrl()} download>
                        <Download size={12} /> Export CSV
                      </a>
                    </div>
                  </div>

                  <div className="ts-card">
                    <strong>{selected.name}</strong>
                    <div className="ts-sidebar-sub">{selected.address} · {selected.lat.toFixed(5)}, {selected.lon.toFixed(5)}</div>
                    <div className="ts-prop-meta" style={{ marginTop: 4 }}>
                      <span>Price: {formatMoney(selected.price, selected.currency)}</span>
                      {selected.area_sqft ? <span>Area: {selected.area_sqft} sq ft</span> : null}
                      <span>Status: {selected.data_source}</span>
                    </div>
                    {selected.notes && (
                      <p style={{ margin: '6px 0 0', fontSize: 11.5, lineHeight: 1.45, color: '#cbd5e1' }}>
                        Notes: {selected.notes}
                      </p>
                    )}
                    {scoreResult && (
                      <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid #20333c', fontSize: 11.5 }}>
                        <strong>
                          Score: {scoreResult.overall_score != null ? `${Math.round(scoreResult.overall_score)}/100` : 'Unscored'}
                          {' · '}Coverage: {Math.round(scoreResult.coverage_pct)}%
                        </strong>
                        <p className="ts-sidebar-sub" style={{ marginTop: 4 }}>{scoreResult.summary}</p>
                      </div>
                    )}
                  </div>

                  <div className="ts-disclaimer">
                    <AlertTriangle size={14} style={{ flexShrink: 0 }} />
                    <span>
                      <strong>Disclaimer:</strong> Generated {new Date().toISOString()}. Preliminary location
                      research brief only — NOT a property valuation, legal title check, engineering survey,
                      zoning approval, or environmental clearance.
                    </span>
                  </div>
                </>
              )}
            </div>
          </>
        )}
      </aside>

      {modalOpen && (
        <PropertyFormModal
          initial={editingProp}
          defaultCoords={searchCoords}
          onClose={() => { setModalOpen(false); setEditingProp(null) }}
          onSave={async (payload) => {
            if (editingProp) {
              await onUpdateProperty(editingProp.id, payload)
            } else {
              await onCreateProperty(payload)
            }
          }}
        />
      )}
    </div>
  )
}
