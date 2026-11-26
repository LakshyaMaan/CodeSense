import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { CODE_EXAMPLES } from '../../services/mockData';
import {
  Play,
  CheckCircle2,
  Bug,
  BookOpen,
  Award,
  TestTube2,
  Bot,
  RotateCcw,
  GitCompare,
} from 'lucide-react';
import { Badge } from '../common/Badge';

export const Header: React.FC = () => {
  const {
    currentExampleKey,
    loadExample,
    runExecution,
    runAnalysis,
    isRunning,
    isAnalyzing,
    isAssistantOpen,
    setIsAssistantOpen,
    showDiff,
    setShowDiff,
    ollamaStatus,
  } = useWorkspace();

  return (
    <header className="h-12 bg-bg-panel border-b border-border-subtle flex items-center justify-between px-4 select-none z-10">
      {/* Left: Active File & Preset Switcher */}
      <div className="flex items-center space-x-3">
        <div className="flex items-center space-x-2">
          <span className="text-xs font-semibold tracking-wider text-text-primary uppercase font-mono">
            CodeSense
          </span>
          <span className="text-border-subtle">/</span>
        </div>

        {/* Example Selector */}
        <div className="flex items-center space-x-2 bg-bg-subtle border border-border-subtle rounded px-2.5 py-1">
          <span className="text-xs text-text-muted font-mono">File:</span>
          <select
            value={currentExampleKey}
            onChange={(e) => loadExample(e.target.value)}
            className="bg-transparent text-xs text-text-primary font-mono focus:outline-none cursor-pointer"
          >
            {Object.entries(CODE_EXAMPLES).map(([key, item]) => (
              <option key={key} value={key} className="bg-bg-panel text-text-primary font-mono">
                {item.title}
              </option>
            ))}
          </select>
        </div>

        <Badge variant={ollamaStatus.available ? 'ai' : 'demo'}>
          {ollamaStatus.available ? `AI READY (${ollamaStatus.configured_model})` : 'AI OFFLINE'}
        </Badge>
      </div>

      {/* Center: Core Action Buttons */}
      <div className="flex items-center space-x-1.5">
        <button
          type="button"
          onClick={runExecution}
          disabled={isRunning}
          className="flex items-center space-x-1.5 px-3 py-1 bg-status-success/10 hover:bg-status-success/20 text-status-success text-xs font-medium rounded border border-status-success/30 transition-colors disabled:opacity-50"
          title="Execute code in sandboxed Docker runner (F5)"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          <span>{isRunning ? 'Running...' : 'Run'}</span>
        </button>

        <div className="w-[1px] h-4 bg-border-subtle mx-1" />

        <button
          type="button"
          onClick={() => runAnalysis('review')}
          disabled={isAnalyzing}
          className="flex items-center space-x-1 px-2.5 py-1 text-xs text-text-secondary hover:text-text-primary hover:bg-bg-hover rounded border border-transparent hover:border-border-subtle transition-colors"
          title="Deterministic AST & Pylint Review"
        >
          <CheckCircle2 className="w-3.5 h-3.5 text-status-info" />
          <span>Review</span>
        </button>

        <button
          type="button"
          onClick={() => runAnalysis('debug')}
          disabled={isAnalyzing}
          className="flex items-center space-x-1 px-2.5 py-1 text-xs text-text-secondary hover:text-text-primary hover:bg-bg-hover rounded border border-transparent hover:border-border-subtle transition-colors"
          title="Automated Root Cause Debugger"
        >
          <Bug className="w-3.5 h-3.5 text-status-error" />
          <span>Debug</span>
        </button>

        <button
          type="button"
          onClick={() => runAnalysis('explain')}
          disabled={isAnalyzing}
          className="flex items-center space-x-1 px-2.5 py-1 text-xs text-text-secondary hover:text-text-primary hover:bg-bg-hover rounded border border-transparent hover:border-border-subtle transition-colors"
          title="Multi-Level Code Explanation"
        >
          <BookOpen className="w-3.5 h-3.5 text-accent-ai" />
          <span>Explain</span>
        </button>

        <button
          type="button"
          onClick={() => runAnalysis('quality')}
          disabled={isAnalyzing}
          className="flex items-center space-x-1 px-2.5 py-1 text-xs text-text-secondary hover:text-text-primary hover:bg-bg-hover rounded border border-transparent hover:border-border-subtle transition-colors"
          title="Deterministic Quality Metrics"
        >
          <Award className="w-3.5 h-3.5 text-status-warning" />
          <span>Quality</span>
        </button>

        <button
          type="button"
          onClick={() => runAnalysis('tests')}
          disabled={isAnalyzing}
          className="flex items-center space-x-1 px-2.5 py-1 text-xs text-text-secondary hover:text-text-primary hover:bg-bg-hover rounded border border-transparent hover:border-border-subtle transition-colors"
          title="5-Partition Test Case Generation"
        >
          <TestTube2 className="w-3.5 h-3.5 text-accent-primary" />
          <span>Tests</span>
        </button>
      </div>

      {/* Right: Diff Toggle & Assistant Drawer Toggle */}
      <div className="flex items-center space-x-2">
        <button
          type="button"
          onClick={() => setShowDiff(!showDiff)}
          className={`flex items-center space-x-1.5 px-2.5 py-1 text-xs rounded border transition-colors ${
            showDiff
              ? 'bg-accent-primary/10 text-accent-primary border-accent-primary/30'
              : 'text-text-muted hover:text-text-primary border-border-subtle hover:bg-bg-hover'
          }`}
          title="Toggle Side-by-Side Diff Viewer"
        >
          <GitCompare className="w-3.5 h-3.5" />
          <span>Diff Viewer</span>
        </button>

        <button
          type="button"
          onClick={() => loadExample(currentExampleKey)}
          className="p-1 text-text-muted hover:text-text-primary hover:bg-bg-hover rounded transition-colors"
          title="Reset to Original Code"
        >
          <RotateCcw className="w-3.5 h-3.5" />
        </button>

        <button
          type="button"
          onClick={() => setIsAssistantOpen(!isAssistantOpen)}
          className={`flex items-center space-x-1.5 px-2.5 py-1 text-xs font-medium rounded border transition-colors ${
            isAssistantOpen
              ? 'bg-accent-ai/20 text-accent-ai border-accent-ai/40'
              : 'text-accent-ai bg-accent-ai-subtle/50 hover:bg-accent-ai-subtle border-accent-ai/20'
          }`}
        >
          <Bot className="w-3.5 h-3.5" />
          <span>AI Assistant</span>
        </button>
      </div>
    </header>
  );
};
