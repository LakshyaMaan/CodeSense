import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { MetricGauge } from '../common/MetricGauge';
import { Badge } from '../common/Badge';
import {
  Code2,
  ArrowRight,
} from 'lucide-react';
import { CODE_EXAMPLES } from '../../services/mockData';

export const DashboardView: React.FC = () => {
  const { setViewMode, loadExample, qualityData, history, ollamaStatus } = useWorkspace();

  return (
    <div className="flex-1 bg-bg-main overflow-y-auto p-8 select-none">
      <div className="max-w-6xl mx-auto space-y-8">
        {/* Welcome Section */}
        <div className="flex items-center justify-between border-b border-border-subtle pb-6">
          <div className="space-y-1">
            <h1 className="text-xl font-bold text-text-primary tracking-tight">
              CodeSense Developer Intelligence
            </h1>
            <p className="text-xs text-text-secondary">
              Deterministic static analysis, Docker sandboxed execution, and local AI reasoning.
            </p>
          </div>

          <div className="flex items-center space-x-3">
            <button
              type="button"
              onClick={() => setViewMode('workspace')}
              className="flex items-center space-x-2 px-4 py-2 bg-accent-primary hover:bg-accent-hover text-white text-xs font-semibold rounded shadow-subtle transition-colors"
            >
              <Code2 className="w-4 h-4" />
              <span>Open Active Workspace</span>
            </button>
          </div>
        </div>

        {/* Top Summary Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {/* Active Quality Score */}
          <div className="bg-bg-panel p-5 rounded border border-border-subtle space-y-3">
            <span className="text-xs font-medium text-text-muted uppercase tracking-wider block">
              Active Project Quality
            </span>
            <MetricGauge
              score={qualityData.compositeScore}
              label="Composite Score (0-100)"
              size="lg"
              isDegraded={qualityData.isDegraded}
            />
            <div className="text-[11px] text-text-muted border-t border-border-subtle pt-2 flex items-center justify-between font-mono">
              <span>Pylint: {qualityData.metrics.pylintScore !== null ? `${qualityData.metrics.pylintScore}/10` : 'N/A'}</span>
              <span>Maintainability: {qualityData.metrics.maintainabilityIndex !== null ? qualityData.metrics.maintainabilityIndex : 'N/A'}</span>
            </div>
          </div>

          {/* Execution Environment State */}
          <div className="bg-bg-panel p-5 rounded border border-border-subtle space-y-3">
            <span className="text-xs font-medium text-text-muted uppercase tracking-wider block">
              Execution Isolation
            </span>
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-text-secondary">CPython Sandbox:</span>
                <span className="font-mono text-status-success font-medium">Configured (UID 1000)</span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-text-secondary">Network Policy:</span>
                <span className="font-mono text-text-primary">none (loopback only)</span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-text-secondary">Execution Deadlines:</span>
                <span className="font-mono text-text-primary">5.0s soft / 5.5s hard</span>
              </div>
            </div>
            <div className="text-[11px] text-text-muted border-t border-border-subtle pt-2 flex items-center justify-between">
              <span>Memory Limit: 256MB</span>
              <Badge variant="success">Active</Badge>
            </div>
          </div>

          {/* AI Reasoning Backend */}
          <div className="bg-bg-panel p-5 rounded border border-border-subtle space-y-3">
            <span className="text-xs font-medium text-text-muted uppercase tracking-wider block">
              AI Reasoning Engine
            </span>
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-text-secondary">Target LLM Model:</span>
                <span className="font-mono text-accent-ai font-medium">{ollamaStatus.configured_model}</span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-text-secondary">Inference Provider:</span>
                <span className="font-mono text-text-primary">
                  Local Ollama ({ollamaStatus.available ? 'READY' : ollamaStatus.status})
                </span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-text-secondary">Token Budgeting:</span>
                <span className="font-mono text-text-primary">AST Slicing Guard (3000)</span>
              </div>
            </div>
            <div className="text-[11px] text-text-muted border-t border-border-subtle pt-2 flex items-center justify-between">
              <span>Local Deployment (Option A)</span>
              <Badge variant={ollamaStatus.available ? 'ai' : 'medium'}>
                {ollamaStatus.available ? 'Local LLM Ready' : 'AI Offline'}
              </Badge>
            </div>
          </div>
        </div>

        {/* Quick Launch Pre-loaded Sessions */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary uppercase tracking-wider">
              Python Inspection Presets
            </h2>
            <span className="text-xs text-text-muted">Load verified problem patterns</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {Object.entries(CODE_EXAMPLES).map(([key, item]) => (
              <div
                key={key}
                onClick={() => {
                  loadExample(key);
                  setViewMode('workspace');
                }}
                className="bg-bg-panel p-4 rounded border border-border-subtle hover:border-accent-primary/60 cursor-pointer transition-all group space-y-3"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-text-primary text-xs group-hover:text-accent-primary transition-colors">
                    {item.title}
                  </span>
                  <ArrowRight className="w-4 h-4 text-text-muted group-hover:text-accent-primary group-hover:translate-x-1 transition-all" />
                </div>
                <p className="text-xs text-text-secondary leading-relaxed">
                  {item.description}
                </p>
                <div className="pt-2 border-t border-border-subtle flex items-center justify-between text-[11px] text-text-muted font-mono">
                  <span>Python 3.12</span>
                  <span className="text-accent-primary group-hover:underline">Launch →</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Recent Execution Activity */}
        <div className="space-y-3">
          <h2 className="text-sm font-semibold text-text-primary uppercase tracking-wider">
            Recent Analysis Activity
          </h2>
          <div className="bg-bg-panel rounded border border-border-subtle divide-y divide-border-subtle text-xs">
            {history.slice(0, 4).map((item) => (
              <div key={item.id} className="p-3.5 flex items-center justify-between">
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        item.executionStatus === 'SUCCESS' ? 'bg-status-success' : 'bg-status-error'
                      }`}
                    />
                    <span className="font-mono font-medium text-text-primary">
                      {item.codeSnippet}
                    </span>
                  </div>
                  <div className="text-[11px] text-text-muted flex items-center space-x-3 font-mono">
                    <span>{item.timestamp}</span>
                    <span>•</span>
                    <span>{item.lineCount} lines</span>
                    <span>•</span>
                    <span>{item.durationMs}ms</span>
                  </div>
                </div>

                <div className="flex items-center space-x-3">
                  <span className="font-mono font-semibold text-text-primary">
                    Score: {item.qualityScore}/100
                  </span>
                  <Badge variant={item.executionStatus === 'SUCCESS' ? 'success' : 'high'}>
                    {item.executionStatus}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
