import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Badge } from '../common/Badge';
import { TestTube2, CheckCircle, XCircle, AlertCircle } from 'lucide-react';

export const TestingPanel: React.FC = () => {
  const { testSuiteData, isAnalyzing } = useWorkspace();

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Generating 5-partition automated test suite...</span>
      </div>
    );
  }

  const { cases, passedCount, failedCount, totalCount } = testSuiteData;

  return (
    <div className="p-4 space-y-5 overflow-y-auto h-full text-xs">
      {/* Test Execution Summary Banner */}
      <div className="bg-bg-subtle p-3.5 rounded border border-border-subtle flex items-center justify-between">
        <div className="space-y-1">
          <span className="font-semibold text-text-primary text-sm flex items-center space-x-1.5">
            <TestTube2 className="w-4 h-4 text-accent-primary" />
            <span>5-Partition Test Evaluation</span>
          </span>
          <span className="text-text-muted text-[11px]">
            Normal, Boundary, Invalid, Empty/Null, and Large Input
          </span>
        </div>
        <div className="flex items-center space-x-2">
          <Badge variant={failedCount === 0 ? 'success' : 'high'}>
            {passedCount} / {totalCount} Passed
          </Badge>
        </div>
      </div>

      {/* Test Cases List */}
      <div className="space-y-2.5">
        <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] block">
          Partition Test Cases
        </span>

        <div className="space-y-2">
          {cases.map((tc) => (
            <div
              key={tc.id}
              className={`bg-bg-panel p-3 rounded border transition-colors ${
                tc.status === 'PASSED'
                  ? 'border-border-subtle'
                  : 'border-status-error/40 bg-status-error-bg/30'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <div className="flex items-center space-x-2">
                  {tc.status === 'PASSED' ? (
                    <CheckCircle className="w-4 h-4 text-status-success shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-status-error shrink-0" />
                  )}
                  <span className="font-mono font-medium text-text-primary text-[11px]">
                    {tc.name}
                  </span>
                </div>
                <div className="flex items-center space-x-1.5">
                  {tc.isBehaviorInferred && (
                    <Badge variant="inferred">INFERRED / UNVERIFIED</Badge>
                  )}
                  <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-bg-subtle text-text-muted border border-border-subtle">
                    {tc.partition}
                  </span>
                </div>
              </div>

              <div className="space-y-1 font-mono text-[11px] text-text-secondary pl-6">
                <div>Input: {tc.inputDescription}</div>
                <div className="flex items-center space-x-3 text-text-muted">
                  <span>Expected: {tc.expectedOutput}</span>
                  {tc.actualOutput && (
                    <span
                      className={
                        tc.status === 'PASSED' ? 'text-status-success' : 'text-status-error'
                      }
                    >
                      Actual: {tc.actualOutput}
                    </span>
                  )}
                </div>

                {tc.assertionDiff && (
                  <div className="mt-2 bg-[#0A0D14] p-2 rounded border border-status-error/30 text-status-error text-[10px] space-y-0.5">
                    <div className="flex items-center space-x-1 text-text-primary font-bold">
                      <AlertCircle className="w-3 h-3 text-status-error" />
                      <span>Assertion Diff Failure</span>
                    </div>
                    <div>- Expected: {tc.assertionDiff.expected}</div>
                    <div>+ Received: {tc.assertionDiff.received}</div>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Generated Pytest Source Code Snippet */}
      <div className="space-y-1.5 pt-1">
        <span className="font-medium text-text-muted uppercase tracking-wider text-[11px]">
          Executable Pytest Harness Source
        </span>
        <pre className="bg-[#0A0D14] p-3 rounded border border-border-subtle font-mono text-[11px] text-text-code overflow-x-auto whitespace-pre leading-relaxed">
          {testSuiteData.testCode}
        </pre>
      </div>
    </div>
  );
};
