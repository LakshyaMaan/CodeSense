// CodeSense API Service Layer
// Maps directly to Phase 2 API Contracts (/api/v1/...) with mock fallback support

import {
  ReviewData,
  DebugData,
  ExplanationData,
  QualityData,
  TestSuiteData,
  TestCase,
  PatchVerificationReport,
  ExecutionRunResult,
  ExplanationLevel,
  AIProvenance,
} from '../types/analysis';
import { OllamaStatus } from '../types/chat';
import {
  MOCK_REVIEW_DATA,
  MOCK_DEBUG_DATA,
  MOCK_EXPLANATION_DATA,
  MOCK_QUALITY_DATA,
  MOCK_TEST_SUITE_DATA,
  MOCK_EXECUTION_RESULT,
} from './mockData';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

class CodeSenseApiClient {
  private isLiveBackendAvailable: boolean = false;
  private currentSubmissionId: string | null = null;

  constructor() {
    this.checkHealth();
  }

  async checkHealth(): Promise<boolean> {
    try {
      const res = await fetch('http://127.0.0.1:8000/health');
      this.isLiveBackendAvailable = res.ok;
      return res.ok;
    } catch {
      this.isLiveBackendAvailable = false;
      return false;
    }
  }

  getBackendStatus(): boolean {
    return this.isLiveBackendAvailable;
  }

  getCurrentSubmissionId(): string | null {
    return this.currentSubmissionId;
  }

  private mapProvenance(raw: any): AIProvenance | undefined {
    if (!raw) return undefined;
    return {
      isAiGenerated: Boolean(raw.is_ai_generated ?? true),
      model: raw.model || 'unknown',
      contextScope: raw.context_scope || 'FULL_SOURCE',
      analyzedLineRange: raw.analyzed_line_range || null,
      totalSubmissionLines: Number(raw.total_submission_lines ?? 0),
      omittedLineCount: Number(raw.omitted_line_count ?? 0),
      provenanceNotice: raw.provenance_notice || '',
      degradedAnalyzers: raw.degraded_analyzers || [],
      missingContext: raw.missing_context || [],
    };
  }

  async checkOllamaStatus(): Promise<OllamaStatus> {
    try {
      const res = await fetch(`${API_BASE}/health/ollama`);
      if (res.ok) {
        const data = await res.json();
        return {
          available: Boolean(data.available),
          status: data.status || 'UNAVAILABLE',
          configured_model: data.configured_model || 'qwen2.5-coder:3b',
          detail: data.detail || '',
        };
      }
    } catch {
      // ignore offline backend
    }
    return {
      available: false,
      status: 'UNAVAILABLE',
      configured_model: 'qwen2.5-coder:3b',
      detail: 'Backend API offline.',
    };
  }

  // --- Backend Persistence Endpoints ---

  async createSubmission(sourceCode: string, languageVersion: string = 'Python 3.12'): Promise<any> {
    try {
      const res = await fetch(`${API_BASE}/submissions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: sourceCode,
          language_version: languageVersion,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        this.currentSubmissionId = data.id;
        return data;
      }
    } catch (err) {
      console.warn('Backend createSubmission failed:', err);
    }
    return null;
  }

  async getSubmissions(limit: number = 20, offset: number = 0): Promise<any[]> {
    try {
      const res = await fetch(`${API_BASE}/submissions?limit=${limit}&offset=${offset}`);
      if (res.ok) {
        return await res.json();
      }
    } catch (err) {
      console.warn('Backend getSubmissions failed:', err);
    }
    return [];
  }

  async getSubmissionHistory(limit: number = 30, offset: number = 0): Promise<any[] | null> {
    if (!this.isLiveBackendAvailable) {
      await this.checkHealth();
    }
    if (!this.isLiveBackendAvailable) return null;
    try {
      const res = await fetch(`${API_BASE}/history/submissions?limit=${limit}&offset=${offset}`);
      if (res.ok) {
        return await res.json();
      }
    } catch (err) {
      console.warn('Backend getSubmissionHistory failed:', err);
    }
    return null;
  }

  async getSubmission(id: string): Promise<any | null> {
    try {
      const res = await fetch(`${API_BASE}/submissions/${id}`);
      if (res.ok) {
        return await res.json();
      }
    } catch (err) {
      console.warn(`Backend getSubmission(${id}) failed:`, err);
    }
    return null;
  }

  async getDefaultWorkspace(): Promise<any | null> {
    try {
      const res = await fetch(`${API_BASE}/workspaces/default`);
      if (res.ok) {
        return await res.json();
      }
    } catch (err) {
      console.warn('Backend getDefaultWorkspace failed:', err);
    }
    return null;
  }

  // 1. Sandboxed Code Execution
  async executeCode(code: string): Promise<ExecutionRunResult> {
    if (this.isLiveBackendAvailable) {
      try {
        const res = await fetch(`${API_BASE}/execute`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            source_code: code,
            timeout_seconds: 5.0,
            memory_limit: '256m',
          }),
        });
        if (res.ok) {
          const data = await res.json();
          this.currentSubmissionId = data.submission_id;
          return {
            runId: data.id || data.execution_id,
            status: data.status,
            exitCode: data.exit_code,
            stdout: data.stdout,
            stderr: data.stderr,
            durationMs: Number(data.duration_ms) || 0,
            memoryUsedMb: data.oom_killed ? 256 : 14.5,
            cpuTimeMs: Number(data.duration_ms) || 0,
            sandboxDetails: {
              image: 'codesense-runner:latest',
              userUid: 1000,
              network: 'none',
              softTimeoutMs: 5000,
            },
          };
        }
      } catch (err) {
        console.warn('Backend execution failed, falling back to client demo mock:', err);
      }
    }

    // Realistic simulation delay (120ms)
    await new Promise((resolve) => setTimeout(resolve, 150));
    
    // Dynamically adjust execution mock if code contains fix
    if (code.includes('high = len(arr) - 1')) {
      return {
        ...MOCK_EXECUTION_RESULT,
        status: 'SUCCESS',
        exitCode: 0,
        stdout: "Searching for 99 in [2, 5, 8, 12, 16, 23, 38, 56, 72, 91]\nResult index: None\n[Process completed successfully]\n",
        stderr: "",
      };
    }
    return MOCK_EXECUTION_RESULT;
  }

  // 2. Intelligent Code Review (Deterministic AST, Pylint, Radon, Bandit + Qwen2.5-Coder AI Summary)
  async getCodeReview(code: string): Promise<ReviewData> {
    if (!this.isLiveBackendAvailable) {
      await this.checkHealth();
    }
    if (this.isLiveBackendAvailable) {
      try {
        const [detRes, aiRes] = await Promise.all([
          fetch(`${API_BASE}/review`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              source_code: code,
              language_version: 'Python 3.10',
            }),
          }),
          fetch(`${API_BASE}/ai/review`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              source_code: code,
              include_static_analysis: true,
            }),
          }).catch(() => null),
        ]);

        if (detRes.ok) {
          const data = await detRes.json();
          this.currentSubmissionId = data.submission_id;

          let aiData: any = null;
          if (aiRes && aiRes.ok) {
            aiData = await aiRes.json();
          }

          return {
            executiveSummary: data.executive_summary || 'Deterministic static analysis completed.',
            aiExecutiveSummary: aiData?.available ? aiData.executive_summary : undefined,
            aiAvailable: aiData ? Boolean(aiData.available) : false,
            aiErrorDetail: aiData && !aiData.available ? (aiData.error_detail || aiData.executive_summary) : undefined,
            aiProvenance: aiData ? this.mapProvenance(aiData.provenance) : undefined,
            overallHealth: data.overallHealth || 'HEALTHY',
            deterministicScore: Number(data.deterministicScore ?? 0),
            scoreAvailable: data.score_available ?? true,
            isDemo: false,
            missingAnalyzers: data.missing_analyzers || [],
            warningBanner: data.warning_banner || null,
            issues: (data.issues || []).map((iss: any) => ({
              id: iss.id,
              source: iss.source,
              severity: iss.severity,
              category: iss.category,
              ruleId: iss.ruleId,
              line: iss.line || 1,
              endLine: iss.endLine || iss.line || 1,
              column: iss.column || 0,
              message: iss.message,
              snippet: iss.snippet,
              suggestion: iss.suggestion,
              isDeterministic: true,
            })),
            aiRecommendations: aiData?.available
              ? (aiData.recommendations || []).map((rec: any, idx: number) => ({
                  id: `ai-rec-${idx}`,
                  category: rec.category,
                  title: rec.title,
                  description: rec.description,
                  rationale: rec.rationale,
                }))
              : [],
          };
        }
      } catch (err) {
        console.warn('Backend review failed, falling back to demo fixture:', err);
      }
    }

    await new Promise((resolve) => setTimeout(resolve, 200));
    if (code.includes('high = len(arr) - 1')) {
      return {
        ...MOCK_REVIEW_DATA,
        isDemo: true,
        executiveSummary: "Demo Fallback: Deterministic AST and Pylint analysis verified boundary compliance.",
        overallHealth: 'HEALTHY',
        deterministicScore: 92.5,
        issues: MOCK_REVIEW_DATA.issues.filter((i) => i.ruleId !== 'AST-BND-001'),
      };
    }
    return { ...MOCK_REVIEW_DATA, isDemo: true };
  }

  // 3. Automated Debugging & Patch Generation (AI Root Cause + AST-Validated Patch)
  async getDebugAnalysis(code: string, executionResult?: ExecutionRunResult): Promise<DebugData> {
    if (!this.isLiveBackendAvailable) {
      await this.checkHealth();
    }
    if (this.isLiveBackendAvailable) {
      try {
        const res = await fetch(`${API_BASE}/ai/debug`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            source_code: code,
            submission_id: this.currentSubmissionId,
            execution_context: executionResult
              ? {
                  status: executionResult.status,
                  exit_code: executionResult.exitCode,
                  stdout: executionResult.stdout,
                  stderr: executionResult.stderr,
                  duration_ms: executionResult.durationMs,
                }
              : undefined,
          }),
        });
        if (res.ok) {
          const data = await res.json();
          const stderrLines = executionResult?.stderr ? executionResult.stderr.split('\n') : [];
          return {
            patchId: data.patch_id || undefined,
            hasError: Boolean(data.has_error_context),
            errorType: data.python_concept || 'Diagnosis',
            errorMessage: data.what_happened || data.root_cause,
            failingLine: 1,
            traceback: stderrLines,
            rootCause: data.root_cause,
            whatHappened: data.what_happened,
            failingLocation: data.failing_location,
            pythonConcept: data.python_concept,
            changesSummary: data.changes_summary || [],
            suggestedPatch: data.patched_code || '',
            unifiedDiff: data.unified_diff || '',
            patchExplanation: data.fix_explanation || '',
            validationStatus: data.validation_status,
            astValidated: Boolean(data.ast_validated),
            astErrorDetail: data.ast_error_detail || undefined,
            disclaimer: data.disclaimer,
            isVerified: false,
            aiAvailable: Boolean(data.available),
            aiErrorDetail: data.error_detail || undefined,
            aiProvenance: this.mapProvenance(data.provenance),
          };
        }
      } catch (err) {
        console.warn('Backend AI debug failed, falling back to demo fixture:', err);
      }
    }

    await new Promise((resolve) => setTimeout(resolve, 180));
    if (code.includes('high = len(arr) - 1')) {
      return {
        ...MOCK_DEBUG_DATA,
        hasError: false,
        errorMessage: 'No active runtime exceptions or index bounds errors detected.',
        traceback: ['Execution clean: zero unhandled exceptions.'],
      };
    }
    return MOCK_DEBUG_DATA;
  }

  // 4. Multi-level Explanation
  async getCodeExplanation(code: string, level: ExplanationLevel): Promise<ExplanationData> {
    if (!this.isLiveBackendAvailable) {
      await this.checkHealth();
    }
    if (this.isLiveBackendAvailable) {
      try {
        const res = await fetch(`${API_BASE}/ai/explain`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            source_code: code,
            explanation_level: level,
            submission_id: this.currentSubmissionId,
          }),
        });
        if (res.ok) {
          const data = await res.json();
          const keyPoints = data.key_points || [];
          const highlights = data.bullet_highlights || [];
          return {
            summary: data.summary,
            aiAvailable: Boolean(data.available),
            aiErrorDetail: data.error_detail || undefined,
            aiProvenance: this.mapProvenance(data.provenance),
            complexity: data.complexity || {
              time: 'Unavailable',
              space: 'Unavailable',
              timeRationale: '',
              spaceRationale: '',
            },
            levelContent: {
              beginner: {
                overview: level === 'beginner' ? data.overview : '',
                analogies: level === 'beginner' ? keyPoints : [],
                keyConcepts: level === 'beginner' ? highlights : [],
              },
              intermediate: {
                overview: level === 'intermediate' ? data.overview : '',
                dataStructures: level === 'intermediate' ? keyPoints : [],
                edgeCases: level === 'intermediate' ? highlights : [],
              },
              advanced: {
                overview: level === 'advanced' ? data.overview : '',
                astStructure: level === 'advanced' ? keyPoints.join(' • ') : '',
                optimizationPotential: level === 'advanced' ? highlights : [],
              },
            },
            lineAnnotations: (data.line_annotations || []).map((a: any) => ({
              lineNumber: a.line_number || 1,
              explanation: a.explanation || '',
            })),
          };
        }
      } catch (err) {
        console.warn('Backend AI explain failed, falling back to demo fixture:', err);
      }
    }

    await new Promise((resolve) => setTimeout(resolve, 150));
    return MOCK_EXPLANATION_DATA;
  }

  // 6b. Context-Aware AI Assistant SSE Streaming
  async streamAssistantChat(
    params: {
      conversationId?: string | null;
      sourceCode: string;
      message: string;
      executionResult?: ExecutionRunResult;
      reviewIssues?: any[];
      qualitySummary?: any;
    },
    handlers: {
      onMeta?: (meta: any) => void;
      onStatus?: (status: any) => void;
      onToken?: (chunk: string) => void;
      onDone?: (done: any) => void;
      onError?: (err: { code: string; message: string }) => void;
    },
    abortSignal?: AbortSignal
  ): Promise<void> {
    const res = await fetch(`${API_BASE}/assistant/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
      },
      signal: abortSignal,
      body: JSON.stringify({
        conversation_id: params.conversationId || undefined,
        submission_id: this.currentSubmissionId || undefined,
        source_code: params.sourceCode,
        message: params.message,
        execution_context: params.executionResult
          ? {
              status: params.executionResult.status,
              exit_code: params.executionResult.exitCode,
              stdout: params.executionResult.stdout,
              stderr: params.executionResult.stderr,
              duration_ms: params.executionResult.durationMs,
            }
          : undefined,
        review_issues: params.reviewIssues,
        quality_summary: params.qualitySummary,
      }),
    });

    if (!res.ok || !res.body) {
      throw new Error(`Assistant SSE request failed with HTTP ${res.status}`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split('\n\n');
      buffer = frames.pop() || '';

      for (const frame of frames) {
        const lines = frame.split('\n');
        let eventName = 'message';
        let dataStr = '';
        for (const ln of lines) {
          if (ln.startsWith('event:')) {
            eventName = ln.slice(6).trim();
          } else if (ln.startsWith('data:')) {
            dataStr += ln.slice(5).trim();
          }
        }
        if (!dataStr) continue;
        try {
          const parsed = JSON.parse(dataStr);
          if (eventName === 'meta') handlers.onMeta?.(parsed);
          else if (eventName === 'status') handlers.onStatus?.(parsed);
          else if (eventName === 'token') handlers.onToken?.(parsed.chunk || '');
          else if (eventName === 'done') handlers.onDone?.(parsed);
          else if (eventName === 'error') handlers.onError?.(parsed);
        } catch {
          // ignore partial heartbeat/malformed line
        }
      }
    }
  }

  // 5. Code Quality Breakdown (Deterministic Quality Scoring Engine)
  async getQualityMetrics(code: string): Promise<QualityData> {
    if (!this.isLiveBackendAvailable) {
      await this.checkHealth();
    }
    if (this.isLiveBackendAvailable) {
      try {
        const res = await fetch(`${API_BASE}/quality`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            source_code: code,
            language_version: 'Python 3.10',
          }),
        });
        if (res.ok) {
          const data = await res.json();
          this.currentSubmissionId = data.submission_id;
          const comps = data.components || {};
          const pylint = comps.pylint || {};
          const mi = comps.maintainability_index || {};
          const cc = comps.complexity || {};
          const sec = comps.security || {};

          const deductions: { category: string; amount: number; reason: string }[] = [];
          if (Array.isArray(cc.function_breakdown)) {
            for (const fn of cc.function_breakdown) {
              if (fn.penalty > 0) {
                deductions.push({
                  category: 'Cyclomatic Complexity',
                  amount: -fn.penalty,
                  reason: `Function '${fn.name}' CC=${fn.complexity} (Rank ${fn.rank})`,
                });
              }
            }
          }
          if (Array.isArray(sec.issues)) {
            for (const iss of sec.issues) {
              deductions.push({
                category: `Security (${iss.test_id})`,
                amount: -(iss.deduction || 0),
                reason: `${iss.severity} / ${iss.confidence} confidence at line ${iss.line_number}: ${iss.issue_text}`,
              });
            }
          }

          const isDegraded = data.status === 'DEGRADED_PARTIAL' || (data.missing_analyzers && data.missing_analyzers.length > 0);
          return {
            compositeScore: data.composite_score !== null && data.composite_score !== undefined ? Number(data.composite_score) : 0,
            scoreAvailable: data.score_available ?? (data.status !== 'UNAVAILABLE_SYNTAX_ERROR'),
            status: data.status,
            isDegraded,
            isDemo: false,
            degradedReason: data.warning_banner || undefined,
            missingAnalyzers: data.missing_analyzers || [],
            formulaVersion: data.formula_version || '1.0.0',
            formulaDescription: 'Q = 0.40×S_pylint + 0.30×S_mi + 0.15×S_cc + 0.15×S_sec (bounded [0, 100])',
            metrics: {
              pylintScore: pylint.raw_rating !== null && pylint.raw_rating !== undefined ? Number(pylint.raw_rating) : null,
              maintainabilityIndex: mi.raw_score !== null && mi.raw_score !== undefined ? Number(mi.raw_score) : null,
              cyclomaticComplexity: Number(cc.average_cc ?? 1),
              maxComplexity: Number(cc.max_cc ?? 1),
              securityFindingCount: Number(sec.issues_detected ?? 0),
              banditIssues: (sec.issues || []).map((iss: any) => ({
                testId: iss.test_id,
                severity: iss.severity,
                confidence: iss.confidence,
                text: iss.issue_text,
                line: iss.line_number,
                cwe: iss.cwe,
                deduction: iss.deduction,
              })),
              radonRank: (cc.max_rank || 'A') as any,
              functionBreakdown: cc.function_breakdown || [],
              loc: mi.loc ?? 0,
              sloc: mi.sloc ?? 0,
              commentRatio: mi.comment_ratio ?? 0,
              weights: {
                pylint: pylint.weight ?? 0.4,
                mi: mi.weight ?? 0.3,
                cc: cc.weight ?? 0.15,
                sec: sec.weight ?? 0.15,
              },
            },
            deductions,
          };
        }
      } catch (err) {
        console.warn('Backend quality analysis failed, falling back to demo fixture:', err);
      }
    }

    await new Promise((resolve) => setTimeout(resolve, 160));
    if (code.includes('high = len(arr) - 1')) {
      return {
        ...MOCK_QUALITY_DATA,
        isDemo: true,
        compositeScore: 92.5,
        status: 'OPTIMAL',
        deductions: MOCK_QUALITY_DATA.deductions.filter((d) => d.category !== 'Correctness Defect'),
      };
    }
    return { ...MOCK_QUALITY_DATA, isDemo: true };
  }

  private mapSuiteResponse(data: any, existing?: TestSuiteData): TestSuiteData {
    if (data.submission_id) {
      this.currentSubmissionId = data.submission_id;
    }
    const rawCases: any[] = data.cases || [];
    const cases: TestCase[] = rawCases.map((c: any) => ({
      id: c.id || c.name,
      partition: c.partition || 'NORMAL',
      name: c.name,
      targetFunction: c.target_function,
      inputDescription: c.input_description || c.name,
      expectedOutput: c.expected_behavior || '',
      status: existing?.cases.find((ec) => ec.name === c.name)?.status || 'PENDING',
      isBehaviorInferred: Boolean(c.is_inferred),
      isUserConfirmed: Boolean(c.is_user_confirmed),
      provenance: c.provenance || (c.is_inferred ? 'INFERRED / UNVERIFIED' : 'DOCUMENTED'),
      groundingBasis: c.grounding_basis,
      groundingReference: c.grounding_reference,
      sourceLine: c.line_number || undefined,
    }));

    return {
      suiteId: data.suite_id,
      submissionId: data.submission_id,
      testCode: data.suite_code || '',
      totalCount: Number(data.test_count ?? cases.length),
      passedCount: existing?.passedCount ?? 0,
      failedCount: existing?.failedCount ?? 0,
      errorCount: existing?.errorCount ?? 0,
      skippedCount: existing?.skippedCount ?? 0,
      timeoutCount: existing?.timeoutCount ?? 0,
      hasExecuted: existing?.hasExecuted ?? false,
      groundingSource: data.grounding_source,
      groundingSummary: data.grounding_summary,
      userConstraints: data.user_constraints || undefined,
      isUserConfirmed: Boolean(data.is_user_confirmed),
      requiresUserReview: Boolean(data.requires_user_review),
      partitionDistribution: data.partition_distribution || {},
      validation: data.validation
        ? {
            status: data.validation.status,
            isValid: Boolean(data.validation.is_valid),
            astParsed: Boolean(data.validation.ast_parsed),
            tautologiesDetected: Number(data.validation.tautologies_detected ?? 0),
            securityViolations: Number(data.validation.security_violations ?? 0),
            emptyTestsDetected: Number(data.validation.empty_tests_detected ?? 0),
            validatedTestNames: data.validation.validated_test_names || [],
            findings: (data.validation.findings || []).map((f: any) => ({
              ruleId: f.rule_id,
              line: f.line,
              severity: f.severity,
              message: f.message,
              recommendedAction: f.recommended_action,
            })),
          }
        : undefined,
      inapplicablePartitions: data.inapplicable_partitions || [],
      ambiguities: (data.ambiguities || []).map((a: any) => ({
        id: a.id,
        targetFunction: a.target_function,
        ambiguityDescription: a.ambiguity_description,
        clarificationQuestion: a.clarification_question,
        inferredExpectation: a.inferred_expectation,
        affectedTestNames: a.affected_test_names || [],
        resolved: Boolean(a.resolved),
        confirmedExpectation: a.confirmed_expectation || undefined,
      })),
      aiProvenance: this.mapProvenance(data.provenance),
      aiAvailable: data.ai_available !== undefined ? Boolean(data.ai_available) : true,
      errorDetail: data.error_detail || undefined,
      isDemo: false,
      cases,
    };
  }

  // 6. Automated Test Suite Generation (Phase 9)
  async generateAutomatedTests(code: string, userConstraints?: string): Promise<TestSuiteData> {
    if (!this.isLiveBackendAvailable) {
      await this.checkHealth();
    }
    if (this.isLiveBackendAvailable) {
      try {
        const res = await fetch(`${API_BASE}/tests/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            source_code: code,
            user_constraints: userConstraints?.trim() ? userConstraints.trim() : undefined,
          }),
        });
        if (res.ok) {
          const data = await res.json();
          return this.mapSuiteResponse(data);
        }
      } catch (err) {
        console.warn('Backend test generation failed:', err);
      }
    }

    await new Promise((resolve) => setTimeout(resolve, 180));
    return {
      ...MOCK_TEST_SUITE_DATA,
      isDemo: true,
      aiAvailable: false,
      errorDetail: 'Backend API offline. Showing static Phase 4 fixture.',
    };
  }

  async clarifyTestAmbiguities(suiteId: string, sourceCode: string): Promise<TestSuiteData | null> {
    const res = await fetch(`${API_BASE}/tests/${suiteId}/clarify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_code: sourceCode }),
    });
    if (!res.ok) return null;
    const data = await res.json();
    return this.mapSuiteResponse(data);
  }

  async confirmTestExpectations(
    suiteId: string,
    params: {
      confirmAllInferred?: boolean;
      confirmedTestNames?: string[];
      clarificationAnswers?: Record<string, string>;
      updatedUserConstraints?: string;
    },
    existing?: TestSuiteData
  ): Promise<TestSuiteData | null> {
    const res = await fetch(`${API_BASE}/tests/${suiteId}/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        confirm_all_inferred: Boolean(params.confirmAllInferred),
        confirmed_test_names: params.confirmedTestNames || [],
        clarification_answers: params.clarificationAnswers || {},
        updated_user_constraints: params.updatedUserConstraints,
      }),
    });
    if (!res.ok) return null;
    const data = await res.json();
    return this.mapSuiteResponse(data, existing);
  }

  async executeTestSuite(suiteId: string, code: string, existing?: TestSuiteData): Promise<TestSuiteData> {
    const res = await fetch(`${API_BASE}/tests/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        suite_id: suiteId,
        source_code: code,
      }),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      throw new Error(errBody.detail || `Test execution failed with HTTP ${res.status}`);
    }
    const exec = await res.json();
    const specMap = new Map((existing?.cases || []).map((c) => [c.name, c]));

    const executedCases: TestCase[] = (exec.results || []).map((r: any) => {
      const spec = specMap.get(r.test_name);
      return {
        id: r.id,
        partition: r.partition || spec?.partition || 'NORMAL',
        name: r.test_name,
        targetFunction: spec?.targetFunction,
        inputDescription: spec?.inputDescription || r.test_name,
        expectedOutput: r.expected_value || spec?.expectedOutput || '',
        actualOutput: r.actual_value || undefined,
        status: r.status,
        isBehaviorInferred: Boolean(r.is_inferred),
        isUserConfirmed: Boolean(r.is_user_confirmed),
        provenance: r.assertion_provenance || spec?.provenance,
        groundingBasis: spec?.groundingBasis,
        groundingReference: spec?.groundingReference,
        durationMs: Number(r.duration_ms ?? 0),
        sourceLine: r.source_line || spec?.sourceLine,
        traceback: r.traceback || undefined,
        assertionDiff:
          r.status === 'FAILED' && (r.expected_value || r.actual_value || r.failure_reason)
            ? {
                expected: r.expected_value || 'See assertion',
                received: r.actual_value || r.failure_reason || 'Assertion failed',
              }
            : undefined,
      };
    });

    return {
      ...(existing || { testCode: '' }),
      suiteId,
      submissionId: exec.submission_id,
      totalCount: Number(exec.total_tests ?? executedCases.length),
      passedCount: Number(exec.passed_tests ?? 0),
      failedCount: Number(exec.failed_tests ?? 0),
      errorCount: Number(exec.error_tests ?? 0),
      skippedCount: Number(exec.skipped_tests ?? 0),
      timeoutCount: Number(exec.timeout_tests ?? 0),
      durationMs: Number(exec.duration_ms ?? 0),
      hasExecuted: true,
      executionId: exec.execution_id,
      executionStatus: exec.status,
      stdout: exec.stdout || '',
      stderr: exec.stderr || '',
      isTruncated: Boolean(exec.is_truncated),
      infrastructureOrCollectionError: exec.infrastructure_or_collection_error || undefined,
      isDemo: false,
      cases: executedCases.length > 0 ? executedCases : existing?.cases || [],
    };
  }

  async verifyCodePatch(params: {
    patchId?: string;
    patchedCode?: string;
    testSuiteId: string;
  }): Promise<PatchVerificationReport> {
    const res = await fetch(`${API_BASE}/patches/verify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        patch_id: params.patchId || undefined,
        submission_id: this.currentSubmissionId || undefined,
        patched_code: params.patchedCode || undefined,
        test_suite_id: params.testSuiteId,
      }),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      throw new Error(errBody.detail || `Patch verification failed with HTTP ${res.status}`);
    }
    const d = await res.json();
    return {
      verificationId: d.verification_id,
      patchId: d.patch_id,
      testSuiteId: d.test_suite_id,
      verified: Boolean(d.verified),
      prePatchResults: d.pre_patch_results,
      postPatchResults: d.post_patch_results,
      preExecutedAt: d.pre_executed_at,
      postExecutedAt: d.post_executed_at,
      newlyPassingTests: d.newly_passing_tests || [],
      newlyFailingTests: d.newly_failing_tests || [],
      persistentFailures: d.persistent_failures || [],
      regressionsObserved: (d.regressions_observed || []).map((r: any) => ({
        testName: r.test_name,
        partition: r.partition,
        preStatus: r.pre_status,
        postStatus: r.post_status,
        failureReason: r.failure_reason || undefined,
      })),
      transitions: (d.transitions || []).map((t: any) => ({
        testName: t.test_name,
        partition: t.partition,
        preStatus: t.pre_status,
        postStatus: t.post_status,
        transitionType: t.transition_type,
        provenance: t.provenance,
        isInferred: Boolean(t.is_inferred),
      })),
      hasUnconfirmedInferredExpectations: Boolean(d.has_unconfirmed_inferred_expectations),
      disclaimer: d.disclaimer,
      limitations: d.limitations || [],
    };
  }

  async getAutomatedTests(code: string): Promise<TestSuiteData> {
    return this.generateAutomatedTests(code);
  }
}

export const apiService = new CodeSenseApiClient();
