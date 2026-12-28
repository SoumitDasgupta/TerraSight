import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, Download, Printer, RefreshCw } from 'lucide-react'
import EvidenceBadge from './EvidenceBadge'
import { compareProperties, getPropertiesCsvUrl } from '../api/propertyClient'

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

export default function CompareView({ properties, profiles }) {
  const [selectedIds, setSelectedIds] = useState(() => {
    const shortlisted = properties.filter((p) => p.shortlisted).map((p) => p.id)
    if (shortlisted.length >= 2) return shortlisted.slice(0, 4)
    return properties.slice(0, 3).map((p) => p.id)
  })
  const [profileId, setProfileId] = useState('family_living')
  const [targetBudget, setTargetBudget] = useState('15000000')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const runCompare = useCallback(async () => {
    if (selectedIds.length < 2) {
      setData(null)
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await compareProperties({
        property_ids: selectedIds,
        profile_id: profileId,
        target_budget: targetBudget ? Number(targetBudget) : null,
        fetch_live_pois: false,
      })
      setData(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [selectedIds, profileId, targetBudget])

  useEffect(() => {
    runCompare()
  }, [runCompare])

  const toggleId = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 6 ? [...prev, id] : prev
    )
  }

  const factors = data?.items?.[0]?.score?.factors || []

  return (
    <div className="ts-page">
      <div className="ts-page-inner">
        <div className="ts-page-head">
          <div>
            <h1 className="ts-page-title">Compare &amp; Shortlist</h1>
            <p className="ts-page-sub">
              Side-by-side trade-off matrix showing factor bars, evidence coverage, and honest unknowns — no misleading single &ldquo;winner&rdquo; badge.
            </p>
          </div>
          <div className="no-print" style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <select
              className="ts-select"
              style={{ width: 190 }}
              aria-label="Comparison profile"
              value={profileId}
              onChange={(e) => setProfileId(e.target.value)}
            >
              {profiles.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <input
              className="ts-input"
              style={{ width: 150 }}
              type="number"
              aria-label="Target budget"
              placeholder="Target budget"
              value={targetBudget}
              onChange={(e) => setTargetBudget(e.target.value)}
            />
            <button type="button" className="ts-btn ts-btn--primary" onClick={runCompare} disabled={loading}>
              <RefreshCw size={12} /> {loading ? 'Updating…' : 'Refresh'}
            </button>
            <button type="button" className="ts-btn" onClick={() => window.print()}>
              <Printer size={12} /> Print PDF
            </button>
            <a className="ts-btn" href={getPropertiesCsvUrl()} download>
              <Download size={12} /> CSV
            </a>
          </div>
        </div>

        {/* Candidate selector chips */}
        <div className="ts-card no-print">
          <span className="ts-card-label">Select 2–6 candidates to compare ({selectedIds.length} selected)</span>
          <div className="ts-pill-row">
            {properties.map((p) => {
              const on = selectedIds.includes(p.id)
              return (
                <button
                  key={p.id}
                  type="button"
                  className={`ts-chip ${on ? 'ts-chip--active' : ''}`}
                  onClick={() => toggleId(p.id)}
                >
                  {p.name}
                  <EvidenceBadge status={p.data_source} compact />
                </button>
              )
            })}
          </div>
        </div>

        {error && (
          <div className="ts-disclaimer" role="alert">
            <AlertTriangle size={14} /> {error}
          </div>
        )}

        {selectedIds.length < 2 && (
          <div className="ts-alert-info">Select at least 2 properties above to generate a trade-off comparison.</div>
        )}

        {data && (
          <>
            {/* Accessible responsive table with sticky headers */}
            <div tabIndex={0} role="region" aria-label="Property comparison matrix" className="ts-table-wrap">
              <table className="ts-table">
                <thead>
                  <tr>
                    <th scope="col">Dimension / Metric</th>
                    {data.items.map(({ property }) => (
                      <th key={property.id} scope="col">
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                          <span style={{ color: '#eaf2f0', fontSize: 13 }}>{property.name}</span>
                          <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                            <EvidenceBadge status={property.data_source} compact />
                            {property.shortlisted && <span className="ev-badge ev-badge--compact ev-badge--live">Shortlisted</span>}
                          </div>
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <th scope="row">Price / Area</th>
                    {data.items.map(({ property }) => (
                      <td key={property.id}>
                        <strong>{formatMoney(property.price, property.currency)}</strong>
                        <div className="ts-sidebar-sub">
                          {property.area_sqft ? `${Number(property.area_sqft).toLocaleString()} sq ft` : 'Area unknown'}
                          {property.price_per_sqft ? ` · ₹${Math.round(property.price_per_sqft).toLocaleString()}/sf` : ''}
                        </div>
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <th scope="row">Suitability Score</th>
                    {data.items.map(({ property, score }) => (
                      <td key={property.id}>
                        <strong style={{ fontSize: 17 }}>
                          {score.overall_score != null ? `${Math.round(score.overall_score)}/100` : 'Unscored'}
                        </strong>
                        <div className="ts-meter" style={{ marginTop: 5 }}>
                          <div
                            className={`ts-meter-fill ${score.overall_score == null ? 'ts-meter-fill--unknown' : score.overall_score < 60 ? 'ts-meter-fill--warn' : ''}`}
                            style={{ width: `${score.overall_score ?? 0}%` }}
                          />
                        </div>
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <th scope="row">Evidence Coverage</th>
                    {data.items.map(({ property, score }) => (
                      <td key={property.id}>
                        <strong>{Math.round(score.coverage_pct)}%</strong>
                        <div className="ts-sidebar-sub">
                          {score.unknown_count} of {score.total_factors} factors unknown
                        </div>
                      </td>
                    ))}
                  </tr>
                  {factors.map((baseFactor) => (
                    <tr key={baseFactor.id}>
                      <th scope="row">
                        <div>{baseFactor.label}</div>
                        <div className="ts-sidebar-sub">Weight {Math.round(baseFactor.weight_pct)}%</div>
                      </th>
                      {data.items.map(({ property, score }) => {
                        const f = score.factors.find((x) => x.id === baseFactor.id)
                        return (
                          <td key={property.id}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                              <strong>{f?.score != null ? `${Math.round(f.score)}/100` : 'Unknown'}</strong>
                              <EvidenceBadge status={f?.status || 'unavailable'} compact />
                            </div>
                            <div className="ts-meter">
                              <div
                                className={`ts-meter-fill ${f?.score == null ? 'ts-meter-fill--unknown' : f.score < 60 ? 'ts-meter-fill--warn' : ''}`}
                                style={{ width: `${f?.score ?? 0}%` }}
                              />
                            </div>
                            <div className="ts-sidebar-sub" style={{ marginTop: 4 }}>{f?.evidence}</div>
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="ts-card">
              <strong style={{ fontSize: 13 }}>Key Trade-offs Observed</strong>
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, lineHeight: 1.6, color: '#cbd5e1' }}>
                {data.tradeoffs.map((t, i) => (
                  <li key={i}>{t}</li>
                ))}
              </ul>
            </div>

            <div className="ts-disclaimer">
              <AlertTriangle size={14} style={{ flexShrink: 0 }} />
              <span>{data.disclaimer}</span>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
