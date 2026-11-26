import React, { useEffect } from 'react';
import Editor, { OnMount } from '@monaco-editor/react';
import { useWorkspace } from '../../context/WorkspaceContext';

export const CodeEditor: React.FC = () => {
  const { activeCode, setActiveCode, isDirty, registerEditorNavigator } = useWorkspace();

  const lineCount = activeCode.split('\n').length;
  const byteSize = new Blob([activeCode]).size;

  const handleEditorMount: OnMount = (editor) => {
    registerEditorNavigator((line: number, column: number = 1) => {
      const targetLine = Math.max(1, line);
      const targetCol = Math.max(1, column);
      editor.revealLineInCenter(targetLine);
      editor.setPosition({ lineNumber: targetLine, column: targetCol });
      editor.focus();
    });
  };

  useEffect(() => {
    return () => {
      registerEditorNavigator(() => {});
    };
  }, []);

  return (
    <div className="flex-1 flex flex-col h-full bg-[#0A0D14] overflow-hidden">
      {/* Editor Sub-header / File Bar */}
      <div className="h-7 bg-bg-panel border-b border-border-subtle flex items-center justify-between px-3 text-xs select-none">
        <div className="flex items-center space-x-2">
          <span className="w-2 h-2 rounded-full bg-accent-primary/80" />
          <span className="font-mono text-text-primary text-[11px]">active_script.py</span>
          {isDirty && <span className="text-[10px] text-status-warning font-mono">• Modified</span>}
        </div>
        <div className="flex items-center space-x-3 text-[11px] text-text-muted font-mono">
          <span>{lineCount} lines</span>
          <span>{byteSize} bytes</span>
          <span>UTF-8</span>
          <span className="text-accent-primary">Python 3.12</span>
        </div>
      </div>

      {/* Main Monaco Instance */}
      <div className="flex-1 w-full h-full">
        <Editor
          height="100%"
          language="python"
          theme="vs-dark"
          value={activeCode}
          onChange={(val) => setActiveCode(val || '')}
          onMount={handleEditorMount}
          options={{
            minimap: { enabled: true, maxColumn: 80, scale: 0.75 },
            fontSize: 13,
            fontFamily: "'JetBrains Mono', 'Fira Code', Consolas, monospace",
            fontLigatures: true,
            lineNumbers: 'on',
            renderWhitespace: 'selection',
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 4,
            cursorBlinking: 'smooth',
            cursorSmoothCaretAnimation: 'on',
            smoothScrolling: true,
            contextmenu: true,
            folding: true,
            guides: {
              indentation: true,
              bracketPairs: true,
            },
          }}
        />
      </div>
    </div>
  );
};
