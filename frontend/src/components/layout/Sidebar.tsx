import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import {
  Code2,
  LayoutDashboard,
  History,
  Bot,
  Plus,
  Terminal,
} from 'lucide-react';

export const Sidebar: React.FC = () => {
  const {
    viewMode,
    setViewMode,
    isAssistantOpen,
    setIsAssistantOpen,
    createNewSession,
  } = useWorkspace();

  return (
    <aside className="w-14 bg-bg-panel border-r border-border-subtle flex flex-col items-center py-3 select-none z-20">
      {/* Brand Icon */}
      <div
        className="w-9 h-9 rounded bg-bg-subtle border border-border-subtle flex items-center justify-center cursor-pointer hover:border-accent-primary/60 transition-colors group mb-4"
        onClick={() => setViewMode('workspace')}
        title="CodeSense AI"
      >
        <Terminal className="w-5 h-5 text-accent-primary group-hover:scale-105 transition-transform" />
      </div>

      {/* Primary Navigation */}
      <nav className="flex-1 flex flex-col space-y-2 w-full px-2">
        <button
          type="button"
          onClick={() => setViewMode('workspace')}
          className={`w-10 h-10 rounded flex items-center justify-center transition-colors ${
            viewMode === 'workspace'
              ? 'bg-accent-primary/10 text-accent-primary border border-accent-primary/30'
              : 'text-text-muted hover:text-text-primary hover:bg-bg-hover'
          }`}
          title="Editor Workspace (Alt+1)"
        >
          <Code2 className="w-5 h-5" />
        </button>

        <button
          type="button"
          onClick={() => setViewMode('dashboard')}
          className={`w-10 h-10 rounded flex items-center justify-center transition-colors ${
            viewMode === 'dashboard'
              ? 'bg-accent-primary/10 text-accent-primary border border-accent-primary/30'
              : 'text-text-muted hover:text-text-primary hover:bg-bg-hover'
          }`}
          title="Dashboard Overview (Alt+2)"
        >
          <LayoutDashboard className="w-5 h-5" />
        </button>

        <button
          type="button"
          onClick={() => setViewMode('history')}
          className={`w-10 h-10 rounded flex items-center justify-center transition-colors ${
            viewMode === 'history'
              ? 'bg-accent-primary/10 text-accent-primary border border-accent-primary/30'
              : 'text-text-muted hover:text-text-primary hover:bg-bg-hover'
          }`}
          title="Submission History (Alt+3)"
        >
          <History className="w-5 h-5" />
        </button>

        <div className="w-6 h-[1px] bg-border-subtle mx-auto my-2" />

        <button
          type="button"
          onClick={createNewSession}
          className="w-10 h-10 rounded flex items-center justify-center text-text-muted hover:text-accent-primary hover:bg-bg-hover transition-colors"
          title="New Python File"
        >
          <Plus className="w-5 h-5" />
        </button>
      </nav>

      {/* Bottom AI Assistant Toggle */}
      <div className="flex flex-col space-y-2 w-full px-2">
        <button
          type="button"
          onClick={() => setIsAssistantOpen(!isAssistantOpen)}
          className={`w-10 h-10 rounded flex items-center justify-center relative transition-colors ${
            isAssistantOpen
              ? 'bg-accent-ai/20 text-accent-ai border border-accent-ai/40'
              : 'text-text-muted hover:text-accent-ai hover:bg-bg-hover'
          }`}
          title="Toggle CodeSense AI Assistant"
        >
          <Bot className="w-5 h-5" />
          <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-accent-ai" />
        </button>
      </div>
    </aside>
  );
};
