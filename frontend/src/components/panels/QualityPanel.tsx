import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { MetricGauge } from '../common/MetricGauge';
import { Badge } from '../common/Badge';
import { Award, ShieldAlert, FileCode2, Gauge, AlertTriangle } from 'lucide-react';

export const QualityPanel: React.FC = () => {
  const { qualityData, isAnalyzing, navigateToLine } = useWorkspace();

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-status-warning border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Computing deterministic composite quality score...</span>
      </div>
    );
  }

  const { metrics, deductions } = qualityData;
  const weights = metrics.weights || { pylint: 0.4, mi: 0.3, cc: 0.15, sec: 0.15 };
  const isAvailable = qualityData.scoreAvailable !== false;

  const badgeVariant = !isAvailable
    ? 'high'
    : qualityData.isDegraded
    ? 'medium'
    : qualityData.compositeScore >= 85 || qualityData.status === 'OPTIMAL'
    ? 'success'
    : qualityData.compositeScore >= 65
    ? 'medium'
    : 'high';

  return (
    <div className="p-4 space-y-5 overflow-y-auto h-full text-xs">
      {/* Demo / Degraded / Syntax Unavailable Notices */}
      {qualityData.isDemo && (
        <div className="bg-status-warning/10 border border-status-warning/30 text-status-warning p-2.5 rounded flex items-center space-x-2 text-[11px]">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>Backend offline: displaying demo quality metrics. Start FastAPI for real Pylint/Radon/Bandit scoring.</span>
        </div>
      )}

      {(qualityData.isDegraded || !isAvailable || qualityData.degradedReason) && (
        <div className="bg-status-warning/10 border border-status-warning/40 text-status-warning p-3 rounded space-y-1 text-[11px]">
          <div className="flex items-center space-x-1.5 font-semibold">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>
              {!isAvailable ? 'Quality Scoring Deferred (Syntax Error)' : 'Degraded Scoring Active (Partial Analyzers)'}
            </span>
          </div>
          {qualityData.degradedReason && <p className="leading-relaxed">{qualityData.degradedReason}</p>}
          {qualityData.missingAnalyzers && qualityData.missingAnalyzers.length > 0 && (
            <div className="font-mono text-[10px] pt-1">
              Unavailable Analyzers: {qualityData.missingAnalyzers.join(', ')}
            </div>
          )}
        </div>
      )}

      {/* Top Composite Gauge Card */}
      <div className="bg-bg-subtle p-4 rounded border border-border-subtle flex items-center justify-between">
        <MetricGauge
          score={qualityData.compositeScore}
          label="Deterministic Composite Score"
          size="lg"
          isDegraded={qualityData.isDegraded}
          isAvailable={isAvailable}
        />
        <div className="text-right space-y-1">
          <Badge variant={badgeVariant}>{qualityData.status}</Badge>
          <span className="block text-[11px] text-text-muted font-mono">
            Bound: 0 ≤ Q ≤ 100
          </span>
          {qualityData.formulaVersion && (
            <span className="block text-[10px] text-text-muted font-mono">
              Formula v{qualityData.formulaVersion}
            </span>
          )}
        </div>
      </div>

      {/* Metric Breakdown Grid */}
      <div className="space-y-2">
        <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] block">
          Deterministic Subsystem Ratings
        </span>

        <div className="grid grid-cols-2 gap-2.5">
          {/* Pylint Rating */}
          <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
            <div className="flex items-center justify-between text-text-muted text-[11px]">
              <span className="flex items-center space-x-1">
                <FileCode2 className="w-3.5 h-3.5 text-accent-primary" />
                <span>Pylint GER</span>
              </span>
              <span className="font-mono">Weight: {Math.round(weights.pylint * 100)}%</span>
            </div>
            <div className="flex items-baseline space-x-1">
              <span className="text-lg font-mono font-bold text-text-primary">
                {metrics.pylintScore !== null ? metrics.pylintScore : 'N/A'}
              </span>
              {metrics.pylintScore !== null && (
                <span className="text-text-muted font-mono text-xs">/ 10.0</span>
              )}
            </div>
          </div>

          {/* Maintainability Index */}
          <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
            <div className="flex items-center justify-between text-text-muted text-[11px]">
              <span className="flex items-center space-x-1">
                <Award className="w-3.5 h-3.5 text-status-success" />
                <span>Maintainability</span>
              </span>
              <span className="font-mono">Weight: {Math.round(weights.mi * 100)}%</span>
            </div>
            <div className="flex items-baseline space-x-1">
              <span className="text-lg font-mono font-bold text-text-primary">
                {metrics.maintainabilityIndex !== null ? metrics.maintainabilityIndex : 'N/A'}
              </span>
              {metrics.maintainabilityIndex !== null && (
                <span className="text-text-muted font-mono text-xs">/ 100</span>
              )}
            </div>
          </div>

          {/* Radon Complexity */}
          <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
            <div className="flex items-center justify-between text-text-muted text-[11px]">
              <span className="flex items-center space-x-1">
                <Gauge className="w-3.5 h-3.5 text-status-warning" />
                <span>Cyclomatic CC</span>
              </span>
              <span className="font-mono">Weight: {Math.round(weights.cc * 100)}%</span>
            </div>
            <div className="flex items-baseline space-x-2">
              <span className="text-lg font-mono font-bold text-text-primary">
                {isAvailable ? metrics.cyclomaticComplexity : 'N/A'}
              </span>
              {isAvailable && (
                <span className="text-status-warning font-mono text-xs">
                  (Rank {metrics.radonRank})
                </span>
              )}
            </div>
          </div>

          {/* Bandit Security */}
          <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
            <div className="flex items-center justify-between text-text-muted text-[11px]">
              <span className="flex items-center space-x-1">
                <ShieldAlert className="w-3.5 h-3.5 text-status-info" />
                <span>Security (Bandit)</span>
              </span>
              <span className="font-mono">Weight: {Math.round(weights.sec * 100)}%</span>
            </div>
            <div className="flex items-baseline space-x-1">
              <span className="text-lg font-mono font-bold text-text-primary">
                {!isAvailable ? 'N/A' : metrics.securityFindingCount === 0 ? '0 Vulns' : `${metrics.securityFindingCount} Issues`}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Function Complexity Breakdown (Radon) */}
      {metrics.functionBreakdown && metrics.functionBreakdown.length > 0 && (
        <div className="space-y-2">
          <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] block">
            Function Complexity Breakdown (Radon)
          </span>
          <div className="bg-bg-panel rounded border border-border-subtle divide-y divide-border-subtle/50">
            {metrics.functionBreakdown.map((fn, idx) => (
              <button
                key={`${fn.name}-${idx}`}
                type="button"
                onClick={() => fn.line_start && navigateToLine(fn.line_start, 1)}
                className="w-full px-3 py-2 flex items-center justify-between text-left hover:bg-bg-subtle/60 transition-colors cursor-pointer"
              >
                <div className="font-mono text-text-primary">
                  {fn.name}() {fn.line_start ? <span className="text-text-muted text-[10px]">L{fn.line_start}</span> : null}
                </div>
                <div className="flex items-center space-x-3 font-mono text-[11px]">
                  <span className="text-text-secondary">CC: {fn.complexity}</span>
                  <span className="text-status-warning">Rank {fn.rank}</span>
                  <span className={fn.penalty > 0 ? 'text-status-error' : 'text-status-success'}>
                    {fn.penalty > 0 ? `-${fn.penalty}` : '0 pts'}
                  </span>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Deductions Breakdown */}
      <div className="space-y-2">
        <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] block">
          Deterministic Score Deductions
        </span>

        {deductions.length === 0 ? (
          <div className="p-3 text-center text-text-muted bg-bg-panel rounded border border-border-subtle">
            Zero penalty deductions applied. Optimal code compliance.
          </div>
        ) : (
          <div className="space-y-1.5">
            {deductions.map((ded, i) => (
              <div
                key={i}
                className="bg-bg-panel p-2.5 rounded border border-border-subtle flex items-center justify-between"
              >
                <div className="space-y-0.5 pr-3">
                  <span className="font-medium text-text-primary block">{ded.category}</span>
                  <span className="text-text-muted text-[11px]">{ded.reason}</span>
                </div>
                <span className="font-mono font-bold text-status-error text-sm shrink-0">
                  {ded.amount}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Formula Specification */}
      <div className="bg-bg-subtle p-2.5 rounded border border-border-subtle/60 text-[11px] text-text-muted font-mono space-y-1">
        <span className="text-text-secondary block font-semibold">Deterministic Formula:</span>
        <p className="leading-relaxed">{qualityData.formulaDescription}</p>
      </div>
    </div>
  );
};
