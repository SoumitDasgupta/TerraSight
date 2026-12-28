import { useState } from 'react'
import { BarChart3, Crosshair, Maximize2, Minimize2, PieChart, TrendingUp, X } from 'lucide-react'
import StatsPanel from './StatsPanel'
import WetlandPanel from './WetlandPanel'
import BenchmarkPanel from './BenchmarkPanel'
import TimeseriesPanel from './TimeseriesPanel'
import ProbeAndAccuracyPanel from './ProbeAndAccuracyPanel'

const TABS = [
  { id: 'overview', label: 'Overview', icon: PieChart },
  { id: 'benchmark', label: 'Index Lab', icon: BarChart3 },
  { id: 'trajectory', label: 'Trajectory', icon: TrendingUp },
  { id: 'probe', label: 'Probe & Acc', icon: Crosshair },
]

export default function AnalyticsDrawer({
  activeTab,
  onTabChange,
  result,
  history,
  activeHistoryId,
  onSelectHistory,
  paperBenchmark,
  timeseries,
  tsLoading,
  onRunTimeseries,
  probeResult,
  probeLoading,
  accuracyResult,
  hasAoi,
  kMin,
  onEnterProbeMode,
  onApplySuggestedKMin,
  onClose,
}) {
  const [expanded, setExpanded] = useState(false)

  return (
    <aside className={`drawer ${expanded ? 'drawer--expanded' : ''}`}>
      <div className="drawer-header">
        <div className="drawer-tabs" role="tablist" aria-label="Analytical views">
          {TABS.map((t) => {
            const Icon = t.icon
            return (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={activeTab === t.id}
                className={`drawer-tab ${activeTab === t.id ? 'drawer-tab--active' : ''}`}
                onClick={() => onTabChange(t.id)}
              >
                <Icon size={13} />
                <span>{t.label}</span>
              </button>
            )
          })}
        </div>

        <div className="drawer-actions">
          <button
            type="button"
            className="icon-mini-btn"
            onClick={() => setExpanded((v) => !v)}
            title={expanded ? 'Compact drawer' : 'Expand analytics drawer'}
            aria-label={expanded ? 'Compact drawer' : 'Expand analytics drawer'}
          >
            {expanded ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
          </button>
          <button
            type="button"
            className="icon-mini-btn"
            onClick={onClose}
            title="Close analytics drawer"
            aria-label="Close analytics drawer"
          >
            <X size={15} />
          </button>
        </div>
      </div>

      {history && history.length > 1 && (
        <div className="history-strip" aria-label="Session runs">
          {history.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`history-pill ${activeHistoryId === item.id ? 'history-pill--active' : ''}`}
              onClick={() => onSelectHistory(item)}
            >
              {item.label}
            </button>
          ))}
        </div>
      )}

      <div className="drawer-body">
        {activeTab === 'overview' && result && (
          <>
            <StatsPanel
              stats={result.stats}
              aoiKm2={result.aoi_km2}
              periods={result.periods}
              isBenchmark={Boolean(result.is_benchmark_reference)}
            />
            {result.wetland && <WetlandPanel wetland={result.wetland} />}
          </>
        )}

        {activeTab === 'benchmark' && (
          <BenchmarkPanel
            indexComparison={result?.index_comparison}
            paperBenchmark={result?.paper_benchmark || paperBenchmark}
            kMin={kMin}
          />
        )}

        {activeTab === 'trajectory' && (
          <TimeseriesPanel
            timeseries={timeseries}
            loading={tsLoading}
            onRunTimeseries={onRunTimeseries}
            hasAoi={hasAoi}
          />
        )}

        {activeTab === 'probe' && (
          <ProbeAndAccuracyPanel
            probeResult={probeResult}
            probeLoading={probeLoading}
            accuracyResult={accuracyResult}
            paperBenchmark={result?.paper_benchmark || paperBenchmark}
            onEnterProbeMode={onEnterProbeMode}
            onApplySuggestedKMin={onApplySuggestedKMin}
          />
        )}
      </div>
    </aside>
  )
}
