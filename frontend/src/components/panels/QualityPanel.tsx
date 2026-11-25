import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { MetricGauge } from '../common/MetricGauge';
import { Badge } from '../common/Badge';
import { Award, ShieldAlert, FileCode2, Gauge } from 'lucide-react';

export const QualityPanel: React.FC = () => {
  const { qualityData, isAnalyzing } = useWorkspace();

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-status-warning border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Computing deterministic composite quality score...</span>
      </div>
    );
  }

  const { metrics, deductions } = qualityData;

  return (
    <div className="p-4 space-y-5 overflow-y-auto h-full text-xs">
      {/* Top Composite Gauge Card */}
      <div className="bg-bg-subtle p-4 rounded border border-border-subtle flex items-center justify-between">
        <MetricGauge
          score={qualityData.compositeScore}
          label="Deterministic Composite Score"
          size="lg"
          isDegraded={qualityData.isDegraded}
        />
        <div className="text-right space-y-1">
          <Badge
            variant={
              qualityData.status === 'OPTIMAL'
                ? 'success'
                : qualityData.status === 'ACCEPTABLE'
                ? 'medium'
                : 'high'
            }
          >
            {qualityData.status}
          </Badge>
          <span className="block text-[11px] text-text-muted font-mono">
            Bound: 0 ≤ Q ≤ 100
          </span>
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
              <span className="font-mono">Weight: 35%</span>
            </div>
            <div className="flex items-baseline space-x-1">
              <span className="text-lg font-mono font-bold text-text-primary">
                {metrics.pylintScore}
              </span>
              <span className="text-text-muted font-mono text-xs">/ 10.0</span>
            </div>
          </div>

          {/* Maintainability Index */}
          <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
            <div className="flex items-center justify-between text-text-muted text-[11px]">
              <span className="flex items-center space-x-1">
                <Award className="w-3.5 h-3.5 text-status-success" />
                <span>Maintainability</span>
              </span>
              <span className="font-mono">Weight: 25%</span>
            </div>
            <div className="flex items-baseline space-x-1">
              <span className="text-lg font-mono font-bold text-text-primary">
                {metrics.maintainabilityIndex}
              </span>
              <span className="text-text-muted font-mono text-xs">/ 100</span>
            </div>
          </div>

          {/* Radon Complexity */}
          <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
            <div className="flex items-center justify-between text-text-muted text-[11px]">
              <span className="flex items-center space-x-1">
                <Gauge className="w-3.5 h-3.5 text-status-warning" />
                <span>Cyclomatic CC</span>
              </span>
              <span className="font-mono">Weight: 20%</span>
            </div>
            <div className="flex items-baseline space-x-2">
              <span className="text-lg font-mono font-bold text-text-primary">
                {metrics.cyclomaticComplexity}
              </span>
              <span className="text-status-warning font-mono text-xs">
                (Rank {metrics.radonRank})
              </span>
            </div>
          </div>

          {/* Bandit Security */}
          <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
            <div className="flex items-center justify-between text-text-muted text-[11px]">
              <span className="flex items-center space-x-1">
                <ShieldAlert className="w-3.5 h-3.5 text-status-info" />
                <span>Security (Bandit)</span>
              </span>
              <span className="font-mono">Weight: 20%</span>
            </div>
            <div className="flex items-baseline space-x-1">
              <span className="text-lg font-mono font-bold text-text-primary">
                {metrics.securityFindingCount === 0 ? '0 Vulns' : `${metrics.securityFindingCount} Issues`}
              </span>
            </div>
          </div>
        </div>
      </div>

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
                <div className="space-y-0.5">
                  <span className="font-medium text-text-primary block">{ded.category}</span>
                  <span className="text-text-muted text-[11px]">{ded.reason}</span>
                </div>
                <span className="font-mono font-bold text-status-error text-sm">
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
