import { useState } from 'react'

const VIEW_W = 360
const VIEW_H = 142
const WATER_W = 18
const PLOT_L = WATER_W + 10
const PLOT_R = VIEW_W - 8
const PLOT_T = 22
const PLOT_B = 108
const AXIS_Y = 132

const AXIS_TICKS = ['0', '500 m', '1 km', '2 km']

export default function WetlandPanel({ wetland }) {
  const { rings, water, has_water = true } = wetland
  const [hoveredIdx, setHoveredIdx] = useState(null)

  if (!has_water && water.area_km2_period1 === 0 && water.area_km2_period2 === 0) {
    return (
      <section className="panel">
        <h2 className="panel-title">Shoreline Encroachment Gradient</h2>
        <div className="verdict">
          No open water body ≥ 200 contiguous pixels (~2 ha) was detected by MNDWI inside this AOI,
          so shoreline distance rings cannot be computed.
        </div>
      </section>
    )
  }

  const values = rings.map((ring) => ring.growth_pct ?? 0)
  const maxValue = Math.max(...values, 1)
  const minValue = Math.min(...values, 0)
  const span = maxValue - minValue || 1

  const bandWidth = (PLOT_R - PLOT_L) / rings.length
  const yOf = (value) => PLOT_B - ((value - minValue) / span) * (PLOT_B - PLOT_T)
  const zeroY = yOf(0)

  const step = []
  const area = [`M ${PLOT_L} ${zeroY}`]
  rings.forEach((ring, index) => {
    const x0 = PLOT_L + index * bandWidth
    const x1 = x0 + bandWidth
    const y = yOf(ring.growth_pct ?? 0)
    step.push(`${index === 0 ? 'M' : 'L'} ${x0} ${y}`, `L ${x1} ${y}`)
    area.push(`L ${x0} ${y}`, `L ${x1} ${y}`)
  })
  area.push(`L ${PLOT_R} ${zeroY} Z`)

  const inner = rings[0]
  const outer = rings[rings.length - 1]
  const encroaching =
    inner.growth_pct !== null &&
    outer.growth_pct !== null &&
    inner.growth_pct > outer.growth_pct

  const activeRing = hoveredIdx !== null ? rings[hoveredIdx] : null

  return (
    <section className="panel results-enter">
      <h2 className="panel-title">Growth by Distance from Shoreline</h2>

      <div className="profile">
        <svg viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} role="img" aria-label={profileSummary(rings)}>
          <defs>
            <linearGradient id="waterEdgeGrad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#1d7fe0" stopOpacity="0.85" />
              <stop offset="100%" stopColor="#1d7fe0" stopOpacity="0.2" />
            </linearGradient>
          </defs>

          <rect
            x="0"
            y={PLOT_T}
            width={WATER_W}
            height={PLOT_B - PLOT_T}
            fill="url(#waterEdgeGrad)"
            rx="2"
          />

          {rings.map((ring, index) => {
            const x = PLOT_L + index * bandWidth
            const active = hoveredIdx === index
            return (
              <g
                key={ring.index}
                onMouseEnter={() => setHoveredIdx(index)}
                onMouseLeave={() => setHoveredIdx(null)}
                style={{ cursor: 'pointer' }}
              >
                <rect
                  x={x}
                  y={PLOT_T}
                  width={bandWidth}
                  height={PLOT_B - PLOT_T}
                  fill={active ? 'rgba(0, 229, 255, 0.08)' : 'transparent'}
                />
                <line className="profile-tick" x1={x} y1={PLOT_T} x2={x} y2={PLOT_B} />
              </g>
            )
          })}

          <line className="profile-zero" x1={PLOT_L} y1={zeroY} x2={PLOT_R} y2={zeroY} />
          <path className="profile-fill" d={area.join(' ')} />
          <path className="profile-step" d={step.join(' ')} />

          {rings.map((ring, index) => {
            const value = ring.growth_pct ?? 0
            const y = yOf(value)
            return (
              <text
                key={ring.index}
                className="profile-value"
                x={PLOT_L + index * bandWidth + bandWidth / 2}
                y={value >= 0 ? y - 6 : y + 13}
                textAnchor="middle"
              >
                {formatGrowth(ring.growth_pct)}
              </text>
            )
          })}

          {AXIS_TICKS.slice(0, rings.length).map((tick, index) => (
            <text
              key={tick}
              className="profile-axis-tick"
              x={PLOT_L + index * bandWidth}
              y={AXIS_Y}
            >
              {tick}
            </text>
          ))}
        </svg>
      </div>

      {activeRing && (
        <div className="hover-strip num">
          <span>{activeRing.label}</span>
          <span>
            {activeRing.built_up_km2_period1} → {activeRing.built_up_km2_period2} km²
          </span>
          <span>{activeRing.built_up_share_period2_pct}% saturated</span>
        </div>
      )}

      <div className="zone-table">
        <div className="zone-table-head">
          <span>Zone</span>
          <span>Built P1 → P2</span>
          <span>Share</span>
          <span>Growth</span>
        </div>
        {rings.map((ring, idx) => (
          <div
            key={ring.index}
            className={`zone-row-rich ${hoveredIdx === idx ? 'zone-row-rich--active' : ''}`}
            onMouseEnter={() => setHoveredIdx(idx)}
            onMouseLeave={() => setHoveredIdx(null)}
          >
            <span className="zone-label">{ring.label}</span>
            <span className="num zone-sub">
              {ring.built_up_km2_period1} → {ring.built_up_km2_period2}
            </span>
            <span className="num zone-sub">
              {ring.built_up_share_period2_pct != null ? `${ring.built_up_share_period2_pct}%` : '—'}
            </span>
            <span
              className={
                (ring.growth_pct ?? 0) < 0
                  ? 'zone-growth zone-growth--down'
                  : 'zone-growth zone-growth--up'
              }
            >
              {formatGrowth(ring.growth_pct)}
            </span>
          </div>
        ))}
      </div>

      <p className={encroaching ? 'verdict verdict--warn' : 'verdict'}>
        {encroaching
          ? 'Growth is highest nearest the water. Urban development is concentrating along the shoreline margin.'
          : 'Growth rises outward with distance from the shoreline — lowest in the 0–500 m buffer despite available land.'}
      </p>

      <h3 className="panel-title mt-16">Open Water Extent (MNDWI)</h3>
      <dl className="stats">
        <div className="stat">
          <dt>Before</dt>
          <dd>{water.area_km2_period1} km²</dd>
        </div>
        <div className="stat">
          <dt>After</dt>
          <dd>{water.area_km2_period2} km²</dd>
        </div>
        <div className="stat">
          <dt>Surface swing</dt>
          <dd>
            {water.change_km2 > 0 ? '+' : ''}
            {water.change_km2} km²
            {water.change_pct !== null ? ` (${water.change_pct}%)` : ''}
          </dd>
        </div>
      </dl>

      <p className="hint">
        MNDWI captures standing lake surface on composite dates; seasonal monsoon recharge swings
        lake level rather than signifying wetland expansion.
      </p>
    </section>
  )
}

function formatGrowth(value) {
  if (value === null || value === undefined) return 'n/a'
  return `${value > 0 ? '+' : ''}${value}%`
}

function profileSummary(rings) {
  const parts = rings.map((ring) => `${ring.label}: ${formatGrowth(ring.growth_pct)}`)
  return `Built-up growth by distance from water. ${parts.join('. ')}.`
}
