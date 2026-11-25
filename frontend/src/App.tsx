import React, { useState } from 'react';
import Editor from '@monaco-editor/react';
import { Terminal, Shield, Cpu, Play } from 'lucide-react';

const INITIAL_CODE = `"""
CodeSense Architecture Verification Script
Target: Python 3.10+
Deterministic Static Analysis & Sandboxed Execution
"""

def calculate_harmonic_series(n: int) -> float:
    """Compute the sum of 1/k for k=1..n."""
    if n <= 0:
        raise ValueError("n must be a positive integer")
    total = 0.0
    for k in range(1, n + 1):
        total += 1.0 / k
    return total

if __name__ == "__main__":
    result = calculate_harmonic_series(10)
    print(f"H(10) = {result:.6f}")
`;

export const App: React.FC = () => {
  const [code, setCode] = useState<string>(INITIAL_CODE);

  return (
    <div className="min-h-screen bg-background text-text-primary flex flex-col">
      {/* Top Navigation Bar */}
      <header className="h-14 border-b border-surface-border bg-surface flex items-center justify-between px-6">
        <div className="flex items-center space-x-3">
          <Terminal className="w-5 h-5 text-accent-blue" />
          <span className="font-semibold text-base tracking-wide text-text-primary">CodeSense</span>
          <span className="text-xs px-2 py-0.5 rounded bg-surface-subtle text-text-secondary border border-surface-border">
            Phase 3 Environment Ready
          </span>
        </div>
        <div className="flex items-center space-x-4 text-xs text-text-secondary">
          <div className="flex items-center space-x-1.5">
            <Cpu className="w-4 h-4 text-accent-emerald" />
            <span>FastAPI: Connected</span>
          </div>
          <div className="flex items-center space-x-1.5">
            <Shield className="w-4 h-4 text-accent-blue" />
            <span>Sandbox: Configured</span>
          </div>
        </div>
      </header>

      {/* Main Workspace Area */}
      <main className="flex-1 p-6 flex flex-col space-y-4 max-w-7xl mx-auto w-full">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-lg font-medium text-text-primary">Active Editor Workspace</h1>
            <p className="text-xs text-text-muted mt-0.5">Monaco Editor mounted with Python syntax validation.</p>
          </div>
          <button 
            type="button" 
            className="flex items-center space-x-2 px-3 py-1.5 bg-surface-subtle hover:bg-surface-border text-xs text-text-primary rounded border border-surface-border transition-colors"
          >
            <Play className="w-3.5 h-3.5 text-accent-emerald" />
            <span>Execute In Sandbox</span>
          </button>
        </div>

        {/* Editor Container */}
        <div className="flex-1 min-h-[500px] rounded border border-surface-border overflow-hidden bg-[#1E1E1E]">
          <Editor
            height="100%"
            defaultLanguage="python"
            theme="vs-dark"
            value={code}
            onChange={(val) => setCode(val || '')}
            options={{
              minimap: { enabled: false },
              fontSize: 13,
              fontFamily: "'Fira Code', 'JetBrains Mono', Consolas, monospace",
              fontLigatures: true,
              scrollBeyondLastLine: false,
              automaticLayout: true,
              tabSize: 4,
            }}
          />
        </div>
      </main>

      {/* Footer */}
      <footer className="h-9 border-t border-surface-border bg-surface flex items-center justify-between px-6 text-xs text-text-muted">
        <span>CodeSense v1.0.0</span>
        <span>Deterministic Scoring • Local Sandboxing • Non-Root Isolation</span>
      </footer>
    </div>
  );
};

export default App;
