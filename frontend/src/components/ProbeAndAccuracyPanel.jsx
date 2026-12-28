import { Crosshair, FlaskConical, Sparkles } from 'lucide-react'

const SPECTRAL_BANDS = [
  { key: 'B2', label: 'Blue', wl: '490nm' },
  { key: 'B3', label: 'Green', wl: '560nm' },
  { key: 'B4', label: 'Red', wl: '665nm' },
  { key: 'B8', label: 'NIR', wl: '842nm' },
  { key: 'B11', label: 'SWIR1', wl: '1610nm' },
  { key: 'B12', label: 'SWIR2', wl: '2190nm' },
]

const TRANSITION_LABELS = {
  confident_gain: { text: 'Confident New Built-up', cls: 'badge--gain' },
  loss_instability: { text: 'No Longer Detected (Instability)', cls: 'badge--loss' },
  marginal_withheld: { text: 'Marginal · Withheld by Hysteresis', cls: 'badge--amber' },
  stable_built_up: { text: 'Stable Built-up Core', cls: 'badge--cyan' },
  bare_soil_rejected: { text: 'Bare Soil Eliminated by k', cls: 'badge--amber' },
  persistent_water: { text: 'Persistent Open Water', cls: 'badge--water' },
  persistent_non_built: { text: 'Non-Built-up Land Cover', cls: '' },
  masked_no_data: { text: 'Cloud-Masked / No Coverage', cls: '' },
}

export default function ProbeAndAccuracyPanel({
  probeResult,
  probeLoading,
  accuracyResult,
  paperBenchmark,
  onEnterProbeMode,
  onApplySuggestedKMin,
}) {
  const activeAcc = accuracyResult || paperBenchmark?.accuracy_evaluation
  const isBenchAcc = !accuracyResult && Boolean(paperBenchmark?.accuracy_evaluation)

  return (
    <div className="drawer-stack">
      <section className="panel">
        <div className="panel-head-row">
          <h2 className="panel-title">Live Pixel Spectral Probe</h2>
          <button type="button" className="ghost-mini-btn" onClick={onEnterProbeMode}>
            <Crosshair size={11} />
            <span>Probe Map</span>
          </button>
        </div>

        {probeLoading && <p className="hint">Sampling Sentinel-2 L2A bands at coordinate…</p>}

        {!probeLoading && !probeResult && (
          <p className="hint">
            Switch to <strong>Probe</strong> mode in the header and click any location on the map
            to inspect its 6-band reflectance signature, <code>k = Blue/SWIR1</code>, and exact
            hysteresis transition diagnosis.
          </p>
        )}

        {!probeLoading && probeResult && !probeResult.has_data && (
          <div className="verdict">
            Coordinate ({probeResult.lat}, {probeResult.lon}): {probeResult.explanation}
          </div>
        )}

        {!probeLoading && probeResult && probeResult.has_data && (
          <div className="probe-card">
            <div className="probe-header">
              <span className="num probe-coords">
                {probeResult.lat}° N, {probeResult.lon}° E
              </span>
              <span
                className={`badge ${TRANSITION_LABELS[probeResult.transition]?.cls || ''}`}
              >
                {TRANSITION_LABELS[probeResult.transition]?.text || probeResult.transition}
              </span>
            </div>

            <p className="probe-explain">{probeResult.explanation}</p>

            <SpectralCurveSvg
              b1={probeResult.period1.bands}
              b2={probeResult.period2.bands}
              y1={probeResult.periods?.period1?.year}
              y2={probeResult.periods?.period2?.year}
            />

            <div className="mini-table-wrap mt-10">
              <table className="mini-table">
                <thead>
                  <tr>
                    <th>Index</th>
                    <th>{probeResult.periods?.period1?.year || 'P1'}</th>
                    <th>{probeResult.periods?.period2?.year || 'P2'}</th>
                  </tr>
                </thead>
                <tbody className="num">
                  {['amcbi', 'amcbi_star', 'k', 'ndbi', 'nbi', 'baei', 'mndwi', 'ndvi'].map(
                    (key) => (
                      <tr key={key}>
                        <td className="txt-left">{key.toUpperCase()}</td>
                        <td>{probeResult.period1.indices[key]}</td>
                        <td>{probeResult.period2.indices[key]}</td>
                      </tr>
                    )
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {activeAcc && (
        <section className="panel">
          <div className="panel-head-row">
            <h2 className="panel-title">Accuracy &amp; Separability Assessment</h2>
            {isBenchAcc ? (
              <span className="badge badge--benchmark">Bhopal Ref</span>
            ) : (
              <span className="badge badge--cyan">Live {activeAcc.year}</span>
            )}
          </div>

          <div className="calib-banner">
            <div>
              <span className="calib-label">Recommended L2A k_min</span>
              <strong className="num calib-val">
                {activeAcc.calibration?.suggested_k_min}
              </strong>
              <span className="calib-sub num">
                {activeAcc.calibration?.separable
                  ? `Clean gap: bare soil max ${activeAcc.calibration.bare_soil_k_max} < built-up min ${activeAcc.calibration.built_up_k_min}`
                  : 'Overlap zone — conservative floor below built-up'}
              </span>
            </div>
            {onApplySuggestedKMin && activeAcc.calibration?.suggested_k_min && (
              <button
                type="button"
                className="ghost-mini-btn"
                onClick={() => onApplySuggestedKMin(activeAcc.calibration.suggested_k_min)}
              >
                <Sparkles size={11} />
                <span>Apply</span>
              </button>
            )}
          </div>

          <div className="mini-table-wrap mt-12">
            <table className="mini-table">
              <thead>
                <tr>
                  <th>Index</th>
                  <th>OA %</th>
                  <th>F1</th>
                  <th>Qty Dis.</th>
                  <th>Alloc Dis.</th>
                </tr>
              </thead>
              <tbody className="num">
                {['AMCBI', 'NBI', 'BAEI', 'NDBI'].map((idxName) => {
                  const row = activeAcc.accuracy?.[idxName]
                  if (!row) return null
                  return (
                    <tr key={idxName}>
                      <td className="txt-left">
                        <strong>{idxName}</strong>
                      </td>
                      <td>{row.overall_agreement_pct}%</td>
                      <td className={idxName === 'AMCBI' ? 'text-cyan' : ''}>
                        {row.f1_score.toFixed(2)}
                      </td>
                      <td>{row.quantity_disagreement_pct}%</td>
                      <td>{row.allocation_disagreement_pct}%</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {activeAcc.separability?.AMCBI?.bare_soil && (
            <div className="sep-grid mt-12">
              {['bare_soil', 'vegetation', 'water'].map((target) => {
                const s = activeAcc.separability.AMCBI[target]
                if (!s || s.sdi == null) return null
                return (
                  <div key={target} className="sep-pill">
                    <span className="sep-name">vs {target.replace('_', ' ')}</span>
                    <strong className="num">SDI {s.sdi}</strong>
                    <span className="num">JM {s.jd}</span>
                  </div>
                )
              })}
            </div>
          )}

          {activeAcc.accuracy?.AMCBI && (
            <div className="conf-matrix mt-12">
              <div className="conf-title">
                <FlaskConical size={12} />
                <span>AMCBI Confusion Matrix ({activeAcc.total_samples} samples)</span>
              </div>
              <div className="conf-grid num">
                <div className="conf-cell conf-cell--good">
                  <span>TP</span>
                  <strong>{activeAcc.accuracy.AMCBI.tp}</strong>
                </div>
                <div className="conf-cell conf-cell--bad">
                  <span>FP</span>
                  <strong>{activeAcc.accuracy.AMCBI.fp}</strong>
                </div>
                <div className="conf-cell conf-cell--bad">
                  <span>FN</span>
                  <strong>{activeAcc.accuracy.AMCBI.fn}</strong>
                </div>
                <div className="conf-cell conf-cell--good">
                  <span>TN</span>
                  <strong>{activeAcc.accuracy.AMCBI.tn}</strong>
                </div>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  )
}

function SpectralCurveSvg({ b1, b2, y1, y2 }) {
  const W = 340
  const H = 148
  const PAD_L = 36
  const PAD_R = 14
  const PAD_T = 16
  const PAD_B = 26

  const allVals = SPECTRAL_BANDS.flatMap((b) => [b1[b.key] ?? 0, b2[b.key] ?? 0])
  const maxY = Math.max(0.35, ...allVals) * 1.08

  const xOf = (idx) => PAD_L + (idx / (SPECTRAL_BANDS.length - 1)) * (W - PAD_L - PAD_R)
  const yOf = (val) => H - PAD_B - (val / maxY) * (H - PAD_T - PAD_B)

  const pathFor = (bands) =>
    SPECTRAL_BANDS.map((b, i) => `${i === 0 ? 'M' : 'L'} ${xOf(i)} ${yOf(bands[b.key] ?? 0)}`).join(' ')

  return (
    <div className="spectral-svg-wrap">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="6-band Sentinel-2 surface reflectance curve">
        {[0.1, 0.2, 0.3].map((t) => (
          <g key={t}>
            <line x1={PAD_L} y1={yOf(t)} x2={W - PAD_R} y2={yOf(t)} className="grid-line" />
            <text x={PAD_L - 5} y={yOf(t) + 3} textAnchor="end" className="profile-axis-tick">
              {t.toFixed(1)}
            </text>
          </g>
        ))}

        <path d={pathFor(b1)} fill="none" stroke="#ffc300" strokeWidth="2" />
        <path d={pathFor(b2)} fill="none" stroke="#00e5ff" strokeWidth="2" />

        {SPECTRAL_BANDS.map((b, i) => (
          <g key={b.key}>
            <circle cx={xOf(i)} cy={yOf(b1[b.key] ?? 0)} r="3.2" fill="#ffc300" />
            <circle cx={xOf(i)} cy={yOf(b2[b.key] ?? 0)} r="3.2" fill="#00e5ff" />
            <text x={xOf(i)} y={H - 8} textAnchor="middle" className="profile-axis-tick">
              {b.label}
            </text>
          </g>
        ))}
      </svg>
      <div className="scatter-legend">
        <span><i style={{ background: '#ffc300' }} />{y1 || 'Period 1'}</span>
        <span><i style={{ background: '#00e5ff' }} />{y2 || 'Period 2'}</span>
      </div>
    </div>
  )
}
