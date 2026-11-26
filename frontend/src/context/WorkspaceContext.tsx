import React, { createContext, useContext, useState, useRef, ReactNode } from 'react';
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
  ExecutionRunResult,
} from '../types/analysis';
import { CodeSession, SubmissionHistoryItem } from '../types/session';
import { ChatMessage } from '../types/chat';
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

  // Analysis State
  isAnalyzing: boolean;
  analysisMessage: string;
  isRunning: boolean;

  // Data
  reviewData: ReviewData;
  debugData: DebugData;
  explanationData: ExplanationData;
  qualityData: QualityData;
  testSuiteData: TestSuiteData;
  executionResult: ExecutionRunResult;
  history: SubmissionHistoryItem[];
  sessions: CodeSession[];
  chatMessages: ChatMessage[];

  // Actions
  runExecution: () => Promise<void>;
  runAnalysis: (tab?: AnalysisTab) => Promise<void>;
  applyCorrectionPatch: () => void;
  rejectCorrectionPatch: () => void;
  sendAssistantMessage: (text: string) => void;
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
  const [explanationLevel, setExplanationLevel] = useState<ExplanationLevel>('intermediate');
  const [isAssistantOpen, setIsAssistantOpen] = useState<boolean>(false);
  const [showDiff, setShowDiff] = useState<boolean>(false);

  // Editor
  const [currentExampleKey, setCurrentExampleKey] = useState<string>('binary_search_bug');
  const [activeCode, setActiveCode] = useState<string>(CODE_EXAMPLES.binary_search_bug.code);
  const [isDirty, setIsDirty] = useState<boolean>(false);

  // Async indicators
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [analysisMessage, setAnalysisMessage] = useState<string>('');
  const [isRunning, setIsRunning] = useState<boolean>(false);

  // Domain data
  const [reviewData, setReviewData] = useState<ReviewData>(MOCK_REVIEW_DATA);
  const [debugData, setDebugData] = useState<DebugData>(MOCK_DEBUG_DATA);
  const [explanationData, setExplanationData] = useState<ExplanationData>(MOCK_EXPLANATION_DATA);
  const [qualityData, setQualityData] = useState<QualityData>(MOCK_QUALITY_DATA);
  const [testSuiteData, setTestSuiteData] = useState<TestSuiteData>(MOCK_TEST_SUITE_DATA);
  const [executionResult, setExecutionResult] = useState<ExecutionRunResult>(MOCK_EXECUTION_RESULT);
  const [history, setHistory] = useState<SubmissionHistoryItem[]>(MOCK_HISTORY);
  const [sessions] = useState<CodeSession[]>(MOCK_SESSIONS);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>(INITIAL_CHAT_MESSAGES);

  const editorNavigatorRef = useRef<((line: number, column?: number) => void) | null>(null);

  const registerEditorNavigator = (fn: (line: number, column?: number) => void) => {
    editorNavigatorRef.current = fn;
  };

  const navigateToLine = (line: number, column: number = 1) => {
    if (editorNavigatorRef.current) {
      editorNavigatorRef.current(line, column);
    }
  };

  const loadExample = (key: string) => {
    if (CODE_EXAMPLES[key]) {
      setCurrentExampleKey(key);
      setActiveCode(CODE_EXAMPLES[key].code);
      setIsDirty(false);
      setShowDiff(false);
      // Refresh mock states for active code
      apiService.getCodeReview(CODE_EXAMPLES[key].code).then(setReviewData);
      apiService.getDebugAnalysis(CODE_EXAMPLES[key].code).then(setDebugData);
      apiService.getQualityMetrics(CODE_EXAMPLES[key].code).then(setQualityData);
      apiService.getAutomatedTests(CODE_EXAMPLES[key].code).then(setTestSuiteData);
    }
  };

  const runExecution = async () => {
    setIsRunning(true);
    try {
      const res = await apiService.executeCode(activeCode);
      setExecutionResult(res);
      setActiveTerminalTab(res.exitCode === 0 ? 'output' : 'errors');

      // Append to local history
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
        const res = await apiService.getDebugAnalysis(activeCode);
        setDebugData(res);
      } else if (tab === 'explain') {
        const res = await apiService.getCodeExplanation(activeCode, explanationLevel);
        setExplanationData(res);
      } else if (tab === 'quality') {
        const res = await apiService.getQualityMetrics(activeCode);
        setQualityData(res);
      } else if (tab === 'tests') {
        const res = await apiService.getAutomatedTests(activeCode);
        setTestSuiteData(res);
      }
    } finally {
      setIsAnalyzing(false);
      setAnalysisMessage('');
    }
  };

  const applyCorrectionPatch = () => {
    if (debugData.suggestedPatch) {
      setActiveCode(debugData.suggestedPatch);
      setIsDirty(true);
      setShowDiff(false);
      // Trigger instant update to reflect solved issue
      apiService.getCodeReview(debugData.suggestedPatch).then(setReviewData);
      apiService.getDebugAnalysis(debugData.suggestedPatch).then(setDebugData);
      apiService.getQualityMetrics(debugData.suggestedPatch).then(setQualityData);
      apiService.getAutomatedTests(debugData.suggestedPatch).then(setTestSuiteData);
      apiService.executeCode(debugData.suggestedPatch).then((res) => {
        setExecutionResult(res);
        setActiveTerminalTab('output');
      });
    }
  };

  const rejectCorrectionPatch = () => {
    setShowDiff(false);
  };

  const sendAssistantMessage = (text: string) => {
    if (!text.trim()) return;

    const userMsg: ChatMessage = {
      id: `msg-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: new Date().toLocaleTimeString(),
      provenance: 'LLM_REASONING',
      contextScope: 'active_file',
    };

    setChatMessages((prev) => [...prev, userMsg]);

    // Simulated contextual streaming response
    setTimeout(() => {
      let replyContent = "I've analyzed your question against the active file and static AST findings.";
      if (text.toLowerCase().includes('fix') || text.toLowerCase().includes('patch')) {
        replyContent = `To fix the IndexError in \`binary_search.py\`, change line 18 from \`high = len(arr)\` to \`high = len(arr) - 1\`. In the Debugging tab, you can view the side-by-side Diff and click 'Apply Correction' to verify it.`;
      } else if (text.toLowerCase().includes('complexity') || text.toLowerCase().includes('time')) {
        replyContent = `The time complexity is O(log n) because the interval [low, high] is bisected each iteration. Auxiliary space is O(1) as memory does not scale with array size.`;
      } else {
        replyContent = `Analysis of \`${currentExampleKey}\`: Composite quality score is ${qualityData.compositeScore}/100. Pylint rating: ${qualityData.metrics.pylintScore}/10. ${reviewData.issues.length} deterministic findings detected.`;
      }

      const botMsg: ChatMessage = {
        id: `msg-${Date.now() + 1}`,
        role: 'assistant',
        content: replyContent,
        timestamp: new Date().toLocaleTimeString(),
        provenance: 'LLM_REASONING',
        contextScope: 'active_file',
      };
      setChatMessages((prev) => [...prev, botMsg]);
    }, 400);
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
        reviewData,
        debugData,
        explanationData,
        qualityData,
        testSuiteData,
        executionResult,
        history,
        sessions,
        chatMessages,
        runExecution,
        runAnalysis,
        applyCorrectionPatch,
        rejectCorrectionPatch,
        sendAssistantMessage,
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
