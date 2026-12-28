import { useState } from 'react'
import { TrendingUp } from 'lucide-react'

export default function TimeseriesPanel({ timeseries, loading, onRunTimeseries, hasAoi }) {
  const [hoverIdx, setHoverIdx] = useState(null)

  if (!timeseries) {
    return (
      <section className="panel">
        <h2 className="panel-title">Multi-Year Urban Trajectory</h2>
        <p className="hint">
          Run a multi-year trajectory to compute built-up area, annual YoY deltas, and water
          surface dynamics across every consecutive completed dry season simultaneously.
        </p>
        <button
          type="button"
          className="run-button"
          onClick={onRunTimeseries}
          disabled={!hasAoi || loading}
        >
          <TrendingUp size={14} />
          <span>{loading ? 'Computing multi-year stack…' : 'Run Multi-Year Trajectory'}</span>
        </button>
      </section>
    )
  }

  const series = timeseries.series || []
  const W = 360
  const H = 175
  const PAD_L = 42
  const PAD_R = 14
  const PAD_T = 18
  const PAD_B = 28

  const vals = series.map((s) => s.built_up_km2)
  const minVal = Math.max(0, Math.min(...vals) * 0.88)
  const maxVal = Math.max(...vals, minVal + 1) * 1.05
  const span = maxVal - minVal || 1

  const xOf = (idx) =>
    series.length <= 1
      ? PAD_L
      : PAD_L + (idx / (series.length - 1)) * (W - PAD_L - PAD_R)
  const yOf = (val) => H - PAD_B - ((val - minVal) / span) * (H - PAD_T - PAD_B)

  const linePts = series.map((pt, idx) => `${idx === 0 ? 'M' : 'L'} ${xOf(idx)} ${yOf(pt.built_up_km2)}`)
  const areaPts = [
    `M ${xOf(0)} ${H - PAD_B}`,
    ...series.map((pt, idx) => `L ${xOf(idx)} ${yOf(pt.built_up_km2)}`),
    `L ${xOf(series.length - 1)} ${H - PAD_B} Z`,
  ]

  const first = series[0]
  const last = series[series.length - 1]
  const active = hoverIdx !== null ? series[hoverIdx] : last

  return (
    <div className="drawer-stack">
      <section className="panel results-enter">
        <div className="panel-head-row">
          <h2 className="panel-title">Built-up Trajectory ({first?.year}–{last?.year})</h2>
          <span className="badge num">Ref {timeseries.reference_year}</span>
        </div>

        <div className="ts-hero">
          <div>
            <span className="headline-value num" style={{ fontSize: '30px' }}>
              {last?.cumulative_growth_pct != null
                ? `${last.cumulative_growth_pct > 0 ? '+' : ''}${last.cumulative_growth_pct}%`
                : 'n/a'}
            </span>
            <span className="headline-sub" style={{ display: 'block', marginTop: '4px' }}>
              {first?.built_up_km2} → {last?.built_up_km2} km² across {series.length} seasons
            </span>
          </div>
        </div>

        <div className="ts-chart-wrap">
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Multi-year built-up area trajectory">
            <defs>
              <linearGradient id="tsAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#00e5ff" stopOpacity="0.32" />
                <stop offset="100%" stopColor="#00e5ff" stopOpacity="0.02" />
              </linearGradient>
            </defs>

            {[minVal, (minVal + maxVal) / 2, maxVal].map((tick, idx) => (
              <g key={idx}>
                <line x1={PAD_L} y1={yOf(tick)} x2={W - PAD_R} y2={yOf(tick)} className="grid-line" />
                <text x={PAD_L - 6} y={yOf(tick) + 3} textAnchor="end" className="profile-axis-tick">
                  {tick.toFixed(1)}
                </text>
              </g>
            ))}

            <path d={areaPts.join(' ')} fill="url(#tsAreaGrad)" />
            <path d={linePts.join(' ')} fill="none" stroke="#00e5ff" strokeWidth="2.2" />

            {series.map((pt, idx) => {
              const cx = xOf(idx)
              const cy = yOf(pt.built_up_km2)
              const isHover = hoverIdx === idx
              return (
                <g
                  key={pt.year}
                  onMouseEnter={() => setHoverIdx(idx)}
                  onMouseLeave={() => setHoverIdx(null)}
                  style={{ cursor: 'pointer' }}
                >
                  <line
                    x1={cx}
                    y1={PAD_T}
                    x2={cx}
                    y2={H - PAD_B}
                    stroke={isHover ? 'rgba(0,229,255,0.4)' : 'transparent'}
                    strokeDasharray="3 3"
                  />
                  <circle
                    cx={cx}
                    cy={cy}
                    r={isHover ? 5.5 : 3.8}
                    fill={isHover ? '#ffc300' : '#00e5ff'}
                    stroke="#070d10"
                    strokeWidth="1.5"
                  />
                  <text x={cx} y={H - 10} textAnchor="middle" className="profile-axis-tick">
                    {String(pt.year).slice(-2)}
                  </text>
                </g>
              )
            })}
          </svg>
        </div>

        {active && (
          <div className="hover-strip num">
            <strong>{active.year}</strong>
            <span>{active.built_up_km2} km²</span>
            <span>{active.built_up_share_pct}% AOI</span>
            <span>{active.scene_count} scenes</span>
          </div>
        )}

        <div className="mini-table-wrap mt-12">
          <table className="mini-table">
            <thead>
              <tr>
                <th>Year</th>
                <th>Built (km²)</th>
                <th>YoY Δ</th>
                <th>Cumul.</th>
                {series[0]?.water_km2 != null && <th>Water</th>}
              </tr>
            </thead>
            <tbody className="num">
              {series.map((pt, idx) => (
                <tr
                  key={pt.year}
                  className={hoverIdx === idx ? 'row-active' : ''}
                  onMouseEnter={() => setHoverIdx(idx)}
                  onMouseLeave={() => setHoverIdx(null)}
                >
                  <td className="txt-left">{pt.year}</td>
                  <td>{pt.built_up_km2}</td>
                  <td className={pt.yoy_change_km2 >= 0 ? 'text-cyan' : 'text-amber'}>
                    {idx === 0 ? '—' : `${pt.yoy_change_km2 > 0 ? '+' : ''}${pt.yoy_change_km2}`}
                  </td>
                  <td>
                    {pt.cumulative_growth_pct != null
                      ? `${pt.cumulative_growth_pct > 0 ? '+' : ''}${pt.cumulative_growth_pct}%`
                      : '—'}
                  </td>
                  {pt.water_km2 != null && <td>{pt.water_km2}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
