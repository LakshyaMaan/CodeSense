import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Badge } from '../common/Badge';
import { AlertCircle, Lightbulb, CheckCircle2, ShieldCheck, AlertTriangle, ArrowUpRight } from 'lucide-react';

export const ReviewPanel: React.FC = () => {
  const { reviewData, isAnalyzing, navigateToLine } = useWorkspace();

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Running static AST, Pylint, Radon & Bandit analysis...</span>
      </div>
    );
  }

  return (
    <div className="p-4 space-y-5 overflow-y-auto h-full text-xs">
      {/* Demo / Degraded Notice Banners */}
      {reviewData.isDemo && (
        <div className="bg-status-warning/10 border border-status-warning/30 text-status-warning p-2.5 rounded flex items-center space-x-2 text-[11px]">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>Backend offline: displaying illustrative demo fixtures. Start FastAPI for live deterministic analysis.</span>
        </div>
      )}

      {reviewData.warningBanner && (
        <div className="bg-status-warning/10 border border-status-warning/30 text-status-warning p-2.5 rounded flex items-start space-x-2 text-[11px]">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{reviewData.warningBanner}</span>
        </div>
      )}

      {/* Executive Health Overview */}
      <div className="bg-bg-subtle p-3 rounded border border-border-subtle space-y-2">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-text-primary text-sm flex items-center space-x-1.5">
            <ShieldCheck className="w-4 h-4 text-accent-primary" />
            <span>Static Review Summary</span>
          </span>
          <Badge
            variant={
              reviewData.overallHealth === 'HEALTHY'
                ? 'success'
                : reviewData.overallHealth === 'NEEDS_ATTENTION'
                ? 'medium'
                : 'high'
            }
          >
            {reviewData.overallHealth.replace('_', ' ')}
          </Badge>
        </div>
        <p className="text-text-secondary leading-relaxed">{reviewData.executiveSummary}</p>
        <div className="flex items-center space-x-4 pt-1 text-[11px] text-text-muted font-mono">
          <span>
            Score: {reviewData.scoreAvailable === false ? 'Unavailable (Syntax Error)' : `${reviewData.deterministicScore}/100`}
          </span>
          <span>•</span>
          <span>Findings: {reviewData.issues.length} detected</span>
        </div>
      </div>

      {/* Deterministic Static Findings Section */}
      <div className="space-y-3">
        <div className="flex items-center justify-between border-b border-border-subtle pb-1">
          <span className="font-medium text-text-primary uppercase tracking-wider text-[11px]">
            Deterministic Findings (AST, Pylint, Radon, Bandit)
          </span>
          <Badge variant="deterministic">Deterministic Engine</Badge>
        </div>

        {reviewData.issues.length === 0 ? (
          <div className="p-4 text-center text-text-muted bg-bg-subtle rounded border border-border-subtle">
            <CheckCircle2 className="w-5 h-5 text-status-success mx-auto mb-1" />
            <span>No static syntax, complexity, or security defects detected.</span>
          </div>
        ) : (
          <div className="space-y-2">
            {reviewData.issues.map((issue) => (
              <button
                key={issue.id}
                type="button"
                onClick={() => navigateToLine(issue.line, issue.column)}
                title={`Jump to Line ${issue.line}:${issue.column} in editor`}
                className="w-full text-left bg-bg-panel p-3 rounded border border-border-subtle hover:border-accent-primary/60 space-y-2 transition-colors cursor-pointer group"
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center space-x-2 flex-wrap gap-y-1">
                    <Badge
                      variant={
                        issue.severity === 'CRITICAL' || issue.severity === 'HIGH'
                          ? 'high'
                          : issue.severity === 'MEDIUM'
                          ? 'medium'
                          : issue.severity === 'LOW'
                          ? 'low'
                          : 'info'
                      }
                    >
                      {issue.severity}
                    </Badge>
                    <span className="font-mono text-text-primary text-[11px] font-semibold">
                      {issue.ruleId}
                    </span>
                    <span className="text-accent-primary font-mono text-[11px] flex items-center space-x-0.5 group-hover:underline">
                      <span>Line {issue.line}:{issue.column}</span>
                      <ArrowUpRight className="w-3 h-3" />
                    </span>
                  </div>
                  <span className="text-[10px] text-text-muted font-mono uppercase bg-bg-subtle px-1.5 py-0.5 rounded shrink-0">
                    {issue.source}
                  </span>
                </div>

                <p className="text-text-secondary leading-relaxed">{issue.message}</p>

                {issue.snippet && (
                  <pre className="bg-[#0A0D14] p-2 rounded border border-border-subtle/50 text-text-code font-mono text-[11px] overflow-x-auto">
                    {issue.snippet}
                  </pre>
                )}

                {issue.suggestion && (
                  <div className="bg-bg-subtle p-2 rounded border border-border-subtle/50 text-text-code font-mono text-[11px] flex items-start space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-accent-primary shrink-0 mt-0.5" />
                    <span>{issue.suggestion}</span>
                  </div>
                )}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* AI Summary & Optimization Section */}
      <div className="space-y-3 pt-2">
        <div className="flex items-center justify-between border-b border-border-subtle pb-1">
          <span className="font-medium text-accent-ai uppercase tracking-wider text-[11px]">
            AI Review Summary & Refactoring Advice
          </span>
          <Badge variant="ai">
            {reviewData.aiProvenance?.model ? `AI: ${reviewData.aiProvenance.model}` : 'LLM Reasoning'}
          </Badge>
        </div>

        {reviewData.aiProvenance?.contextScope === 'PARTIAL_SLICED' && (
          <div className="bg-status-info/10 border border-status-info/30 text-status-info p-2 rounded text-[11px] font-mono">
            {reviewData.aiProvenance.provenanceNotice}
          </div>
        )}

        {reviewData.aiAvailable === false ? (
          <div className="p-3 bg-bg-panel rounded border border-border-subtle text-text-muted text-[11px] space-y-1">
            <span className="text-status-warning font-semibold block">Local AI Assistant Offline</span>
            <span>{reviewData.aiErrorDetail || 'Start local Ollama service to generate AI executive summaries. Deterministic findings and scores above remain unaffected.'}</span>
          </div>
        ) : reviewData.aiExecutiveSummary ? (
          <div className="bg-bg-panel p-3 rounded border border-accent-ai/20 text-text-secondary leading-relaxed">
            {reviewData.aiExecutiveSummary}
          </div>
        ) : null}

        {reviewData.aiRecommendations.length === 0 ? (
          reviewData.aiAvailable !== false && (
            <div className="p-3 bg-bg-panel rounded border border-border-subtle text-text-muted text-[11px]">
              All findings displayed above are produced strictly by deterministic static analyzers (AST, Pylint, Radon, Bandit).
            </div>
          )
        ) : (
          <div className="space-y-2">
            {reviewData.aiRecommendations.map((rec) => (
              <div
                key={rec.id}
                className="bg-bg-panel p-3 rounded border border-accent-ai/20 space-y-1.5"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-text-primary">{rec.title}</span>
                  <span className="text-[10px] text-accent-ai uppercase bg-accent-ai/10 px-1.5 py-0.5 rounded">
                    {rec.category}
                  </span>
                </div>
                <p className="text-text-secondary leading-relaxed">{rec.description}</p>
                <div className="flex items-start space-x-1.5 text-text-muted text-[11px] pt-1">
                  <Lightbulb className="w-3.5 h-3.5 text-status-warning shrink-0 mt-0.5" />
                  <span>Rationale: {rec.rationale}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
