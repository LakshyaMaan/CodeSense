import React, { useState } from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import {
  Terminal as TerminalIcon,
  AlertTriangle,
  Cpu,
  TestTube2,
  ChevronDown,
  ChevronUp,
  Maximize2,
  Minimize2,
} from 'lucide-react';

export const BottomPanel: React.FC = () => {
  const {
    activeTerminalTab,
    setActiveTerminalTab,
    executionResult,
    testSuiteData,
    isRunning,
  } = useWorkspace();

  const [isCollapsed, setIsCollapsed] = useState<boolean>(false);
  const [isMaximized, setIsMaximized] = useState<boolean>(false);

  const hasStderr = Boolean(executionResult.stderr && executionResult.stderr.trim().length > 0);

  if (isCollapsed) {
    return (
      <div className="h-8 bg-bg-panel border-t border-border-subtle flex items-center justify-between px-4 select-none">
        <div className="flex items-center space-x-3 text-xs text-text-muted">
          <span className="font-medium text-text-primary flex items-center space-x-1.5">
            <TerminalIcon className="w-3.5 h-3.5 text-accent-primary" />
            <span>Terminal & Runtime</span>
          </span>
          <span>•</span>
          <span>Exit Code: {executionResult.exitCode}</span>
          <span>•</span>
          <span>Duration: {executionResult.durationMs}ms</span>
        </div>
        <button
          type="button"
          onClick={() => setIsCollapsed(false)}
          className="text-text-muted hover:text-text-primary p-1"
          title="Expand bottom panel"
        >
          <ChevronUp className="w-4 h-4" />
        </button>
      </div>
    );
  }

  return (
    <div
      className={`bg-bg-panel border-t border-border-subtle flex flex-col transition-all duration-200 select-none ${
        isMaximized ? 'h-96' : 'h-48'
      }`}
    >
      {/* Panel Header & Tabs */}
      <div className="h-8 bg-bg-subtle border-b border-border-subtle flex items-center justify-between px-3">
        <div className="flex items-center space-x-1">
          <button
            type="button"
            onClick={() => setActiveTerminalTab('output')}
            className={`flex items-center space-x-1.5 px-3 py-1 text-xs rounded transition-colors ${
              activeTerminalTab === 'output'
                ? 'bg-bg-panel text-text-primary font-medium border-t-2 border-accent-primary'
                : 'text-text-muted hover:text-text-primary'
            }`}
          >
            <TerminalIcon className="w-3.5 h-3.5" />
            <span>Standard Output</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTerminalTab('errors')}
            className={`flex items-center space-x-1.5 px-3 py-1 text-xs rounded transition-colors ${
              activeTerminalTab === 'errors'
                ? 'bg-bg-panel text-status-error font-medium border-t-2 border-status-error'
                : 'text-text-muted hover:text-text-primary'
            }`}
          >
            <AlertTriangle className="w-3.5 h-3.5 text-status-error" />
            <span>Standard Error</span>
            {hasStderr && (
              <span className="w-1.5 h-1.5 rounded-full bg-status-error animate-pulse" />
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTerminalTab('tests')}
            className={`flex items-center space-x-1.5 px-3 py-1 text-xs rounded transition-colors ${
              activeTerminalTab === 'tests'
                ? 'bg-bg-panel text-accent-primary font-medium border-t-2 border-accent-primary'
                : 'text-text-muted hover:text-text-primary'
            }`}
          >
            <TestTube2 className="w-3.5 h-3.5" />
            <span>Pytest Runs ({testSuiteData.passedCount}/{testSuiteData.totalCount})</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTerminalTab('system')}
            className={`flex items-center space-x-1.5 px-3 py-1 text-xs rounded transition-colors ${
              activeTerminalTab === 'system'
                ? 'bg-bg-panel text-text-primary font-medium border-t-2 border-accent-primary'
                : 'text-text-muted hover:text-text-primary'
            }`}
          >
            <Cpu className="w-3.5 h-3.5" />
            <span>Sandbox Metrics</span>
          </button>
        </div>

        {/* Controls */}
        <div className="flex items-center space-x-1 text-text-muted">
          <button
            type="button"
            onClick={() => setIsMaximized(!isMaximized)}
            className="p-1 hover:text-text-primary rounded"
            title={isMaximized ? 'Restore height' : 'Maximize panel'}
          >
            {isMaximized ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
          </button>
          <button
            type="button"
            onClick={() => setIsCollapsed(true)}
            className="p-1 hover:text-text-primary rounded"
            title="Minimize panel"
          >
            <ChevronDown className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Terminal View Content Area */}
      <div className="flex-1 bg-[#0A0D14] overflow-auto p-3 font-mono text-xs text-text-code">
        {isRunning ? (
          <div className="flex items-center space-x-2 text-text-muted py-2">
            <span className="w-2 h-2 rounded-full bg-status-success animate-ping" />
            <span>Executing Python runtime inside sandboxed runner...</span>
          </div>
        ) : (
          <>
            {activeTerminalTab === 'output' && (
              <pre className="whitespace-pre-wrap leading-relaxed select-text text-text-primary">
                {executionResult.stdout || '[No standard output captured]'}
              </pre>
            )}

            {activeTerminalTab === 'errors' && (
              <pre className="whitespace-pre-wrap leading-relaxed select-text text-status-error">
                {executionResult.stderr || '[Standard error stream is clean. Zero unhandled exceptions.]'}
              </pre>
            )}

            {activeTerminalTab === 'tests' && (
              <div className="space-y-2">
                <div className="flex items-center justify-between border-b border-border-subtle pb-1.5 text-text-muted">
                  <span>Partitions: 5 Partitions Evaluated</span>
                  <span>
                    Results: {testSuiteData.passedCount} Passed • {testSuiteData.failedCount} Failed • {testSuiteData.errorCount} Errors
                  </span>
                </div>
                <div className="space-y-1">
                  {testSuiteData.cases.map((tc) => (
                    <div
                      key={tc.id}
                      className="flex items-center justify-between py-0.5 border-b border-border-subtle/40"
                    >
                      <div className="flex items-center space-x-2">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            tc.status === 'PASSED'
                              ? 'bg-status-success'
                              : tc.status === 'PENDING' || tc.status === 'SKIPPED'
                              ? 'bg-text-muted'
                              : 'bg-status-error'
                          }`}
                        />
                        <span className="text-text-primary">{tc.name}</span>
                        <span className="text-text-muted">({tc.partition})</span>
                      </div>
                      <span
                        className={
                          tc.status === 'PASSED'
                            ? 'text-status-success'
                            : tc.status === 'PENDING' || tc.status === 'SKIPPED'
                            ? 'text-text-muted'
                            : 'text-status-error'
                        }
                      >
                        {tc.status}{tc.durationMs !== undefined && tc.status !== 'PENDING' ? ` (${tc.durationMs.toFixed(1)}ms)` : ''}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeTerminalTab === 'system' && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                <div className="bg-bg-panel p-2.5 rounded border border-border-subtle">
                  <span className="text-text-muted block text-[11px]">Execution Status</span>
                  <span className="font-semibold text-text-primary">{executionResult.status} (Code {executionResult.exitCode})</span>
                </div>
                <div className="bg-bg-panel p-2.5 rounded border border-border-subtle">
                  <span className="text-text-muted block text-[11px]">Wall Clock Duration</span>
                  <span className="font-semibold text-text-primary">{executionResult.durationMs} ms</span>
                </div>
                <div className="bg-bg-panel p-2.5 rounded border border-border-subtle">
                  <span className="text-text-muted block text-[11px]">Resident Memory (RSS)</span>
                  <span className="font-semibold text-text-primary">{executionResult.memoryUsedMb} MB</span>
                </div>
                <div className="bg-bg-panel p-2.5 rounded border border-border-subtle">
                  <span className="text-text-muted block text-[11px]">Sandbox User / Isolation</span>
                  <span className="font-semibold text-text-primary">UID 1000 / Net: None</span>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
