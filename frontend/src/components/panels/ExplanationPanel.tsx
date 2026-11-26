import React from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { ExplanationLevel } from '../../types/analysis';
import { BookOpen, Clock, HardDrive, ListTree, Lightbulb } from 'lucide-react';
import { Badge } from '../common/Badge';

export const ExplanationPanel: React.FC = () => {
  const { explanationData, explanationLevel, setExplanationLevel, isAnalyzing } = useWorkspace();

  if (isAnalyzing) {
    return (
      <div className="p-6 flex flex-col items-center justify-center h-full text-text-muted space-y-2">
        <div className="w-5 h-5 border-2 border-accent-ai border-t-transparent rounded-full animate-spin" />
        <span className="text-xs">Synthesizing multi-level code explanation...</span>
      </div>
    );
  }

  const content = explanationData.levelContent[explanationLevel];

  return (
    <div className="p-4 space-y-5 overflow-y-auto h-full text-xs">
      {/* AI Offline / Provenance Notice */}
      {explanationData.aiAvailable === false && (
        <div className="bg-status-warning/10 border border-status-warning/30 text-status-warning p-2.5 rounded text-[11px]">
          Local AI explanation offline: {explanationData.aiErrorDetail || 'Start Ollama to generate tailored Beginner/Intermediate/Advanced explanations.'}
        </div>
      )}

      {explanationData.aiProvenance && (
        <div className="bg-bg-subtle px-3 py-1.5 rounded border border-border-subtle flex items-center justify-between text-[11px] text-text-muted font-mono">
          <span>Model: {explanationData.aiProvenance.model}</span>
          <span>{explanationData.aiProvenance.contextScope}</span>
        </div>
      )}

      {/* Level Selector Tabs */}
      <div className="flex items-center justify-between border-b border-border-subtle pb-2">
        <span className="font-semibold text-text-primary text-sm flex items-center space-x-1.5">
          <BookOpen className="w-4 h-4 text-accent-ai" />
          <span>Code Understanding</span>
        </span>

        <div className="flex bg-bg-subtle p-0.5 rounded border border-border-subtle">
          {(['beginner', 'intermediate', 'advanced'] as ExplanationLevel[]).map((level) => (
            <button
              key={level}
              type="button"
              onClick={() => setExplanationLevel(level)}
              className={`px-2.5 py-0.5 text-xs rounded uppercase font-medium tracking-wider transition-colors ${
                explanationLevel === level
                  ? 'bg-accent-primary text-white'
                  : 'text-text-muted hover:text-text-primary'
              }`}
            >
              {level}
            </button>
          ))}
        </div>
      </div>

      {/* Summary Section */}
      <div className="bg-bg-subtle p-3 rounded border border-border-subtle space-y-1.5">
        <span className="font-semibold text-text-primary block">High-Level Conceptual Summary</span>
        <p className="text-text-secondary leading-relaxed">{explanationData.summary}</p>
      </div>

      {/* Time & Space Complexity Breakdown */}
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
          <div className="flex items-center space-x-1.5 text-text-muted">
            <Clock className="w-3.5 h-3.5 text-status-info" />
            <span className="font-medium">Time Complexity</span>
          </div>
          <span className="text-base font-mono font-bold text-text-primary">
            {explanationData.complexity.time}
          </span>
          <p className="text-[11px] text-text-muted leading-tight pt-1">
            {explanationData.complexity.timeRationale}
          </p>
        </div>

        <div className="bg-bg-panel p-3 rounded border border-border-subtle space-y-1">
          <div className="flex items-center space-x-1.5 text-text-muted">
            <HardDrive className="w-3.5 h-3.5 text-accent-primary" />
            <span className="font-medium">Auxiliary Space</span>
          </div>
          <span className="text-base font-mono font-bold text-text-primary">
            {explanationData.complexity.space}
          </span>
          <p className="text-[11px] text-text-muted leading-tight pt-1">
            {explanationData.complexity.spaceRationale}
          </p>
        </div>
      </div>

      {/* Level-Specific Structured Guidance */}
      <div className="bg-bg-panel p-3.5 rounded border border-border-subtle space-y-3">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-text-primary uppercase tracking-wider text-[11px]">
            {explanationLevel} Depth Analysis
          </span>
          <Badge variant="ai">AI Synthesized</Badge>
        </div>

        <p className="text-text-secondary leading-relaxed">{content.overview}</p>

        {explanationLevel === 'beginner' && 'analogies' in content && (
          <div className="space-y-1.5 pt-1">
            <span className="font-medium text-text-primary text-[11px] flex items-center space-x-1">
              <Lightbulb className="w-3.5 h-3.5 text-status-warning" />
              <span>Real-World Analogies:</span>
            </span>
            <ul className="list-disc list-inside space-y-1 text-text-muted pl-1">
              {content.analogies.map((a, i) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
          </div>
        )}

        {explanationLevel === 'intermediate' && 'edgeCases' in content && (
          <div className="space-y-1.5 pt-1">
            <span className="font-medium text-text-primary text-[11px]">Boundary Conditions & Invariants:</span>
            <ul className="list-disc list-inside space-y-1 text-text-muted pl-1">
              {content.edgeCases.map((e, i) => (
                <li key={i}>{e}</li>
              ))}
            </ul>
          </div>
        )}

        {explanationLevel === 'advanced' && 'optimizationPotential' in content && (
          <div className="space-y-1.5 pt-1">
            <span className="font-medium text-text-primary text-[11px]">Bytecode & C-Level Optimization:</span>
            <ul className="list-disc list-inside space-y-1 text-text-muted pl-1">
              {content.optimizationPotential.map((o, i) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Line-by-Line Annotations */}
      <div className="space-y-2">
        <span className="font-medium text-text-muted uppercase tracking-wider text-[11px] flex items-center space-x-1.5">
          <ListTree className="w-3.5 h-3.5" />
          <span>AST Annotated Nodes</span>
        </span>
        <div className="space-y-1.5">
          {explanationData.lineAnnotations.map((ann, idx) => (
            <div
              key={idx}
              className="bg-bg-subtle p-2.5 rounded border border-border-subtle flex items-start space-x-2"
            >
              <span className="font-mono text-accent-primary font-bold shrink-0">
                L{ann.lineNumber}:
              </span>
              <span className="text-text-secondary leading-relaxed">{ann.explanation}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
