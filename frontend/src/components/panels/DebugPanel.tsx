import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Badge } from '../common/Badge';
import { AlertTriangle, GitCompare, Check, CheckCircle2, Sparkles } from 'lucide-react';

export const DebugPanel: React.FC = () => {
  const {
    debugData,
    showDiff,
    setShowDiff,
    applyCorrectionPatch,
    setActiveAnalysisTab,
    isAnalyzing,
  } = useWorkspace();

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-status-error border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Analyzing traceback with Qwen2.5-Coder and AST validator...</span>
      </div>
    );
  }

  return (
    <div className="p-4 space-y-5 overflow-y-auto h-full text-xs">
      {/* AI Offline Notice */}
      {debugData.aiAvailable === false && (
        <div className="bg-status-warning/10 border border-status-warning/30 text-status-warning p-3 rounded space-y-1 text-[11px]">
          <div className="flex items-center space-x-1.5 font-semibold">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>Local AI Debugger Offline</span>
          </div>
          <p className="leading-relaxed">
            {debugData.aiErrorDetail || 'Ollama is currently unreachable. Start Ollama to synthesize root-cause explanations and AST-validated patches.'}
          </p>
        </div>
      )}

      {/* Provenance Strip */}
      {debugData.aiProvenance && (
        <div className="bg-bg-subtle px-3 py-2 rounded border border-border-subtle flex items-center justify-between text-[11px] text-text-muted font-mono">
          <span className="flex items-center space-x-1.5 text-accent-ai">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Model: {debugData.aiProvenance.model}</span>
          </span>
          <span>Scope: {debugData.aiProvenance.contextScope}</span>
        </div>
      )}

      {/* Error Status Banner */}
      <div
        className={`p-3 rounded border space-y-2 ${
          debugData.hasError
            ? 'bg-status-error-bg/60 border-status-error/30'
            : 'bg-status-success-bg/60 border-status-success/30'
        }`}
      >
        <div className="flex items-center justify-between">
          <span className="font-semibold text-text-primary text-sm flex items-center space-x-1.5">
            {debugData.hasError ? (
              <AlertTriangle className="w-4 h-4 text-status-error" />
            ) : (
              <CheckCircle2 className="w-4 h-4 text-status-success" />
            )}
            <span>{debugData.hasError ? `Diagnosis: ${debugData.errorType}` : 'No Active Runtime Exceptions'}</span>
          </span>
          <Badge variant={debugData.hasError ? 'high' : 'success'}>
            {debugData.hasError ? 'Issue Detected' : 'Clean'}
          </Badge>
        </div>
        <p className="text-text-secondary leading-relaxed font-mono text-[11px]">
          {debugData.errorMessage}
        </p>
        {debugData.failingLocation && debugData.failingLocation !== 'N/A' && (
          <div className="text-[11px] text-text-muted font-mono">
            Location: {debugData.failingLocation}
          </div>
        )}
      </div>

      {/* Root Cause Analysis */}
      {debugData.rootCause && (
        <div className="bg-bg-panel p-3.5 rounded border border-border-subtle space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-medium text-text-primary uppercase tracking-wider text-[11px]">
              Root Cause Diagnosis
            </span>
            <Badge variant="ai">AI Diagnosis</Badge>
          </div>
          <p className="text-text-secondary leading-relaxed">{debugData.rootCause}</p>
          {debugData.patchExplanation && (
            <p className="text-text-muted leading-relaxed pt-1 border-t border-border-subtle/50">
              {debugData.patchExplanation}
            </p>
          )}
        </div>
      )}

      {/* Traceback Breakdown */}
      {debugData.traceback && debugData.traceback.length > 0 && debugData.traceback.some((l) => l.trim()) && (
        <div className="space-y-1.5">
          <span className="font-medium text-text-muted uppercase tracking-wider text-[11px]">
            Execution Traceback / stderr
          </span>
          <div className="bg-[#0A0D14] p-3 rounded border border-border-subtle font-mono text-[11px] text-status-error/90 overflow-x-auto space-y-1">
            {debugData.traceback.map((line, idx) => (
              <div key={idx} className="whitespace-pre">
                {line}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* AST Validation Failure Notice */}
      {debugData.validationStatus === 'AST_VALIDATION_FAILED' && (
        <div className="bg-status-error-bg/60 border border-status-error/40 p-3 rounded text-status-error text-[11px] space-y-1">
          <span className="font-semibold block">Generated Patch Rejected (Syntax Error)</span>
          <span className="font-mono block">{debugData.astErrorDetail}</span>
        </div>
      )}

      {/* Suggested Patch Actions */}
      {debugData.suggestedPatch && (
        <div className="bg-bg-subtle p-3.5 rounded border border-border-subtle space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <span className="font-semibold text-text-primary block">Suggested Remediation Patch</span>
              <span className="text-[11px] text-text-muted">
                {debugData.astValidated
                  ? 'Passed Python ast.parse syntax check (not yet test-verified).'
                  : 'Inspect carefully before applying.'}
              </span>
            </div>
            <Badge variant={debugData.astValidated ? 'deterministic' : 'inferred'}>
              {debugData.validationStatus || 'AST_VALIDATED'}
            </Badge>
          </div>

          {debugData.disclaimer && (
            <p className="text-[11px] text-status-warning bg-status-warning/10 border border-status-warning/25 rounded p-2">
              {debugData.disclaimer}
            </p>
          )}

          {debugData.unifiedDiff && (
            <pre className="bg-[#0A0D14] p-2.5 rounded border border-border-subtle text-text-code font-mono text-[11px] overflow-x-auto max-h-48">
              {debugData.unifiedDiff}
            </pre>
          )}

          <div className="flex items-center space-x-2 pt-1">
            <button
              type="button"
              onClick={() => setShowDiff(!showDiff)}
              className="flex-1 flex items-center justify-center space-x-1.5 py-1.5 bg-bg-panel hover:bg-bg-hover text-text-primary rounded border border-border-subtle transition-colors"
            >
              <GitCompare className="w-3.5 h-3.5 text-accent-primary" />
              <span>{showDiff ? 'Close Diff View' : 'Inspect Side-by-Side Diff'}</span>
            </button>

            <button
              type="button"
              onClick={applyCorrectionPatch}
              className="flex-1 flex items-center justify-center space-x-1.5 py-1.5 bg-status-success/15 hover:bg-status-success/25 text-status-success rounded border border-status-success/40 transition-colors font-medium"
            >
              <Check className="w-3.5 h-3.5" />
              <span>Apply Patch</span>
            </button>
          </div>
          <button
            type="button"
            onClick={() => setActiveAnalysisTab('tests')}
            className="w-full py-1.5 text-[11px] bg-bg-panel hover:bg-bg-hover text-accent-primary rounded border border-border-subtle transition-colors"
          >
            Open Automated Testing to Verify Patch Against Suite
          </button>
        </div>
      )}
    </div>
  );
};
