import React from 'react';
import { DiffEditor } from '@monaco-editor/react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Check, X, ShieldAlert, GitCommit } from 'lucide-react';
import { Badge } from '../common/Badge';

export const DiffViewer: React.FC = () => {
  const { activeCode, debugData, applyCorrectionPatch, rejectCorrectionPatch } = useWorkspace();

  const originalCode = activeCode;
  const modifiedCode = debugData.suggestedPatch || activeCode;

  return (
    <div className="flex-1 flex flex-col h-full bg-[#0A0D14] overflow-hidden">
      {/* Diff Toolbar */}
      <div className="h-9 bg-bg-panel border-b border-border-subtle flex items-center justify-between px-4 select-none">
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1.5 text-xs font-medium text-text-primary">
            <GitCommit className="w-4 h-4 text-accent-primary" />
            <span>Side-by-Side Patch Diff</span>
          </div>
          <Badge variant="inferred">PROPOSED CORRECTION</Badge>
          <span className="text-xs text-text-muted">
            Original (Left) vs. Corrected Implementation (Right)
          </span>
        </div>

        {/* Patch Actions */}
        <div className="flex items-center space-x-2">
          <button
            type="button"
            onClick={rejectCorrectionPatch}
            className="flex items-center space-x-1 px-2.5 py-1 text-xs text-text-secondary hover:text-text-primary hover:bg-bg-hover rounded border border-border-subtle transition-colors"
          >
            <X className="w-3.5 h-3.5" />
            <span>Close Diff</span>
          </button>

          <button
            type="button"
            onClick={applyCorrectionPatch}
            className="flex items-center space-x-1.5 px-3 py-1 bg-status-success/10 hover:bg-status-success/20 text-status-success text-xs font-medium rounded border border-status-success/30 transition-colors"
          >
            <Check className="w-3.5 h-3.5" />
            <span>Apply Correction to Editor</span>
          </button>
        </div>
      </div>

      {/* Explanation Banner */}
      {debugData.patchExplanation && (
        <div className="bg-bg-subtle border-b border-border-subtle px-4 py-2 flex items-start space-x-2 text-xs text-text-secondary">
          <ShieldAlert className="w-4 h-4 text-status-warning shrink-0 mt-0.5" />
          <div className="flex-1">
            <span className="font-semibold text-text-primary">Remediation Rationale: </span>
            {debugData.patchExplanation}
          </div>
        </div>
      )}

      {/* Monaco Diff Editor Instance */}
      <div className="flex-1 w-full h-full">
        <DiffEditor
          height="100%"
          language="python"
          theme="vs-dark"
          original={originalCode}
          modified={modifiedCode}
          options={{
            renderSideBySide: true,
            readOnly: true,
            fontSize: 13,
            fontFamily: "'JetBrains Mono', 'Fira Code', Consolas, monospace",
            scrollBeyondLastLine: false,
            automaticLayout: true,
            minimap: { enabled: false },
          }}
        />
      </div>
    </div>
  );
};
