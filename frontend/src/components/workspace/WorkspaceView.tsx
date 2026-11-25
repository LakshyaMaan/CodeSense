import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { CodeEditor } from '../editor/CodeEditor';
import { DiffViewer } from '../editor/DiffViewer';
import { BottomPanel } from '../layout/BottomPanel';
import { ReviewPanel } from '../panels/ReviewPanel';
import { DebugPanel } from '../panels/DebugPanel';
import { ExplanationPanel } from '../panels/ExplanationPanel';
import { QualityPanel } from '../panels/QualityPanel';
import { TestingPanel } from '../panels/TestingPanel';
import {
  CheckCircle2,
  Bug,
  BookOpen,
  Award,
  TestTube2,
} from 'lucide-react';
import { AnalysisTab } from '../../types/analysis';

export const WorkspaceView: React.FC = () => {
  const {
    showDiff,
    activeAnalysisTab,
    setActiveAnalysisTab,
  } = useWorkspace();

  const tabs: { id: AnalysisTab; label: string; icon: React.ReactNode }[] = [
    { id: 'review', label: 'Review', icon: <CheckCircle2 className="w-3.5 h-3.5 text-status-info" /> },
    { id: 'debug', label: 'Debug', icon: <Bug className="w-3.5 h-3.5 text-status-error" /> },
    { id: 'explain', label: 'Explain', icon: <BookOpen className="w-3.5 h-3.5 text-accent-ai" /> },
    { id: 'quality', label: 'Quality', icon: <Award className="w-3.5 h-3.5 text-status-warning" /> },
    { id: 'tests', label: 'Tests', icon: <TestTube2 className="w-3.5 h-3.5 text-accent-primary" /> },
  ];

  return (
    <div className="flex-1 flex overflow-hidden">
      {/* Center Left: Main Code Editor or Side-by-Side Diff Editor + Bottom Terminal */}
      <div className="flex-1 flex flex-col h-full overflow-hidden border-r border-border-subtle">
        <div className="flex-1 overflow-hidden">
          {showDiff ? <DiffViewer /> : <CodeEditor />}
        </div>
        <BottomPanel />
      </div>

      {/* Right Analysis Panel */}
      <aside className="w-96 md:w-[420px] bg-bg-panel flex flex-col h-full border-l border-border-subtle select-none">
        {/* Panel Tabs Bar */}
        <div className="h-9 bg-bg-subtle border-b border-border-subtle flex items-center px-2 space-x-1 overflow-x-auto">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveAnalysisTab(tab.id)}
              className={`flex items-center space-x-1.5 px-3 py-1 text-xs rounded transition-colors whitespace-nowrap ${
                activeAnalysisTab === tab.id
                  ? 'bg-bg-panel text-text-primary font-medium border-b-2 border-accent-primary shadow-subtle'
                  : 'text-text-muted hover:text-text-primary'
              }`}
            >
              {tab.icon}
              <span>{tab.label}</span>
            </button>
          ))}
        </div>

        {/* Panel Content View */}
        <div className="flex-1 overflow-hidden bg-bg-panel">
          {activeAnalysisTab === 'review' && <ReviewPanel />}
          {activeAnalysisTab === 'debug' && <DebugPanel />}
          {activeAnalysisTab === 'explain' && <ExplanationPanel />}
          {activeAnalysisTab === 'quality' && <QualityPanel />}
          {activeAnalysisTab === 'tests' && <TestingPanel />}
        </div>
      </aside>
    </div>
  );
};
