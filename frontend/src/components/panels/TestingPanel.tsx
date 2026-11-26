import React, { useState } from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Badge } from '../common/Badge';
import {
  TestTube2,
  CheckCircle,
  XCircle,
  AlertCircle,
  AlertTriangle,
  Play,
  Sparkles,
  ShieldCheck,
  HelpCircle,
  Check,
  Clock,
  Terminal,
} from 'lucide-react';

const ALL_PARTITIONS: Array<{ key: string; label: string }> = [
  { key: 'NORMAL', label: 'Normal' },
  { key: 'BOUNDARY', label: 'Boundary' },
  { key: 'INVALID', label: 'Invalid' },
  { key: 'EMPTY_NULL', label: 'Empty / Null' },
  { key: 'LARGE_INPUT', label: 'Large Input' },
];

export const TestingPanel: React.FC = () => {
  const {
    testSuiteData,
    isAnalyzing,
    isRunningTests,
    isVerifyingPatch,
    testingError,
    testConstraints,
    setTestConstraints,
    generateTests,
    runGeneratedTests,
    requestAmbiguityClarification,
    confirmInferredExpectations,
    debugData,
    patchVerification,
    runPatchVerification,
    applyCorrectionPatch,
  } = useWorkspace();

  const [clarificationDrafts, setClarificationDrafts] = useState<Record<string, string>>({});

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-accent-primary border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Synthesizing grounded 5-partition Pytest suite and running AST validator...</span>
      </div>
    );
  }

  const {
    cases,
    passedCount,
    failedCount,
    errorCount,
    skippedCount = 0,
    timeoutCount = 0,
    totalCount,
    validation,
    inapplicablePartitions = [],
    ambiguities = [],
  } = testSuiteData;

  const canRunTests = Boolean(testSuiteData.suiteId) && (!validation || validation.isValid);
  const canVerifyPatch = Boolean(testSuiteData.suiteId) && Boolean(debugData.suggestedPatch || debugData.patchId) && (!validation || validation.isValid);

  return (
    <div className="p-4 space-y-4 overflow-y-auto h-full text-xs">
      {/* Grounding Constraints Input & Primary Actions */}
      <div className="bg-bg-subtle p-3 rounded border border-border-subtle space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-text-primary text-sm flex items-center space-x-1.5">
            <TestTube2 className="w-4 h-4 text-accent-primary" />
            <span>Automated Test Generation & Sandbox Runner</span>
          </span>
          <div className="flex items-center space-x-1.5">
            {testSuiteData.isDemo && <Badge variant="demo">Preview Fixture</Badge>}
            {testSuiteData.hasExecuted && (
              <Badge variant={failedCount === 0 && errorCount === 0 && timeoutCount === 0 ? 'success' : 'high'}>
                {passedCount} / {totalCount} Passed
              </Badge>
            )}
          </div>
        </div>

        <div className="space-y-1">
          <label className="text-[11px] text-text-muted block">
            Optional User Constraints / Behavioral Contract (used as DOCUMENTED grounding)
          </label>
          <input
            type="text"
            value={testConstraints}
            onChange={(e) => setTestConstraints(e.target.value)}
            placeholder="e.g., Return -1 when element is missing; raise ValueError on non-list input"
            className="w-full bg-[#0A0D14] border border-border-subtle rounded px-2.5 py-1.5 text-[11px] text-text-primary placeholder:text-text-muted focus:outline-none focus:border-accent-primary"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => generateTests(testConstraints)}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded bg-accent-primary hover:bg-accent-primary/90 text-white font-medium transition-colors"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Generate Tests</span>
          </button>

          <button
            type="button"
            disabled={!canRunTests || isRunningTests}
            onClick={runGeneratedTests}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded bg-status-success/15 hover:bg-status-success/25 disabled:opacity-40 disabled:cursor-not-allowed text-status-success border border-status-success/40 font-medium transition-colors"
          >
            <Play className="w-3.5 h-3.5" />
            <span>{isRunningTests ? 'Executing in Sandbox...' : 'Run Tests in Sandbox'}</span>
          </button>

          {testSuiteData.suiteId && (
            <button
              type="button"
              onClick={requestAmbiguityClarification}
              className="flex items-center space-x-1.5 px-2.5 py-1.5 rounded bg-bg-panel hover:bg-bg-hover text-text-secondary border border-border-subtle transition-colors"
            >
              <HelpCircle className="w-3.5 h-3.5 text-status-warning" />
              <span>Clarify Ambiguities</span>
            </button>
          )}
        </div>
      </div>

      {/* Offline / Error Alerts */}
      {testSuiteData.aiAvailable === false && (
        <div className="bg-status-warning/10 border border-status-warning/30 text-status-warning p-3 rounded space-y-1 text-[11px]">
          <div className="flex items-center space-x-1.5 font-semibold">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>AI Test Generator Unavailable</span>
          </div>
          <p>{testSuiteData.errorDetail || 'Start Ollama (Qwen2.5-Coder) to synthesize grounded Pytest suites.'}</p>
        </div>
      )}

      {testingError && (
        <div className="bg-status-error-bg/70 border border-status-error/40 text-status-error p-3 rounded flex items-start space-x-2 text-[11px]">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{testingError}</span>
        </div>
      )}

      {/* AI Provenance & Grounding Metadata */}
      {testSuiteData.aiProvenance && (
        <div className="bg-bg-subtle px-3 py-2 rounded border border-border-subtle flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-text-muted">
          <span className="text-accent-ai">Model: {testSuiteData.aiProvenance.model}</span>
          <span>Scope: {testSuiteData.aiProvenance.contextScope}</span>
          {testSuiteData.groundingSource && (
            <span>Grounding: {testSuiteData.groundingSource}</span>
          )}
        </div>
      )}

      {/* AST Validation Gate Status */}
      {validation && (
        <div
          className={`p-3 rounded border space-y-2 ${
            validation.isValid
              ? 'bg-bg-panel border-border-subtle'
              : 'bg-status-error-bg/60 border-status-error/40'
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="font-semibold text-text-primary flex items-center space-x-1.5">
              <ShieldCheck className={`w-4 h-4 ${validation.isValid ? 'text-status-success' : 'text-status-error'}`} />
              <span>AST Test Validation & Tautology Filter</span>
            </span>
            <Badge variant={validation.isValid ? 'success' : 'high'}>
              {validation.status}
            </Badge>
          </div>
          {validation.findings.length > 0 ? (
            <div className="space-y-1.5">
              {validation.findings.map((f, i) => (
                <div key={i} className="bg-[#0A0D14] p-2 rounded border border-status-error/30 text-[11px] font-mono text-status-error">
                  [{f.ruleId} Line {f.line}] {f.message} — {f.recommendedAction}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-[11px] text-text-muted">
              Parsed clean AST across {validation.validatedTestNames.length} test functions; zero tautological assertions or restricted security constructs detected.
            </p>
          )}
        </div>
      )}

      {/* Five Partitions Overview */}
      <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-2">
        <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] block">
          Five Required Test Partitions
        </span>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-1.5">
          {ALL_PARTITIONS.map((p) => {
            const count =
              testSuiteData.partitionDistribution?.[p.key] ??
              cases.filter((c) => c.partition === p.key).length;
            const inapp = inapplicablePartitions.find((ip) => ip.partition === p.key);
            return (
              <div
                key={p.key}
                className="bg-bg-subtle px-2 py-1.5 rounded border border-border-subtle flex items-center justify-between text-[11px]"
                title={inapp ? `Not applicable: ${inapp.reason}` : `${count} tests`}
              >
                <span className="text-text-secondary truncate">{p.label}</span>
                <span className="font-mono text-text-primary font-semibold">{inapp && count === 0 ? 'N/A' : count}</span>
              </div>
            );
          })}
        </div>
        {inapplicablePartitions.length > 0 && (
          <div className="space-y-1 pt-1">
            {inapplicablePartitions.map((ip, idx) => (
              <div key={idx} className="text-[11px] text-text-muted">
                <span className="font-mono text-text-secondary">{ip.partition} excluded:</span> {ip.reason}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Ambiguous Behavior Review & Confirmation */}
      {(ambiguities.length > 0 || testSuiteData.requiresUserReview) && (
        <div className="bg-status-warning/10 border border-status-warning/30 p-3.5 rounded space-y-3">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-status-warning flex items-center space-x-1.5">
              <HelpCircle className="w-4 h-4" />
              <span>Expected Behavior Review Required (Inferred Assumptions)</span>
            </span>
            {testSuiteData.suiteId && (
              <button
                type="button"
                onClick={() => confirmInferredExpectations({ confirmAllInferred: true })}
                className="px-2.5 py-1 rounded bg-status-success/20 hover:bg-status-success/30 text-status-success border border-status-success/40 font-medium text-[11px]"
              >
                Confirm All Inferred Expectations
              </button>
            )}
          </div>

          <p className="text-[11px] text-text-secondary leading-relaxed">
            Assertions labeled <span className="font-mono text-[#C084FC]">INFERRED / UNVERIFIED</span> are derived from implementation patterns rather than documented contracts. Review or confirm before treating them as established ground truth.
          </p>

          {ambiguities.map((amb) => (
            <div key={amb.id} className="bg-[#0A0D14] p-2.5 rounded border border-border-subtle space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-mono text-text-primary font-semibold">{amb.targetFunction}</span>
                <Badge variant={amb.resolved ? 'success' : 'inferred'}>
                  {amb.resolved ? 'USER_CONFIRMED' : 'INFERRED / UNVERIFIED'}
                </Badge>
              </div>
              <div className="text-[11px] text-text-secondary">{amb.ambiguityDescription}</div>
              <div className="text-[11px] text-status-info font-medium">Question: {amb.clarificationQuestion}</div>
              <div className="text-[11px] font-mono text-text-muted">
                Inferred expectation: {amb.inferredExpectation}
              </div>
              {!amb.resolved && testSuiteData.suiteId && (
                <div className="flex items-center space-x-2 pt-1">
                  <input
                    type="text"
                    value={clarificationDrafts[amb.id] ?? amb.inferredExpectation}
                    onChange={(e) =>
                      setClarificationDrafts((prev) => ({ ...prev, [amb.id]: e.target.value }))
                    }
                    className="flex-1 bg-bg-panel border border-border-subtle rounded px-2 py-1 text-[11px] text-text-primary font-mono"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      confirmInferredExpectations({
                        clarificationAnswers: {
                          [amb.id]: clarificationDrafts[amb.id] ?? amb.inferredExpectation,
                        },
                      })
                    }
                    className="px-2.5 py-1 rounded bg-accent-primary/20 hover:bg-accent-primary/30 text-accent-primary border border-accent-primary/40 text-[11px]"
                  >
                    Confirm
                  </button>
                </div>
              )}
              {amb.resolved && amb.confirmedExpectation && (
                <div className="text-[11px] text-status-success font-mono">
                  Confirmed contract: {amb.confirmedExpectation}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Execution Summary Strip */}
      {testSuiteData.hasExecuted && (
        <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-text-primary">Sandbox Execution Report</span>
            <div className="flex items-center space-x-3 font-mono text-[11px]">
              <span className="text-status-success">Passed: {passedCount}</span>
              <span className="text-status-error">Failed: {failedCount}</span>
              <span className="text-status-warning">Errors: {errorCount}</span>
              <span>Skipped: {skippedCount}</span>
              {timeoutCount > 0 && <span className="text-status-error">Timeout: {timeoutCount}</span>}
              {testSuiteData.durationMs !== undefined && (
                <span className="text-text-muted flex items-center space-x-1">
                  <Clock className="w-3 h-3" />
                  <span>{testSuiteData.durationMs.toFixed(1)}ms</span>
                </span>
              )}
            </div>
          </div>

          {testSuiteData.infrastructureOrCollectionError && (
            <div className="bg-status-error-bg/60 border border-status-error/40 p-2 rounded font-mono text-[11px] text-status-error">
              [{testSuiteData.executionStatus}] {testSuiteData.infrastructureOrCollectionError}
            </div>
          )}

          {testSuiteData.isTruncated && (
            <div className="text-[11px] text-status-warning">
              Notice: Execution output exceeded 64 KB limit and was truncated cleanly.
            </div>
          )}
        </div>
      )}

      {/* Individual Test Cases & Results */}
      <div className="space-y-2">
        <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] block">
          Test Specifications & Execution Outcomes ({cases.length})
        </span>

        <div className="space-y-2">
          {cases.map((tc) => {
            const isFailLike = tc.status === 'FAILED' || tc.status === 'ERROR' || tc.status === 'TIMEOUT';
            return (
              <div
                key={tc.id}
                className={`bg-bg-panel p-3 rounded border transition-colors ${
                  tc.status === 'PASSED'
                    ? 'border-status-success/30'
                    : isFailLike
                    ? 'border-status-error/40 bg-status-error-bg/25'
                    : 'border-border-subtle'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <div className="flex items-center space-x-2">
                    {tc.status === 'PASSED' ? (
                      <CheckCircle className="w-4 h-4 text-status-success shrink-0" />
                    ) : isFailLike ? (
                      <XCircle className="w-4 h-4 text-status-error shrink-0" />
                    ) : (
                      <Clock className="w-4 h-4 text-text-muted shrink-0" />
                    )}
                    <span className="font-mono font-medium text-text-primary text-[11px]">
                      {tc.name}
                    </span>
                    {tc.sourceLine && (
                      <span className="text-[10px] font-mono text-text-muted">L{tc.sourceLine}</span>
                    )}
                  </div>
                  <div className="flex items-center space-x-1.5">
                    <Badge
                      variant={
                        tc.provenance === 'INFERRED / UNVERIFIED' || tc.isBehaviorInferred
                          ? 'inferred'
                          : tc.provenance === 'USER_CONFIRMED'
                          ? 'success'
                          : 'deterministic'
                      }
                    >
                      {tc.provenance || (tc.isBehaviorInferred ? 'INFERRED / UNVERIFIED' : 'DOCUMENTED')}
                    </Badge>
                    <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-bg-subtle text-text-muted border border-border-subtle">
                      {tc.partition}
                    </span>
                    {tc.durationMs !== undefined && tc.status !== 'PENDING' && (
                      <span className="text-[10px] font-mono text-text-muted">
                        {tc.durationMs.toFixed(1)}ms
                      </span>
                    )}
                  </div>
                </div>

                <div className="space-y-1 font-mono text-[11px] text-text-secondary pl-6">
                  <div>Input: {tc.inputDescription}</div>
                  <div className="text-text-muted">
                    Expected: {tc.expectedOutput}
                    {tc.groundingReference && (
                      <span className="text-[10px] ml-2 text-text-muted/80">
                        ({tc.groundingReference})
                      </span>
                    )}
                  </div>
                  {tc.actualOutput && (
                    <div className={tc.status === 'PASSED' ? 'text-status-success' : 'text-status-error'}>
                      Actual: {tc.actualOutput}
                    </div>
                  )}

                  {tc.isBehaviorInferred && !tc.isUserConfirmed && testSuiteData.suiteId && (
                    <div className="pt-1">
                      <button
                        type="button"
                        onClick={() => confirmInferredExpectations({ confirmedTestNames: [tc.name] })}
                        className="text-[10px] px-2 py-0.5 rounded bg-bg-subtle hover:bg-bg-hover text-accent-primary border border-border-subtle"
                      >
                        Confirm This Expectation
                      </button>
                    </div>
                  )}

                  {tc.assertionDiff && (
                    <div className="mt-2 bg-[#0A0D14] p-2 rounded border border-status-error/30 text-status-error text-[10px] space-y-0.5">
                      <div className="flex items-center space-x-1 text-text-primary font-bold">
                        <AlertCircle className="w-3 h-3 text-status-error" />
                        <span>Assertion Diff</span>
                      </div>
                      <div>- Expected: {tc.assertionDiff.expected}</div>
                      <div>+ Received: {tc.assertionDiff.received}</div>
                    </div>
                  )}

                  {tc.traceback && isFailLike && (
                    <pre className="mt-1.5 bg-[#0A0D14] p-2 rounded border border-border-subtle text-[10px] text-status-error/90 overflow-x-auto whitespace-pre-wrap">
                      {tc.traceback}
                    </pre>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Automated Patch Verification Section */}
      {(canVerifyPatch || patchVerification) && (
        <div className="bg-bg-subtle p-3.5 rounded border border-border-subtle space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="font-semibold text-text-primary block">Automated Patch Verification</span>
              <span className="text-[11px] text-text-muted">
                Executes original vs. patched implementation against the fixed suite inside Docker.
              </span>
            </div>
            <button
              type="button"
              disabled={!canVerifyPatch || isVerifyingPatch}
              onClick={runPatchVerification}
              className="px-3 py-1.5 rounded bg-accent-ai hover:bg-accent-ai/90 disabled:opacity-40 text-white font-medium text-[11px] transition-colors"
            >
              {isVerifyingPatch ? 'Verifying Original vs Patch...' : 'Verify Patch Against Suite'}
            </button>
          </div>

          {patchVerification && (
            <div className="space-y-3 pt-1">
              <div className="grid grid-cols-2 gap-2 text-[11px]">
                <div className="bg-bg-panel p-2.5 rounded border border-border-subtle">
                  <div className="text-text-muted uppercase text-[10px]">Pre-Patch (Original)</div>
                  <div className="font-mono text-text-primary mt-0.5">
                    {patchVerification.prePatchResults.passed} passed / {patchVerification.prePatchResults.failed + patchVerification.prePatchResults.errors + patchVerification.prePatchResults.timeouts} failing ({patchVerification.prePatchResults.total} total)
                  </div>
                </div>
                <div className="bg-bg-panel p-2.5 rounded border border-border-subtle">
                  <div className="text-text-muted uppercase text-[10px]">Post-Patch (Candidate)</div>
                  <div className={`font-mono mt-0.5 ${patchVerification.verified ? 'text-status-success' : 'text-status-error'}`}>
                    {patchVerification.postPatchResults.passed} passed / {patchVerification.postPatchResults.failed + patchVerification.postPatchResults.errors + patchVerification.postPatchResults.timeouts} failing ({patchVerification.postPatchResults.total} total)
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 text-[11px] font-mono">
                <Badge variant="success">Newly Passing: {patchVerification.newlyPassingTests.length}</Badge>
                <Badge variant={patchVerification.regressionsObserved.length > 0 ? 'high' : 'deterministic'}>
                  Observed Regressions: {patchVerification.regressionsObserved.length}
                </Badge>
                <Badge variant={patchVerification.persistentFailures.length > 0 ? 'medium' : 'deterministic'}>
                  Persistent Failures: {patchVerification.persistentFailures.length}
                </Badge>
              </div>

              {patchVerification.transitions.length > 0 && (
                <div className="bg-[#0A0D14] p-2.5 rounded border border-border-subtle space-y-1 font-mono text-[11px]">
                  {patchVerification.transitions.map((t) => (
                    <div key={t.testName} className="flex items-center justify-between">
                      <span className="text-text-secondary truncate">{t.testName}</span>
                      <span
                        className={
                          t.transitionType === 'FIXED' || t.transitionType === 'STILL_PASSING'
                            ? 'text-status-success'
                            : 'text-status-error'
                        }
                      >
                        {t.preStatus} -&gt; {t.postStatus} ({t.transitionType})
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {/* Mandatory Engineering Limitation Notice */}
              <div className="bg-status-warning/10 border border-status-warning/30 rounded p-2.5 text-[11px] space-y-1.5 text-text-secondary">
                <div className="font-semibold text-status-warning">Engineering Verification Boundaries</div>
                <p>{patchVerification.disclaimer}</p>
                <ul className="list-disc pl-4 space-y-0.5 text-text-muted">
                  {patchVerification.limitations.map((lim, idx) => (
                    <li key={idx}>{lim}</li>
                  ))}
                </ul>
              </div>

              {debugData.suggestedPatch && (
                <button
                  type="button"
                  onClick={applyCorrectionPatch}
                  className="w-full flex items-center justify-center space-x-1.5 py-1.5 bg-status-success/15 hover:bg-status-success/25 text-status-success rounded border border-status-success/40 transition-colors font-medium"
                >
                  <Check className="w-3.5 h-3.5" />
                  <span>Apply Correction to Monaco Editor</span>
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {/* Pytest Terminal Output */}
      {(testSuiteData.stdout || testSuiteData.stderr) && (
        <div className="space-y-1.5">
          <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] flex items-center space-x-1.5">
            <Terminal className="w-3.5 h-3.5" />
            <span>Sandbox Pytest Output</span>
          </span>
          <pre className="bg-[#0A0D14] p-3 rounded border border-border-subtle font-mono text-[11px] text-text-code overflow-x-auto max-h-48 whitespace-pre-wrap">
            {`${testSuiteData.stdout || ''}${testSuiteData.stderr ? `\n${testSuiteData.stderr}` : ''}`}
          </pre>
        </div>
      )}

      {/* Generated Pytest Source Code Snippet */}
      {testSuiteData.testCode && (
        <div className="space-y-1.5 pt-1">
          <span className="font-medium text-text-muted uppercase tracking-wider text-[11px]">
            Executable Pytest Harness Source
          </span>
          <pre className="bg-[#0A0D14] p-3 rounded border border-border-subtle font-mono text-[11px] text-text-code overflow-x-auto whitespace-pre leading-relaxed">
            {testSuiteData.testCode}
          </pre>
        </div>
      )}
    </div>
  );
};
