import { useEffect, useState } from 'react'
import { CheckCircle2, CircleSlash, ExternalLink, ShieldCheck } from 'lucide-react'
import EvidenceBadge from './EvidenceBadge'
import { fetchIntegrationsStatus, fetchSourcesRegistry } from '../api/propertyClient'

export default function SourcesView() {
  const [sources, setSources] = useState([])
  const [integrations, setIntegrations] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([fetchSourcesRegistry(), fetchIntegrationsStatus()])
      .then(([s, i]) => {
        setSources(s)
        setIntegrations(i)
      })
      .catch((err) => setError(err.message))
  }, [])

  return (
    <div className="ts-page">
      <div className="ts-page-inner">
        <div className="ts-page-head">
          <div>
            <h1 className="ts-page-title">Data Sources &amp; Trust Registry</h1>
            <p className="ts-page-sub">
              Every data layer, license, attribution, coverage limit, and optional integration requirement in TerraSight.
            </p>
          </div>
          <EvidenceBadge status="live" labelOverride="No paid keys required for core MVP" />
        </div>

        {error && <div className="ts-disclaimer">{error}</div>}

        {/* Integration Setup Checklist */}
        {integrations && (
          <section className="ts-card" aria-label="Integration checklist">
            <div className="ts-card-head">
              <span className="ts-card-label">
                <ShieldCheck size={14} color="#2dd4bf" /> Startup Integration Checklist
              </span>
              <span className="ts-sidebar-sub">Secrets stored in local .env only; never logged or committed</span>
            </div>
            <div className="ts-grid-2">
              {integrations.integrations.map((item) => (
                <div
                  key={item.id}
                  style={{
                    padding: '10px 11px',
                    borderRadius: 8,
                    background: '#091318',
                    border: '1px solid #20333c',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 4,
                  }}
                >
                  <div className="ts-card-head">
                    <strong style={{ fontSize: 12 }}>{item.name}</strong>
                    {item.configured ? (
                      <span className="ev-badge ev-badge--compact ev-badge--live">
                        <CheckCircle2 size={10} /> Configured
                      </span>
                    ) : (
                      <span className="ev-badge ev-badge--compact ev-badge--unavailable">
                        <CircleSlash size={10} /> Optional / Off
                      </span>
                    )}
                  </div>
                  <span className="ts-sidebar-sub">{item.purpose}</span>
                  {item.env_vars?.length > 0 && (
                    <span className="ts-sidebar-sub" style={{ fontFamily: 'monospace', color: '#7dd3fc' }}>
                      Env: {item.env_vars.join(', ')}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Source Governance Registry */}
        <section className="ts-grid-2" aria-label="Data source cards">
          {sources.map((src) => (
            <article key={src.id} className="ts-card">
              <div className="ts-card-head">
                <div>
                  <h2 style={{ margin: 0, fontSize: 13.5 }}>{src.name}</h2>
                  <span className="ts-sidebar-sub">{src.category}</span>
                </div>
                <EvidenceBadge status={src.status === 'configured' ? 'live' : src.status} compact />
              </div>
              <div className="ts-card-foot" style={{ gap: 4 }}>
                <span><strong style={{ color: '#cbd5e1' }}>License:</strong> {src.license}</span>
                <span><strong style={{ color: '#cbd5e1' }}>Attribution:</strong> {src.attribution}</span>
                <span><strong style={{ color: '#cbd5e1' }}>Refresh:</strong> {src.refresh}</span>
                <span><strong style={{ color: '#cbd5e1' }}>Coverage:</strong> {src.coverage}</span>
                <span style={{ color: '#fcd34d' }}><strong>Limitations:</strong> {src.limitations}</span>
              </div>
              {src.terms_url && (
                <a
                  href={src.terms_url}
                  target="_blank"
                  rel="noreferrer"
                  className="ts-btn ts-btn--sm"
                  style={{ alignSelf: 'flex-start', marginTop: 4 }}
                >
                  Provider Terms <ExternalLink size={10} />
                </a>
              )}
            </article>
          ))}
        </section>
      </div>
    </div>
  )
}
