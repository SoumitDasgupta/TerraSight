import { useEffect, useRef, useState } from 'react'
import {
  Activity,
  Columns2,
  Crosshair,
  Layers,
  MapPin,
  PanelLeft,
  PanelRight,
  Search,
  Sparkles,
} from 'lucide-react'
import { searchLocations } from '../api/client'
import { PRESETS } from '../presets'

const MODES = [
  { id: 'overlay', label: 'Overlay', icon: Layers, title: 'Layered map overlay mode' },
  { id: 'swipe', label: 'Swipe', icon: Columns2, title: 'Before / After split curtain comparison' },
  { id: 'probe', label: 'Probe', icon: Crosshair, title: 'Click map to inspect pixel spectra & hysteresis' },
  { id: 'sample', label: 'Samples', icon: MapPin, title: 'Click map to place ground-truth accuracy pins' },
]

const WORKSPACE_TABS = [
  { id: 'research', label: 'Research', title: 'Property intelligence workspace' },
  { id: 'compare', label: 'Compare', title: 'Side-by-side trade-off comparison' },
  { id: 'gis', label: 'GIS Lab', title: 'Full Sentinel-2 AMCBI & wetland analysis workbench' },
  { id: 'sources', label: 'Sources', title: 'Data source registry & integration status' },
]

export default function TopBar({
  workspaceView = 'research',
  onWorkspaceViewChange,
  health,
  mapMode,
  onMapModeChange,
  hasTiles,
  leftDockOpen,
  onToggleLeftDock,
  rightDrawerOpen,
  onToggleRightDrawer,
  hasResult,
  onSelectSite,
  onFlyToLocation,
  onLoadBenchmarkPreview,
  activeSiteName,
}) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [searchOpen, setSearchOpen] = useState(false)
  const [searching, setSearching] = useState(false)
  const searchRef = useRef(null)

  useEffect(() => {
    const handleOutside = (e) => {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setSearchOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  useEffect(() => {
    if (query.trim().length < 2) {
      setResults([])
      return
    }
    const timer = setTimeout(async () => {
      setSearching(true)
      try {
        const items = await searchLocations(query)
        setResults(items)
      } catch {
        setResults([])
      } finally {
        setSearching(false)
      }
    }, 320)
    return () => clearTimeout(timer)
  }, [query])

  const geeConnected = health?.earth_engine === 'connected'

  return (
    <header className="topbar no-print">
      <div className="topbar-left">
        {workspaceView === 'gis' && (
          <button
            type="button"
            className={`icon-btn ${leftDockOpen ? 'icon-btn--active' : ''}`}
            onClick={onToggleLeftDock}
            title="Toggle configuration dock"
            aria-label="Toggle configuration dock"
          >
            <PanelLeft size={16} />
          </button>
        )}

        <div className="brand-mark">
          <svg width="26" height="26" viewBox="0 0 64 64" fill="none" aria-hidden="true">
            <rect width="64" height="64" rx="14" fill="#0d181d" />
            <rect x="2" y="2" width="60" height="60" rx="12" stroke="#22353c" strokeWidth="2" />
            <path d="M16 24L32 15V32L16 40V24Z" fill="#ffc300" fillOpacity="0.9" />
            <path d="M32 15L48 24V40L32 32V15Z" fill="#00e5ff" fillOpacity="0.9" />
            <path d="M23 36L32 32L41 36L32 45L23 36Z" fill="#ff2d2d" fillOpacity="0.95" />
          </svg>
          <div className="brand-copy">
            <span className="brand-name">TerraSight</span>
            <span className="brand-sub">
              Location Intelligence{activeSiteName ? ` · ${activeSiteName}` : ''}
            </span>
          </div>
        </div>
      </div>

      <div className="topbar-center">
        <div className="workspace-tabs" role="tablist" aria-label="TerraSight workspace views">
          {WORKSPACE_TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={workspaceView === t.id}
              className="workspace-tab"
              title={t.title}
              onClick={() => onWorkspaceViewChange?.(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>

        {workspaceView === 'gis' && (
          <>
        <div className="geo-search" ref={searchRef}>
          <Search size={14} className="geo-search-icon" />
          <input
            type="text"
            value={query}
            onFocus={() => setSearchOpen(true)}
            onChange={(e) => {
              setQuery(e.target.value)
              setSearchOpen(true)
            }}
            placeholder="Jump to city, lake, or paper site…"
            aria-label="Search geographic location or study site"
          />
          {searchOpen && (
            <div className="geo-dropdown">
              {query.trim().length < 2 ? (
                <>
                  <div className="geo-group-label">Study Sites (Smitha et al. 2026)</div>
                  {PRESETS.map((site) => (
                    <button
                      key={site.id}
                      type="button"
                      className="geo-option"
                      onClick={() => {
                        onSelectSite(site)
                        setSearchOpen(false)
                      }}
                    >
                      <span className="geo-option-title">{site.name}</span>
                      <span className="geo-option-sub">{site.climate}</span>
                    </button>
                  ))}
                </>
              ) : searching ? (
                <div className="geo-empty">Searching coordinates…</div>
              ) : results.length === 0 ? (
                <div className="geo-empty">No places found for &ldquo;{query}&rdquo;</div>
              ) : (
                results.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    className="geo-option"
                    onClick={() => {
                      onFlyToLocation(item)
                      setSearchOpen(false)
                    }}
                  >
                    <span className="geo-option-title">{item.name.split(',')[0]}</span>
                    <span className="geo-option-sub">{item.name}</span>
                  </button>
                ))
              )}
            </div>
          )}
        </div>

        <nav className="mode-pills" aria-label="Map interaction mode">
          {MODES.map((m) => {
            const Icon = m.icon
            const disabled = m.id === 'swipe' && !hasTiles
            return (
              <button
                key={m.id}
                type="button"
                disabled={disabled}
                title={disabled ? 'Run a live analysis to enable Split Swipe' : m.title}
                className={`mode-pill ${mapMode === m.id ? 'mode-pill--active' : ''}`}
                onClick={() => onMapModeChange(m.id)}
              >
                <Icon size={13} />
                <span>{m.label}</span>
              </button>
            )
          })}
        </nav>
          </>
        )}
      </div>

      <div className="topbar-right">
        {workspaceView === 'gis' && (
          <button
            type="button"
            className="benchmark-pill"
            onClick={onLoadBenchmarkPreview}
            title="Load locally verified Bhoj Wetland 2017–2024 & Paper Table 3 benchmark data"
          >
            <Sparkles size={13} />
            <span>Paper Benchmark</span>
          </button>
        )}

        <div
          className={`gee-status ${geeConnected ? 'gee-status--ok' : 'gee-status--warn'}`}
          title={
            geeConnected
              ? 'Google Earth Engine live compute connected'
              : `Earth Engine unavailable (${health?.detail || 'run earthengine authenticate'}). Use Paper Benchmark for instant exploration.`
          }
        >
          <Activity size={12} />
          <span>{geeConnected ? 'GEE Live' : 'GEE Offline'}</span>
        </div>

        {workspaceView === 'gis' && (
          <button
            type="button"
            className={`icon-btn ${rightDrawerOpen ? 'icon-btn--active' : ''}`}
            onClick={onToggleRightDrawer}
            disabled={!hasResult}
            title="Toggle analytics drawer"
            aria-label="Toggle analytics drawer"
          >
            <PanelRight size={16} />
          </button>
        )}
      </div>
    </header>
  )
}
