import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Badge } from '../common/Badge';
import { AlertTriangle, GitCompare, Check, CheckCircle2 } from 'lucide-react';

export const DebugPanel: React.FC = () => {
  const {
    debugData,
    showDiff,
    setShowDiff,
    applyCorrectionPatch,
    isAnalyzing,
  } = useWorkspace();

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-status-error border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Analyzing runtime exceptions and generating patch...</span>
      </div>
    );
  }

  return (
    <div className="p-4 space-y-5 overflow-y-auto h-full text-xs">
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
            <span>{debugData.hasError ? `Exception: ${debugData.errorType}` : 'No Runtime Exceptions'}</span>
          </span>
          <Badge variant={debugData.hasError ? 'high' : 'success'}>
            {debugData.hasError ? 'Active Defect' : 'Clean'}
          </Badge>
        </div>
        <p className="text-text-secondary leading-relaxed font-mono text-[11px]">
          {debugData.errorMessage}
        </p>
      </div>

      {/* Root Cause Analysis */}
      {debugData.hasError && (
        <div className="bg-bg-panel p-3.5 rounded border border-border-subtle space-y-2">
          <span className="font-medium text-text-primary uppercase tracking-wider text-[11px] block">
            Automated Root Cause Diagnosis
          </span>
          <p className="text-text-secondary leading-relaxed">{debugData.rootCause}</p>
        </div>
      )}

      {/* Traceback Breakdown */}
      {debugData.traceback && debugData.traceback.length > 0 && (
        <div className="space-y-1.5">
          <span className="font-medium text-text-muted uppercase tracking-wider text-[11px]">
            Execution Traceback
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

      {/* Suggested Patch Actions */}
      {debugData.suggestedPatch && (
        <div className="bg-bg-subtle p-3.5 rounded border border-border-subtle space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <span className="font-semibold text-text-primary block">Verified Remediation Patch</span>
              <span className="text-[11px] text-text-muted">
                Side-by-side verification ready for application.
              </span>
            </div>
            <Badge variant="inferred">PROPOSED PATCH</Badge>
          </div>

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
        </div>
      )}
    </div>
  );
};
