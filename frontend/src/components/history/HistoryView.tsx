import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { SubmissionHistoryItem } from '../../types/session';
import { History as HistoryIcon, RotateCcw } from 'lucide-react';
import { Badge } from '../common/Badge';

export const HistoryView: React.FC = () => {
  const { history, restoreHistoryItem, setViewMode } = useWorkspace();

  return (
    <div className="flex-1 bg-bg-main overflow-y-auto p-8 select-none">
      <div className="max-w-5xl mx-auto space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-border-subtle pb-4">
          <div className="space-y-1">
            <h1 className="text-xl font-bold text-text-primary flex items-center space-x-2">
              <HistoryIcon className="w-5 h-5 text-accent-primary" />
              <span>Submission & Analysis Timeline</span>
            </h1>
            <p className="text-xs text-text-secondary">
              Chronological log of Python code submissions, quality scores, and runtime execution outcomes.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setViewMode('workspace')}
            className="text-xs text-text-muted hover:text-text-primary bg-bg-subtle px-3 py-1.5 rounded border border-border-subtle transition-colors"
          >
            Back to Workspace
          </button>
        </div>

        {/* History List */}
        {history.length === 0 ? (
          <div className="bg-bg-panel p-8 rounded border border-border-subtle text-center text-xs text-text-muted">
            No persisted submissions recorded yet. Run or analyze Python code in the Workspace to record PostgreSQL history.
          </div>
        ) : (
        <div className="space-y-3">
          {history.map((item: SubmissionHistoryItem) => (
            <div
              key={item.id}
              className="bg-bg-panel p-4 rounded border border-border-subtle hover:border-accent-primary/40 transition-colors space-y-3 text-xs"
            >
              <div className="flex items-start justify-between">
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span
                      className={`w-2.5 h-2.5 rounded-full ${
                        item.executionStatus === 'SUCCESS' ? 'bg-status-success' : 'bg-status-error'
                      }`}
                    />
                    <span className="font-mono font-semibold text-text-primary text-sm">
                      {item.codeSnippet}
                    </span>
                  </div>
                  <div className="flex items-center space-x-3 text-text-muted font-mono text-[11px]">
                    <span>Recorded: {item.timestamp}</span>
                    <span>•</span>
                    <span>{item.lineCount} lines</span>
                    <span>•</span>
                    <span>Execution time: {item.durationMs}ms</span>
                    <span>•</span>
                    <span>Findings: {item.issuesCount} issues</span>
                  </div>
                </div>

                <div className="flex items-center space-x-2">
                  <div className="text-right mr-2 font-mono">
                    <span className="text-text-muted text-[10px] block uppercase">Quality</span>
                    <span className="text-sm font-bold text-text-primary">{item.qualityScore}</span>
                  </div>
                  <Badge variant={item.executionStatus === 'SUCCESS' ? 'success' : 'high'}>
                    {item.executionStatus}
                  </Badge>
                  <button
                    type="button"
                    onClick={() => restoreHistoryItem(item)}
                    className="flex items-center space-x-1 px-3 py-1 bg-accent-primary/10 hover:bg-accent-primary/20 text-accent-primary rounded border border-accent-primary/30 transition-colors"
                    title="Load this submission into active editor"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    <span>Restore Code</span>
                  </button>
                </div>
              </div>

              {/* Code preview snippet */}
              <pre className="bg-[#0A0D14] p-3 rounded border border-border-subtle font-mono text-[11px] text-text-code overflow-x-auto whitespace-pre max-h-28">
                {item.fullCode}
              </pre>
            </div>
          ))}
        </div>
        )}
      </div>
    </div>
  );
};
