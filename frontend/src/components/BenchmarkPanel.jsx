const INDEX_COLORS = {
  AMCBI: '#00e5ff',
  NDBI: '#f97316',
  NBI: '#a855f7',
  BAEI: '#ec4899',
}

const SCATTER_COLORS = {
  built_up: '#00e5ff',
  bare_soil: '#f59e0b',
  vegetation: '#22c55e',
  water: '#1d7fe0',
}

export default function BenchmarkPanel({ indexComparison, paperBenchmark, kMin = 0.42 }) {
  const items = indexComparison?.items || []
  const maxKm2 = Math.max(...items.map((i) => Math.max(i.built_up_km2_period1, i.built_up_km2_period2)), 1)
  const scatter = paperBenchmark?.accuracy_evaluation?.scatter || []
  const table3 = paperBenchmark?.table3_sites || []
  const errorFloors = paperBenchmark?.bhopal_error_floors || []

  return (
    <div className="drawer-stack">
      <section className="panel">
        <h2 className="panel-title">Live Multi-Index Benchmark (AMCBI vs NDBI / NBI / BAEI)</h2>
        {items.length === 0 ? (
          <p className="hint">
            Enable <strong>Benchmark vs NDBI, NBI &amp; BAEI</strong> in Configure and run an
            analysis to compare bare-soil overestimation over your exact AOI.
          </p>
        ) : (
          <div className="bench-list">
            {items.map((item) => {
              const color = INDEX_COLORS[item.index] || '#00e5ff'
              const w1 = Math.min(100, (item.built_up_km2_period1 / maxKm2) * 100)
              const w2 = Math.min(100, (item.built_up_km2_period2 / maxKm2) * 100)
              return (
                <div key={item.index} className="bench-card">
                  <div className="bench-head">
                    <div className="bench-name">
                      <span className="swatch" style={{ background: color }} />
                      <strong>{item.index}</strong>
                      <span className="bench-thresh num">{item.threshold}</span>
                    </div>
                    <span className="bench-pct num">
                      {item.net_change_pct != null
                        ? `${item.net_change_pct > 0 ? '+' : ''}${item.net_change_pct}%`
                        : 'n/a'}
                    </span>
                  </div>
                  <div className="bench-bars">
                    <div className="bench-bar-track">
                      <div
                        className="bench-bar-p1"
                        style={{ width: `${w1}%`, background: color, opacity: 0.45 }}
                      />
                    </div>
                    <div className="bench-bar-track">
                      <div className="bench-bar-p2" style={{ width: `${w2}%`, background: color }} />
                    </div>
                  </div>
                  <div className="bench-foot num">
                    <span>
                      {item.built_up_km2_period1} → {item.built_up_km2_period2} km²
                    </span>
                    {item.excess_vs_amcbi_km2 > 0 && (
                      <span className="text-amber">
                        +{item.excess_vs_amcbi_km2} km² outside AMCBI
                      </span>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </section>

      {scatter.length > 0 && (
        <section className="panel">
          <h2 className="panel-title">Blue vs SWIR1 Decision Space (k = Blue / SWIR1)</h2>
          <ScatterKPlot scatter={scatter} kMin={kMin} />
          <p className="hint">
            Built-up surfaces cluster near <code>k ≥ {kMin.toFixed(2)}</code> on Sentinel-2 L2A;
            bare soil falls below the amber line (<code>k &lt; 0.42</code>) and is eliminated by
            Eq. 3. Notice the paper&rsquo;s TOA-calibrated <code>k = 0.60</code> (dashed) cuts
            through genuine L2A urban cores.
          </p>
        </section>
      )}

      {table3.length > 0 && (
        <section className="panel">
          <h2 className="panel-title">Published 6-Site Validation (Smitha et al. 2026, Table 3)</h2>
          <div className="mini-table-wrap">
            <table className="mini-table">
              <thead>
                <tr>
                  <th>Site</th>
                  <th>AMCBI OA</th>
                  <th>AMCBI F1</th>
                  <th>NBI F1</th>
                  <th>NDBI F1</th>
                  <th>BAEI F1</th>
                </tr>
              </thead>
              <tbody className="num">
                {table3.map((row) => (
                  <tr key={row.site}>
                    <td className="txt-left">{row.site}</td>
                    <td>{row.amcbi_oa}%</td>
                    <td className="text-cyan">{row.amcbi_f1.toFixed(2)}</td>
                    <td>{row.nbi_f1.toFixed(2)}</td>
                    <td>{row.ndbi_f1.toFixed(2)}</td>
                    <td>{row.baei_f1.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {errorFloors.length > 0 && (
        <section className="panel">
          <h2 className="panel-title">Measured Bhopal Stability Error Floors</h2>
          <div className="zone-table">
            {errorFloors.map((row) => (
              <div key={row.test} className="floor-row">
                <div>
                  <div className="zone-label">{row.test}</div>
                  <div className="floor-sub">True change: {row.true_change}</div>
                </div>
                <span className="num text-amber">{row.reported}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

function ScatterKPlot({ scatter, kMin }) {
  const W = 360
  const H = 200
  const PAD_L = 38
  const PAD_R = 14
  const PAD_T = 14
  const PAD_B = 30
  const maxRef = 0.40

  const xOf = (swir1) => PAD_L + (Math.min(maxRef, Math.max(0, swir1)) / maxRef) * (W - PAD_L - PAD_R)
  const yOf = (blue) => H - PAD_B - (Math.min(maxRef, Math.max(0, blue)) / maxRef) * (H - PAD_T - PAD_B)

  // k = Blue / SWIR1  =>  Blue = k * SWIR1
  const lineEnd = (k) => {
    const swirAtMaxBlue = maxRef / k
    const s = Math.min(maxRef, swirAtMaxBlue)
    return { x: xOf(s), y: yOf(k * s) }
  }
  const kMinEnd = lineEnd(kMin)
  const kPaperEnd = lineEnd(0.6)
  const kMaxEnd = lineEnd(1.0)

  return (
    <div className="scatter-wrap">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Blue vs SWIR1 reflectance scatter plot">
        {[0.1, 0.2, 0.3, 0.4].map((tick) => (
          <g key={tick}>
            <line x1={xOf(tick)} y1={PAD_T} x2={xOf(tick)} y2={H - PAD_B} className="grid-line" />
            <line x1={PAD_L} y1={yOf(tick)} x2={W - PAD_R} y2={yOf(tick)} className="grid-line" />
            <text x={xOf(tick)} y={H - 12} textAnchor="middle" className="profile-axis-tick">
              {tick.toFixed(1)}
            </text>
            <text x={PAD_L - 6} y={yOf(tick) + 3} textAnchor="end" className="profile-axis-tick">
              {tick.toFixed(1)}
            </text>
          </g>
        ))}

        {/* Constraint wedge between k_min and k_max=1.0 */}
        <polygon
          points={`${xOf(0)},${yOf(0)} ${kMinEnd.x},${kMinEnd.y} ${xOf(maxRef)},${yOf(maxRef)} ${kMaxEnd.x},${kMaxEnd.y}`}
          fill="#00e5ff"
          opacity="0.06"
        />

        <line
          x1={xOf(0)}
          y1={yOf(0)}
          x2={kMinEnd.x}
          y2={kMinEnd.y}
          stroke="#ffc300"
          strokeWidth="1.5"
        />
        <line
          x1={xOf(0)}
          y1={yOf(0)}
          x2={kPaperEnd.x}
          y2={kPaperEnd.y}
          stroke="#ff2d2d"
          strokeWidth="1.2"
          strokeDasharray="4 3"
        />
        <line
          x1={xOf(0)}
          y1={yOf(0)}
          x2={kMaxEnd.x}
          y2={kMaxEnd.y}
          stroke="#1d7fe0"
          strokeWidth="1.2"
          strokeDasharray="2 3"
        />

        {scatter.map((pt, idx) => (
          <circle
            key={idx}
            cx={xOf(pt.swir1)}
            cy={yOf(pt.blue)}
            r={4.2}
            fill={SCATTER_COLORS[pt.label] || '#e6ece9'}
            stroke="#070d10"
            strokeWidth="1.2"
          >
            <title>
              {pt.name || pt.label} · Blue {pt.blue} / SWIR1 {pt.swir1} (k={pt.k})
            </title>
          </circle>
        ))}

        <text x={W / 2 + 10} y={H - 1} textAnchor="middle" className="profile-axis-tick">
          SWIR1 Reflectance (B11)
        </text>
        <text
          x={11}
          y={H / 2}
          textAnchor="middle"
          transform={`rotate(-90 11 ${H / 2})`}
          className="profile-axis-tick"
        >
          Blue (B2)
        </text>
      </svg>

      <div className="scatter-legend">
        <span><i style={{ background: '#00e5ff' }} />Built-up</span>
        <span><i style={{ background: '#f59e0b' }} />Bare soil</span>
        <span><i style={{ background: '#22c55e' }} />Vegetation</span>
        <span><i style={{ background: '#1d7fe0' }} />Water</span>
        <span className="num">k_min={kMin.toFixed(2)}</span>
      </div>
    </div>
  )
}
