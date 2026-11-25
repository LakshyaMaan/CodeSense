import React from 'react';
import { WorkspaceProvider, useWorkspace } from './context/WorkspaceContext';
import { Sidebar } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { WorkspaceView } from './components/workspace/WorkspaceView';
import { DashboardView } from './components/dashboard/DashboardView';
import { HistoryView } from './components/history/HistoryView';
import { AssistantDrawer } from './components/assistant/AssistantDrawer';

const AppContent: React.FC = () => {
  const { viewMode } = useWorkspace();

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-bg-main text-text-primary font-sans antialiased">
      {/* Global Vertical Left Navigation */}
      <Sidebar />

      {/* Main Experience Layout */}
      <div className="flex-1 flex flex-col h-full overflow-hidden">
        {/* Workspace Action Toolbar */}
        <Header />

        {/* Dynamic View Body */}
        <main className="flex-1 flex overflow-hidden">
          {viewMode === 'workspace' && <WorkspaceView />}
          {viewMode === 'dashboard' && <DashboardView />}
          {viewMode === 'history' && <HistoryView />}
        </main>
      </div>

      {/* Collapsible Grounded AI Assistant Drawer */}
      <AssistantDrawer />
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <WorkspaceProvider>
      <AppContent />
    </WorkspaceProvider>
  );
};

export default App;
