import { useEffect, useState } from 'react'
import { Check, Loader2, XCircle } from 'lucide-react'
import EarthLoader from './EarthLoader'

const DEFAULT_STEPS = [
  { id: 'validate_aoi', label: 'Validating AOI bounds & Sentinel-2 catalog' },
  { id: 'compositing', label: 'Masking clouds & compositing both periods' },
  { id: 'normalizing', label: 'Fitting PIF radiometric normalisation' },
  { id: 'rendering_tiles', label: 'Computing AMCBI, hysteresis & raster tiles' },
  { id: 'wetland', label: 'Measuring MNDWI shoreline distance rings' },
]

export default function AnalysisOverlay({ includeWetland, progressState, onCancel }) {
  const [elapsed, setElapsed] = useState(0)

  useEffect(() => {
    const id = setInterval(() => setElapsed((seconds) => seconds + 1), 1000)
    return () => clearInterval(id)
  }, [])

  const pct = progressState?.progress ?? Math.min(92, Math.max(8, elapsed * 2))
  const currentStage = progressState?.stage || 'validate_aoi'
  const message = progressState?.message || 'Connecting to Google Earth Engine compute pipeline…'
  const telemetry = progressState?.telemetry || {}

  const steps = includeWetland ? DEFAULT_STEPS : DEFAULT_STEPS.slice(0, -1)
  const activeIdx = Math.max(
    0,
    steps.findIndex((s) => s.id === currentStage)
  )

  return (
    <div className="map-overlay" role="status" aria-live="polite">
      <div className="overlay-card">
        <div className="overlay-hero">
          <EarthLoader size={92} />
          <div className="overlay-meta">
            <span className="overlay-kicker">EARTH ENGINE PIPELINE</span>
            <h3 className="overlay-title">{message}</h3>
            <div className="overlay-telemetry">
              <span className="num">{formatElapsed(elapsed)}</span>
              <span className="dot-sep">·</span>
              <span className="num">{pct}%</span>
              {telemetry.aoi_km2 && (
                <>
                  <span className="dot-sep">·</span>
                  <span className="num">{telemetry.aoi_km2} km²</span>
                </>
              )}
              {telemetry.scenes_p1 != null && (
                <>
                  <span className="dot-sep">·</span>
                  <span className="num">
                    {telemetry.scenes_p1} + {telemetry.scenes_p2} scenes
                  </span>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="progress-track" aria-hidden="true">
          <div className="progress-fill" style={{ width: `${pct}%` }} />
        </div>

        <ul className="stage-list" aria-hidden="true">
          {steps.map((step, idx) => {
            const done = idx < activeIdx || currentStage === 'complete' || currentStage === 'cache_hit'
            const active = idx === activeIdx && currentStage !== 'complete' && currentStage !== 'cache_hit'
            return (
              <li
                key={step.id}
                className={`stage-item ${done ? 'stage-item--done' : active ? 'stage-item--active' : ''}`}
              >
                <span className="stage-icon">
                  {done ? (
                    <Check size={13} />
                  ) : active ? (
                    <Loader2 size={13} className="spin" />
                  ) : (
                    <span className="stage-dot" />
                  )}
                </span>
                <span>{step.label}</span>
              </li>
            )
          })}
        </ul>

        {onCancel && (
          <button type="button" className="cancel-button" onClick={onCancel}>
            <XCircle size={14} />
            <span>Cancel analysis</span>
          </button>
        )}
      </div>
    </div>
  )
}

function formatElapsed(seconds) {
  if (seconds < 60) return `${seconds}s`
  return `${Math.floor(seconds / 60)}m ${String(seconds % 60).padStart(2, '0')}s`
}
