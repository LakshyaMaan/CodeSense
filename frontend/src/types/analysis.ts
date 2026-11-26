// TypeScript Type Definitions for CodeSense Domain Models

export type AnalysisTab = 'review' | 'debug' | 'explain' | 'quality' | 'tests';
export type ViewMode = 'dashboard' | 'workspace' | 'history';
export type TerminalTab = 'output' | 'errors' | 'system' | 'tests';
export type ExplanationLevel = 'beginner' | 'intermediate' | 'advanced';

export type IssueSeverity = 'HIGH' | 'MEDIUM' | 'LOW' | 'INFORMATIONAL';
export type FindingSource = 'AST' | 'PYLINT' | 'RADON' | 'BANDIT' | 'AI_GENERATED';

export interface CodeIssue {
  id: string;
  source: FindingSource;
  severity: IssueSeverity;
  ruleId: string;
  line: number;
  column: number;
  message: string;
  suggestion?: string;
  isDeterministic: boolean;
}

export interface ReviewData {
  executiveSummary: string;
  overallHealth: 'HEALTHY' | 'NEEDS_ATTENTION' | 'CRITICAL';
  deterministicScore: number;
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
  hasError: boolean;
  errorType: string;
  errorMessage: string;
  failingLine: number;
  traceback: string[];
  rootCause: string;
  suggestedPatch: string; // Corrected full code or replacement
  patchExplanation: string;
  isVerified: boolean;
}

export interface ExplanationData {
  summary: string;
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
  pylintScore: number; // 0-10
  maintainabilityIndex: number; // 0-100
  cyclomaticComplexity: number; // Integer average/max
  securityFindingCount: number;
  banditIssues: {
    testId: string;
    severity: string;
    confidence: string;
    text: string;
    line: number;
  }[];
  radonRank: 'A' | 'B' | 'C' | 'D' | 'E' | 'F';
}

export interface QualityData {
  compositeScore: number; // 0-100
  status: 'OPTIMAL' | 'ACCEPTABLE' | 'DEGRADED';
  isDegraded: boolean;
  degradedReason?: string;
  formulaDescription: string;
  metrics: QualityMetricBreakdown;
  deductions: {
    category: string;
    amount: number;
    reason: string;
  }[];
}

export interface TestCase {
  id: string;
  partition: 'NORMAL' | 'BOUNDARY' | 'INVALID' | 'EMPTY_NULL' | 'LARGE_INPUT';
  name: string;
  inputDescription: string;
  expectedOutput: string;
  actualOutput?: string;
  status: 'PASSED' | 'FAILED' | 'ERROR';
  isBehaviorInferred: boolean; // Grounded or INFERRED / UNVERIFIED
  assertionDiff?: {
    expected: string;
    received: string;
  };
}

export interface TestSuiteData {
  testCode: string;
  totalCount: number;
  passedCount: number;
  failedCount: number;
  errorCount: number;
  cases: TestCase[];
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
