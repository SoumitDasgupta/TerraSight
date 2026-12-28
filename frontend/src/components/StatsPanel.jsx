import { CheckCircle2, Info, ShieldAlert } from 'lucide-react'

export default function StatsPanel({ stats, aoiKm2, periods, isBenchmark }) {
  const growth = stats.net_change_pct
  const before = periods?.period1
  const after = periods?.period2

  const p1Share = aoiKm2 > 0 ? Math.min(100, (stats.built_up_km2_period1 / aoiKm2) * 100) : 0
  const p2Share = aoiKm2 > 0 ? Math.min(100, (stats.built_up_km2_period2 / aoiKm2) * 100) : 0
  const coeffEntries = Object.entries(stats.normalization_coefficients || {})

  return (
    <section className="panel results-enter">
      <div className="panel-head-row">
        <h2 className="panel-title">Built-up Change Summary</h2>
        {isBenchmark && <span className="badge badge--benchmark">Validated Reference</span>}
      </div>

      <div className="headline">
        <span className="headline-value">
          {growth === null ? 'n/a' : `${growth > 0 ? '+' : ''}${growth}%`}
        </span>
        <div className="headline-stack">
          <span className="headline-label">net built-up area</span>
          <span className="headline-sub">
            {before && after ? `${before.year} → ${after.year} · ` : ''}
            {aoiKm2} km² AOI
          </span>
        </div>
      </div>

      <div className="footprint-bars" aria-label="Before and after built-up footprint relative to AOI">
        <div className="footprint-row">
          <span className="footprint-lbl">
            <span className="stat-chip chip--before" />
            {before ? before.year : 'Before'}
          </span>
          <div className="footprint-track">
            <div className="footprint-fill footprint-fill--before" style={{ width: `${p1Share}%` }} />
          </div>
          <span className="footprint-num num">{stats.built_up_km2_period1} km²</span>
        </div>
        <div className="footprint-row">
          <span className="footprint-lbl">
            <span className="stat-chip chip--after" />
            {after ? after.year : 'After'}
          </span>
          <div className="footprint-track">
            <div className="footprint-fill footprint-fill--after" style={{ width: `${p2Share}%` }} />
          </div>
          <span className="footprint-num num">{stats.built_up_km2_period2} km²</span>
        </div>
      </div>

      <dl className="stats">
        <div className="stat">
          <dt>Net change</dt>
          <dd>
            {stats.net_change_km2 > 0 ? '+' : ''}
            {stats.net_change_km2} km²
          </dd>
        </div>
        <div className="stat">
          <dt>
            <span className="stat-chip chip--gain" />
            Confident new built-up
          </dt>
          <dd className="stat-value--gain">{stats.gain_km2} km²</dd>
        </div>
        <div className="stat">
          <dt>
            <span className="stat-chip chip--instability" />
            No longer detected (instability)
          </dt>
          <dd className="stat-value--loss">{stats.loss_km2} km²</dd>
        </div>
        <div className="stat">
          <dt>Unfiltered raw churn</dt>
          <dd>
            +{stats.gain_km2_unfiltered} / −{stats.loss_km2_unfiltered} km²
          </dd>
        </div>
        {stats.scene_counts?.period1 != null && (
          <div className="stat">
            <dt>Sentinel-2 scenes composited</dt>
            <dd>
              {stats.scene_counts.period1} ({before?.year}) · {stats.scene_counts.period2} ({after?.year})
            </dd>
          </div>
        )}
      </dl>

      {coeffEntries.length > 0 && (
        <div className="norm-card">
          <div className="norm-head">
            <CheckCircle2 size={13} className="text-cyan" />
            <span>PIF Radiometric Normalisation ({before?.year} → {after?.year})</span>
          </div>
          <div className="norm-grid">
            {coeffEntries.map(([band, c]) => (
              <div key={band} className="norm-pill num">
                <strong>{band}</strong>
                <span>
                  ×{Number(c.gain).toFixed(3)} {c.offset >= 0 ? '+' : ''}
                  {Number(c.offset).toFixed(4)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="confidence">
        <div className="confidence-head">
          <span className="confidence-title">
            <ShieldAlert size={13} />
            <span>Reliability &amp; Error Diagnostics</span>
          </span>
          <span className="confidence-figure num">
            {stats.change_filtered_pct != null ? `${stats.change_filtered_pct}% rejected` : 'Filtered'}
          </span>
        </div>
        <p>
          Read <strong>net change</strong> as the growth figure. Confident gain requires a pixel to
          clear both bounds by ±{stats.change_confidence_margin} in patches ≥{' '}
          {stats.min_change_unit_m2?.toLocaleString()} m².
        </p>
        {stats.loss_is_error_estimate && (
          <p>
            Buildings rarely vanish; the {stats.loss_km2} km² &ldquo;no longer detected&rdquo;
            measures inter-composite classifier disagreement rather than demolition.
          </p>
        )}
        {stats.radiometrically_normalised && (
          <p className="norm-note">
            <Info size={12} />
            <span>
              Earlier composite normalised onto later radiometric scale (closes ~45% of Sen2Cor
              baseline drift; treat figure as upper bound).
            </span>
          </p>
        )}
      </div>
    </section>
  )
}
