// TypeScript Type Definitions for CodeSense Domain Models

export type AnalysisTab = 'review' | 'debug' | 'explain' | 'quality' | 'tests';
export type ViewMode = 'dashboard' | 'workspace' | 'history';
export type TerminalTab = 'output' | 'errors' | 'system' | 'tests';
export type ExplanationLevel = 'beginner' | 'intermediate' | 'advanced';

export type IssueSeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'INFORMATIONAL';
export type FindingSource = 'AST' | 'PYLINT' | 'RADON' | 'BANDIT' | 'AI_GENERATED';

export interface CodeIssue {
  id: string;
  source: FindingSource;
  severity: IssueSeverity;
  category?: string;
  ruleId: string;
  line: number;
  endLine?: number;
  column: number;
  message: string;
  snippet?: string;
  suggestion?: string;
  isDeterministic: boolean;
}

export interface AIProvenance {
  isAiGenerated: boolean;
  model: string;
  contextScope: 'FULL_SOURCE' | 'PARTIAL_SLICED' | 'EMPTY' | 'NO_CODE';
  analyzedLineRange?: [number, number] | null;
  totalSubmissionLines: number;
  omittedLineCount: number;
  provenanceNotice: string;
  degradedAnalyzers?: string[];
  missingContext?: string[];
}

export interface ReviewData {
  executiveSummary: string;
  aiExecutiveSummary?: string;
  aiAvailable?: boolean;
  aiErrorDetail?: string;
  aiProvenance?: AIProvenance;
  overallHealth: 'HEALTHY' | 'NEEDS_ATTENTION' | 'CRITICAL';
  deterministicScore: number;
  scoreAvailable?: boolean;
  isDemo?: boolean;
  missingAnalyzers?: string[];
  warningBanner?: string | null;
  issues: CodeIssue[];
  aiRecommendations: {
    id: string;
    category: string;
    title: string;
    description: string;
    rationale: string;
  }[];
}

export interface DebugData {
  patchId?: string;
  hasError: boolean;
  errorType: string;
  errorMessage: string;
  failingLine: number;
  traceback: string[];
  rootCause: string;
  whatHappened?: string;
  failingLocation?: string;
  pythonConcept?: string;
  changesSummary?: string[];
  suggestedPatch: string; // Corrected full code or replacement
  unifiedDiff?: string;
  patchExplanation: string;
  validationStatus?: 'AST_VALIDATED' | 'AST_VALIDATION_FAILED' | 'GENERATION_FAILED';
  isVerified: boolean;
  astValidated?: boolean;
  astErrorDetail?: string;
  disclaimer?: string;
  aiAvailable?: boolean;
  aiErrorDetail?: string;
  aiProvenance?: AIProvenance;
}

export interface ExplanationData {
  summary: string;
  aiAvailable?: boolean;
  aiErrorDetail?: string;
  aiProvenance?: AIProvenance;
  complexity: {
    time: string;
    space: string;
    timeRationale: string;
    spaceRationale: string;
  };
  levelContent: {
    beginner: {
      overview: string;
      analogies: string[];
      keyConcepts: string[];
    };
    intermediate: {
      overview: string;
      dataStructures: string[];
      edgeCases: string[];
    };
    advanced: {
      overview: string;
      astStructure: string;
      optimizationPotential: string[];
    };
  };
  lineAnnotations: {
    lineNumber: number;
    explanation: string;
  }[];
}

export interface QualityMetricBreakdown {
  pylintScore: number | null; // 0-10
  maintainabilityIndex: number | null; // 0-100
  cyclomaticComplexity: number; // Integer average/max
  maxComplexity?: number;
  securityFindingCount: number;
  banditIssues: {
    testId: string;
    severity: string;
    confidence: string;
    text: string;
    line: number;
    cwe?: string | null;
    deduction?: number;
  }[];
  radonRank: 'A' | 'B' | 'C' | 'D' | 'E' | 'F';
  functionBreakdown?: {
    name: string;
    complexity: number;
    rank: string;
    line_start?: number;
    penalty: number;
  }[];
  loc?: number;
  sloc?: number;
  commentRatio?: number;
  weights?: {
    pylint: number;
    mi: number;
    cc: number;
    sec: number;
  };
}

export interface QualityData {
  compositeScore: number; // 0-100
  scoreAvailable?: boolean;
  status: 'OPTIMAL' | 'ACCEPTABLE' | 'DEGRADED' | 'CALCULATED' | 'DEGRADED_PARTIAL' | 'UNAVAILABLE_SYNTAX_ERROR';
  isDegraded: boolean;
  isDemo?: boolean;
  degradedReason?: string;
  missingAnalyzers?: string[];
  formulaVersion?: string;
  formulaDescription: string;
  metrics: QualityMetricBreakdown;
  deductions: {
    category: string;
    amount: number;
    reason: string;
  }[];
}

export type AssertionProvenance = 'DOCUMENTED' | 'INFERRED / UNVERIFIED' | 'USER_CONFIRMED';

export interface TestValidationFinding {
  ruleId: string;
  line: number;
  severity: string;
  message: string;
  recommendedAction: string;
}

export interface TestValidationReport {
  status: 'VALID' | 'REJECTED' | 'WARNING';
  isValid: boolean;
  astParsed: boolean;
  tautologiesDetected: number;
  securityViolations: number;
  emptyTestsDetected: number;
  validatedTestNames: string[];
  findings: TestValidationFinding[];
}

export interface InapplicablePartitionNotice {
  partition: string;
  reason: string;
}

export interface AmbiguousBehaviorItem {
  id: string;
  targetFunction: string;
  ambiguityDescription: string;
  clarificationQuestion: string;
  inferredExpectation: string;
  affectedTestNames: string[];
  resolved: boolean;
  confirmedExpectation?: string;
}

export interface TestCase {
  id: string;
  partition: 'NORMAL' | 'BOUNDARY' | 'INVALID' | 'EMPTY_NULL' | 'LARGE_INPUT';
  name: string;
  targetFunction?: string;
  inputDescription: string;
  expectedOutput: string;
  actualOutput?: string;
  status: 'PASSED' | 'FAILED' | 'ERROR' | 'SKIPPED' | 'TIMEOUT' | 'PENDING';
  isBehaviorInferred: boolean; // Grounded or INFERRED / UNVERIFIED
  isUserConfirmed?: boolean;
  provenance?: AssertionProvenance;
  groundingBasis?: string;
  groundingReference?: string;
  durationMs?: number;
  sourceLine?: number;
  traceback?: string;
  assertionDiff?: {
    expected: string;
    received: string;
  };
}

export interface TestSuiteData {
  suiteId?: string;
  submissionId?: string;
  testCode: string;
  totalCount: number;
  passedCount: number;
  failedCount: number;
  errorCount: number;
  skippedCount?: number;
  timeoutCount?: number;
  durationMs?: number;
  hasExecuted?: boolean;
  executionId?: string;
  executionStatus?: string;
  stdout?: string;
  stderr?: string;
  isTruncated?: boolean;
  infrastructureOrCollectionError?: string;
  groundingSource?: string;
  groundingSummary?: string;
  userConstraints?: string;
  isUserConfirmed?: boolean;
  requiresUserReview?: boolean;
  partitionDistribution?: Record<string, number>;
  validation?: TestValidationReport;
  inapplicablePartitions?: InapplicablePartitionNotice[];
  ambiguities?: AmbiguousBehaviorItem[];
  aiProvenance?: AIProvenance;
  aiAvailable?: boolean;
  errorDetail?: string;
  isDemo?: boolean;
  cases: TestCase[];
}

export interface PatchVerificationSummaryCounts {
  passed: number;
  failed: number;
  errors: number;
  skipped: number;
  timeouts: number;
  total: number;
}

export interface TestTransitionRecord {
  testName: string;
  partition: string;
  preStatus: string;
  postStatus: string;
  transitionType: 'FIXED' | 'REGRESSION' | 'STILL_FAILING' | 'STILL_PASSING' | 'ERROR_CHANGED';
  provenance: AssertionProvenance;
  isInferred: boolean;
}

export interface RegressionObservation {
  testName: string;
  partition: string;
  preStatus: string;
  postStatus: string;
  failureReason?: string;
}

export interface PatchVerificationReport {
  verificationId: string;
  patchId: string;
  testSuiteId: string;
  verified: boolean;
  prePatchResults: PatchVerificationSummaryCounts;
  postPatchResults: PatchVerificationSummaryCounts;
  preExecutedAt: string;
  postExecutedAt: string;
  newlyPassingTests: string[];
  newlyFailingTests: string[];
  persistentFailures: string[];
  regressionsObserved: RegressionObservation[];
  transitions: TestTransitionRecord[];
  hasUnconfirmedInferredExpectations: boolean;
  disclaimer: string;
  limitations: string[];
}

export interface ExecutionRunResult {
  runId: string;
  status: 'SUCCESS' | 'TIMEOUT' | 'OOM' | 'UNKNOWN_TERMINATION' | 'SYSTEM_ERROR' | 'RUNTIME_ERROR';
  exitCode: number;
  stdout: string;
  stderr: string;
  durationMs: number;
  memoryUsedMb: number;
  cpuTimeMs: number;
  sandboxDetails: {
    image: string;
    userUid: number;
    network: string;
    softTimeoutMs: number;
  };
}
