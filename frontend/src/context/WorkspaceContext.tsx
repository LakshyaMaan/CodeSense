import React, { createContext, useContext, useState, useRef, useEffect, ReactNode } from 'react';
import {
  AnalysisTab,
  ViewMode,
  TerminalTab,
  ExplanationLevel,
  ReviewData,
  DebugData,
  ExplanationData,
  QualityData,
  TestSuiteData,
  PatchVerificationReport,
  ExecutionRunResult,
} from '../types/analysis';
import { CodeSession, SubmissionHistoryItem } from '../types/session';
import { ChatMessage, OllamaStatus } from '../types/chat';
import {
  CODE_EXAMPLES,
  MOCK_REVIEW_DATA,
  MOCK_DEBUG_DATA,
  MOCK_EXPLANATION_DATA,
  MOCK_QUALITY_DATA,
  MOCK_TEST_SUITE_DATA,
  MOCK_EXECUTION_RESULT,
  MOCK_HISTORY,
  MOCK_SESSIONS,
  INITIAL_CHAT_MESSAGES,
} from '../services/mockData';
import { apiService } from '../services/api';

interface WorkspaceContextType {
  // Navigation & View
  viewMode: ViewMode;
  setViewMode: (v: ViewMode) => void;
  activeAnalysisTab: AnalysisTab;
  setActiveAnalysisTab: (tab: AnalysisTab) => void;
  activeTerminalTab: TerminalTab;
  setActiveTerminalTab: (tab: TerminalTab) => void;
  explanationLevel: ExplanationLevel;
  setExplanationLevel: (l: ExplanationLevel) => void;
  isAssistantOpen: boolean;
  setIsAssistantOpen: (open: boolean) => void;
  showDiff: boolean;
  setShowDiff: (show: boolean) => void;

  // Editor State
  activeCode: string;
  setActiveCode: (code: string) => void;
  currentExampleKey: string;
  loadExample: (key: string) => void;
  isDirty: boolean;

  // Async & Engine State
  isAnalyzing: boolean;
  analysisMessage: string;
  isRunning: boolean;
  isRunningTests: boolean;
  isVerifyingPatch: boolean;
  testingError: string | null;
  testConstraints: string;
  setTestConstraints: (val: string) => void;
  isAssistantStreaming: boolean;
  ollamaStatus: OllamaStatus;
  refreshOllamaStatus: () => Promise<void>;

  // Data
  reviewData: ReviewData;
  debugData: DebugData;
  explanationData: ExplanationData;
  qualityData: QualityData;
  testSuiteData: TestSuiteData;
  patchVerification: PatchVerificationReport | null;
  executionResult: ExecutionRunResult;
  history: SubmissionHistoryItem[];
  sessions: CodeSession[];
  chatMessages: ChatMessage[];

  // Actions
  runExecution: () => Promise<void>;
  runAnalysis: (tab?: AnalysisTab) => Promise<void>;
  generateTests: (constraints?: string) => Promise<void>;
  runGeneratedTests: () => Promise<void>;
  requestAmbiguityClarification: () => Promise<void>;
  confirmInferredExpectations: (params: {
    confirmAllInferred?: boolean;
    confirmedTestNames?: string[];
    clarificationAnswers?: Record<string, string>;
  }) => Promise<void>;
  runPatchVerification: () => Promise<void>;
  applyCorrectionPatch: () => void;
  rejectCorrectionPatch: () => void;
  sendAssistantMessage: (text: string) => Promise<void>;
  stopAssistantStream: () => void;
  restoreHistoryItem: (item: SubmissionHistoryItem) => void;
  createNewSession: () => void;
  registerEditorNavigator: (fn: (line: number, column?: number) => void) => void;
  navigateToLine: (line: number, column?: number) => void;
}

const WorkspaceContext = createContext<WorkspaceContextType | undefined>(undefined);

export const WorkspaceProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [viewMode, setViewMode] = useState<ViewMode>('workspace');
  const [activeAnalysisTab, setActiveAnalysisTab] = useState<AnalysisTab>('review');
  const [activeTerminalTab, setActiveTerminalTab] = useState<TerminalTab>('output');
  const [explanationLevel, setExplanationLevelState] = useState<ExplanationLevel>('intermediate');
  const [isAssistantOpen, setIsAssistantOpen] = useState<boolean>(false);
  const [showDiff, setShowDiff] = useState<boolean>(false);

  // Editor
  const [currentExampleKey, setCurrentExampleKey] = useState<string>('binary_search_bug');
  const [activeCode, setActiveCode] = useState<string>(CODE_EXAMPLES.binary_search_bug.code);
  const [isDirty, setIsDirty] = useState<boolean>(false);

  // Async indicators & Engine Status
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [analysisMessage, setAnalysisMessage] = useState<string>('');
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [isRunningTests, setIsRunningTests] = useState<boolean>(false);
  const [isVerifyingPatch, setIsVerifyingPatch] = useState<boolean>(false);
  const [testingError, setTestingError] = useState<string | null>(null);
  const [testConstraints, setTestConstraints] = useState<string>('');
  const [isAssistantStreaming, setIsAssistantStreaming] = useState<boolean>(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [ollamaStatus, setOllamaStatus] = useState<OllamaStatus>({
    available: false,
    status: 'CHECKING',
    configured_model: 'qwen2.5-coder:3b',
    detail: 'Checking local Ollama service...',
  });

  // Domain data
  const [reviewData, setReviewData] = useState<ReviewData>(MOCK_REVIEW_DATA);
  const [debugData, setDebugData] = useState<DebugData>(MOCK_DEBUG_DATA);
  const [explanationData, setExplanationData] = useState<ExplanationData>(MOCK_EXPLANATION_DATA);
  const [qualityData, setQualityData] = useState<QualityData>(MOCK_QUALITY_DATA);
  const [testSuiteData, setTestSuiteData] = useState<TestSuiteData>({ ...MOCK_TEST_SUITE_DATA, isDemo: true });
  const [patchVerification, setPatchVerification] = useState<PatchVerificationReport | null>(null);
  const [executionResult, setExecutionResult] = useState<ExecutionRunResult>(MOCK_EXECUTION_RESULT);
  const [history, setHistory] = useState<SubmissionHistoryItem[]>(MOCK_HISTORY);
  const [sessions] = useState<CodeSession[]>(MOCK_SESSIONS);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>(INITIAL_CHAT_MESSAGES);

  const editorNavigatorRef = useRef<((line: number, column?: number) => void) | null>(null);
  const chatAbortRef = useRef<AbortController | null>(null);

  const refreshOllamaStatus = async () => {
    await apiService.checkHealth();
    const status = await apiService.checkOllamaStatus();
    setOllamaStatus(status);
  };

  const refreshHistory = async () => {
    const items = await apiService.getSubmissionHistory(30, 0);
    if (items && Array.isArray(items)) {
      const mapped: SubmissionHistoryItem[] = items.map((it: any) => ({
        id: it.id,
        sessionId: it.session_id,
        timestamp: it.timestamp ? new Date(it.timestamp).toLocaleString() : 'Unknown',
        codeSnippet: it.code_snippet || '',
        fullCode: it.full_code || '',
        lineCount: Number(it.line_count ?? 0),
        qualityScore: it.quality_score !== null && it.quality_score !== undefined ? Number(it.quality_score) : 0,
        executionStatus: it.execution_status === 'SUCCESS' ? 'SUCCESS' : 'ERROR',
        issuesCount: Number(it.issues_count ?? 0),
        durationMs: Number(it.duration_ms ?? 0),
      }));
      setHistory(mapped);
    }
  };

  useEffect(() => {
    refreshOllamaStatus();
    refreshHistory();
  }, []);

  const registerEditorNavigator = (fn: (line: number, column?: number) => void) => {
    editorNavigatorRef.current = fn;
  };

  const navigateToLine = (line: number, column: number = 1) => {
    if (editorNavigatorRef.current) {
      editorNavigatorRef.current(line, column);
    }
  };

  const setExplanationLevel = (level: ExplanationLevel) => {
    setExplanationLevelState(level);
    if (activeAnalysisTab === 'explain') {
      setIsAnalyzing(true);
      apiService
        .getCodeExplanation(activeCode, level)
        .then(setExplanationData)
        .finally(() => setIsAnalyzing(false));
    }
  };

  const loadExample = (key: string) => {
    if (CODE_EXAMPLES[key]) {
      setCurrentExampleKey(key);
      setActiveCode(CODE_EXAMPLES[key].code);
      setIsDirty(false);
      setShowDiff(false);
      setPatchVerification(null);
      setTestingError(null);
      apiService.getCodeReview(CODE_EXAMPLES[key].code).then(setReviewData);
      apiService.getQualityMetrics(CODE_EXAMPLES[key].code).then(setQualityData);
    }
  };

  const runExecution = async () => {
    setIsRunning(true);
    try {
      const res = await apiService.executeCode(activeCode);
      setExecutionResult(res);
      setActiveTerminalTab(res.exitCode === 0 ? 'output' : 'errors');

      const newHistoryItem: SubmissionHistoryItem = {
        id: `sub-${Date.now()}`,
        sessionId: 'sess-active',
        timestamp: 'Just now',
        codeSnippet: activeCode.slice(0, 70).replace(/\n/g, ' '),
        fullCode: activeCode,
        lineCount: activeCode.split('\n').length,
        qualityScore: qualityData.compositeScore,
        executionStatus: res.exitCode === 0 ? 'SUCCESS' : 'ERROR',
        issuesCount: reviewData.issues.length,
        durationMs: res.durationMs,
      };
      setHistory((prev) => [newHistoryItem, ...prev]);
      refreshHistory();
    } finally {
      setIsRunning(false);
    }
  };

  const runAnalysis = async (targetTab?: AnalysisTab) => {
    const tab = targetTab || activeAnalysisTab;
    setActiveAnalysisTab(tab);
    setIsAnalyzing(true);
    setAnalysisMessage(`Running ${tab.toUpperCase()} analysis...`);

    try {
      if (tab === 'review') {
        const res = await apiService.getCodeReview(activeCode);
        setReviewData(res);
      } else if (tab === 'debug') {
        const res = await apiService.getDebugAnalysis(activeCode, executionResult);
        setDebugData(res);
      } else if (tab === 'explain') {
        const res = await apiService.getCodeExplanation(activeCode, explanationLevel);
        setExplanationData(res);
      } else if (tab === 'quality') {
        const res = await apiService.getQualityMetrics(activeCode);
        setQualityData(res);
      } else if (tab === 'tests') {
        setTestingError(null);
        setPatchVerification(null);
        const res = await apiService.generateAutomatedTests(activeCode, testConstraints);
        setTestSuiteData(res);
      }
    } finally {
      setIsAnalyzing(false);
      setAnalysisMessage('');
      refreshHistory();
    }
  };

  const generateTests = async (constraints?: string) => {
    setActiveAnalysisTab('tests');
    setIsAnalyzing(true);
    setTestingError(null);
    setPatchVerification(null);
    setAnalysisMessage('Generating grounded 5-partition Pytest suite...');
    try {
      const usedConstraints = constraints !== undefined ? constraints : testConstraints;
      const res = await apiService.generateAutomatedTests(activeCode, usedConstraints);
      setTestSuiteData(res);
    } catch (err: any) {
      setTestingError(err?.message || 'Test generation failed.');
    } finally {
      setIsAnalyzing(false);
      setAnalysisMessage('');
      refreshHistory();
    }
  };

  const runGeneratedTests = async () => {
    if (!testSuiteData.suiteId) {
      setTestingError('Generate a test suite with the live backend before executing in Docker sandbox.');
      return;
    }
    setIsRunningTests(true);
    setTestingError(null);
    try {
      const res = await apiService.executeTestSuite(testSuiteData.suiteId, activeCode, testSuiteData);
      setTestSuiteData(res);
      setActiveTerminalTab('tests');
    } catch (err: any) {
      setTestingError(err?.message || 'Sandboxed Pytest execution failed.');
    } finally {
      setIsRunningTests(false);
    }
  };

  const requestAmbiguityClarification = async () => {
    if (!testSuiteData.suiteId) return;
    setIsAnalyzing(true);
    setTestingError(null);
    try {
      const updated = await apiService.clarifyTestAmbiguities(testSuiteData.suiteId, activeCode);
      if (updated) setTestSuiteData(updated);
    } catch (err: any) {
      setTestingError(err?.message || 'Clarification check failed.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const confirmInferredExpectations = async (params: {
    confirmAllInferred?: boolean;
    confirmedTestNames?: string[];
    clarificationAnswers?: Record<string, string>;
  }) => {
    if (!testSuiteData.suiteId) return;
    setTestingError(null);
    try {
      const updated = await apiService.confirmTestExpectations(
        testSuiteData.suiteId,
        {
          ...params,
          updatedUserConstraints: testConstraints || undefined,
        },
        testSuiteData
      );
      if (updated) setTestSuiteData(updated);
    } catch (err: any) {
      setTestingError(err?.message || 'Failed to confirm inferred expectations.');
    }
  };

  const runPatchVerification = async () => {
    if (!testSuiteData.suiteId) {
      setTestingError('Generate a validated test suite first before verifying a patch.');
      return;
    }
    if (!debugData.suggestedPatch && !debugData.patchId) {
      setTestingError('Generate a syntax-validated patch in the Debug tab first.');
      return;
    }
    setIsVerifyingPatch(true);
    setTestingError(null);
    try {
      const report = await apiService.verifyCodePatch({
        patchId: debugData.patchId,
        patchedCode: debugData.suggestedPatch || undefined,
        testSuiteId: testSuiteData.suiteId,
      });
      setPatchVerification(report);
    } catch (err: any) {
      setTestingError(err?.message || 'Patch verification failed.');
    } finally {
      setIsVerifyingPatch(false);
    }
  };

  const applyCorrectionPatch = () => {
    if (debugData.suggestedPatch) {
      setActiveCode(debugData.suggestedPatch);
      setIsDirty(true);
      setShowDiff(false);
      apiService.getCodeReview(debugData.suggestedPatch).then(setReviewData);
      apiService.getQualityMetrics(debugData.suggestedPatch).then(setQualityData);
      apiService.executeCode(debugData.suggestedPatch).then((res) => {
        setExecutionResult(res);
        setActiveTerminalTab(res.exitCode === 0 ? 'output' : 'errors');
      });
    }
  };

  const rejectCorrectionPatch = () => {
    setShowDiff(false);
  };

  const stopAssistantStream = () => {
    if (chatAbortRef.current) {
      chatAbortRef.current.abort();
      chatAbortRef.current = null;
    }
    setIsAssistantStreaming(false);
  };

  const sendAssistantMessage = async (text: string) => {
    if (!text.trim() || isAssistantStreaming) return;

    const userMsgId = `msg-user-${Date.now()}`;
    const assistantMsgId = `msg-ai-${Date.now() + 1}`;
    const userMsg: ChatMessage = {
      id: userMsgId,
      role: 'user',
      content: text,
      timestamp: new Date().toLocaleTimeString(),
      provenance: 'LLM_REASONING',
      contextScope: 'active_file',
    };

    const placeholderBotMsg: ChatMessage = {
      id: assistantMsgId,
      role: 'assistant',
      content: '',
      timestamp: new Date().toLocaleTimeString(),
      isStreaming: true,
      model: ollamaStatus.configured_model,
      provenance: 'LLM_REASONING',
    };

    setChatMessages((prev) => [...prev, userMsg, placeholderBotMsg]);
    setIsAssistantStreaming(true);

    const abortController = new AbortController();
    chatAbortRef.current = abortController;

    const isBackendLive = await apiService.checkHealth();
    if (!isBackendLive) {
      setChatMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
            ? {
                ...m,
                isStreaming: false,
                isError: true,
                content: 'Backend API is offline. Start FastAPI and Ollama to chat with CodeSense Assistant.',
              }
            : m
        )
      );
      setIsAssistantStreaming(false);
      return;
    }

    try {
      await apiService.streamAssistantChat(
        {
          conversationId,
          sourceCode: activeCode,
          message: text,
          executionResult,
          reviewIssues: reviewData.issues,
          qualitySummary: {
            composite_score: qualityData.compositeScore,
            status: qualityData.status,
          },
        },
        {
          onMeta: (meta) => {
            if (meta.conversation_id) setConversationId(meta.conversation_id);
            setChatMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      model: meta.model || ollamaStatus.configured_model,
                      contextScope: meta.context_scope,
                      analyzedLineRange: meta.analyzed_line_range,
                      omittedLineCount: meta.omitted_line_count,
                      provenanceNotice: meta.provenance_notice,
                      referencedLines: meta.analyzed_line_range || undefined,
                    }
                  : m
              )
            );
          },
          onToken: (chunk) => {
            setChatMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, content: m.content + chunk } : m
              )
            );
          },
          onDone: (done) => {
            setChatMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      isStreaming: false,
                      model: done.model || m.model,
                      content: m.content || '[Empty completion returned]',
                    }
                  : m
              )
            );
          },
          onError: (err) => {
            setChatMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      isStreaming: false,
                      isError: true,
                      content: `AI Service Offline (${err.code}): ${err.message}`,
                    }
                  : m
              )
            );
          },
        },
        abortController.signal
      );
    } catch (err: any) {
      const wasAborted = err?.name === 'AbortError';
      setChatMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
            ? {
                ...m,
                isStreaming: false,
                isError: !wasAborted,
                content: wasAborted
                  ? (m.content ? `${m.content}\n\n[Generation stopped by user]` : '[Generation stopped by user]')
                  : `Stream failed: ${err?.message || 'Unknown connection error.'}`,
              }
            : m
        )
      );
    } finally {
      chatAbortRef.current = null;
      setIsAssistantStreaming(false);
    }
  };

  const restoreHistoryItem = (item: SubmissionHistoryItem) => {
    setActiveCode(item.fullCode);
    setIsDirty(false);
    setViewMode('workspace');
    apiService.getCodeReview(item.fullCode).then(setReviewData);
    apiService.getQualityMetrics(item.fullCode).then(setQualityData);
  };

  const createNewSession = () => {
    const newCode = `"""\nNew CodeSense Python Session\nTarget: Python 3.10+\n"""\n\ndef main():\n    print("Hello from CodeSense")\n\nif __name__ == "__main__":\n    main()\n`;
    setActiveCode(newCode);
    setCurrentExampleKey('custom');
    setIsDirty(false);
    setConversationId(null);
    setViewMode('workspace');
  };

  return (
    <WorkspaceContext.Provider
      value={{
        viewMode,
        setViewMode,
        activeAnalysisTab,
        setActiveAnalysisTab,
        activeTerminalTab,
        setActiveTerminalTab,
        explanationLevel,
        setExplanationLevel,
        isAssistantOpen,
        setIsAssistantOpen,
        showDiff,
        setShowDiff,
        activeCode,
        setActiveCode,
        currentExampleKey,
        loadExample,
        isDirty,
        isAnalyzing,
        analysisMessage,
        isRunning,
        isRunningTests,
        isVerifyingPatch,
        testingError,
        testConstraints,
        setTestConstraints,
        isAssistantStreaming,
        ollamaStatus,
        refreshOllamaStatus,
        reviewData,
        debugData,
        explanationData,
        qualityData,
        testSuiteData,
        patchVerification,
        executionResult,
        history,
        sessions,
        chatMessages,
        runExecution,
        runAnalysis,
        generateTests,
        runGeneratedTests,
        requestAmbiguityClarification,
        confirmInferredExpectations,
        runPatchVerification,
        applyCorrectionPatch,
        rejectCorrectionPatch,
        sendAssistantMessage,
        stopAssistantStream,
        restoreHistoryItem,
        createNewSession,
        registerEditorNavigator,
        navigateToLine,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
};

export const useWorkspace = (): WorkspaceContextType => {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error('useWorkspace must be used within a WorkspaceProvider');
  }
  return context;
};
