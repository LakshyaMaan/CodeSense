import React, { useState, useRef, useEffect } from 'react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Bot, Send, X, Terminal, Square, AlertTriangle } from 'lucide-react';
import { Badge } from '../common/Badge';

export const AssistantDrawer: React.FC = () => {
  const {
    isAssistantOpen,
    setIsAssistantOpen,
    chatMessages,
    sendAssistantMessage,
    stopAssistantStream,
    isAssistantStreaming,
    ollamaStatus,
  } = useWorkspace();
  const [inputText, setInputText] = useState<string>('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isAssistantOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatMessages, isAssistantOpen]);

  if (!isAssistantOpen) return null;

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    if (inputText.trim() && !isAssistantStreaming) {
      sendAssistantMessage(inputText);
      setInputText('');
    }
  };

  const quickPrompts = [
    'Why did my program fail?',
    'Explain the static findings in this file.',
    'What is the time and space complexity?',
    'How can I improve readability cleanly?',
  ];

  return (
    <div className="fixed inset-y-0 right-0 w-96 bg-bg-panel border-l border-border-subtle shadow-panel flex flex-col z-30 select-none animate-in slide-in-from-right duration-150">
      {/* Header */}
      <div className="h-12 bg-bg-subtle border-b border-border-subtle flex items-center justify-between px-4">
        <div className="flex items-center space-x-2">
          <div className="w-6 h-6 rounded bg-accent-ai/20 border border-accent-ai/40 flex items-center justify-center text-accent-ai">
            <Bot className="w-4 h-4" />
          </div>
          <div>
            <span className="text-xs font-semibold text-text-primary block leading-tight">
              CodeSense Assistant
            </span>
            <span className="text-[10px] text-accent-ai font-mono">
              {ollamaStatus.available ? `${ollamaStatus.configured_model} • Online` : 'AI Offline'}
            </span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setIsAssistantOpen(false)}
          className="text-text-muted hover:text-text-primary p-1 rounded"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Offline Banner */}
      {!ollamaStatus.available && (
        <div className="px-3 py-2 bg-status-warning/10 border-b border-status-warning/30 text-status-warning text-[11px] flex items-center space-x-2">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          <span className="truncate" title={ollamaStatus.detail}>
            Ollama offline ({ollamaStatus.configured_model}). Static analysis stays active.
          </span>
        </div>
      )}

      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3.5 text-xs select-text">
        {chatMessages.map((msg) => (
          <div
            key={msg.id}
            className={`space-y-1.5 ${msg.role === 'user' ? 'ml-6' : 'mr-2'}`}
          >
            <div className="flex items-center justify-between text-[10px] text-text-muted">
              <span className="font-medium text-text-secondary uppercase">
                {msg.role === 'user' ? 'You' : 'CodeSense AI'}
              </span>
              <div className="flex items-center space-x-1.5">
                <Badge
                  variant={
                    msg.isError
                      ? 'high'
                      : msg.provenance === 'DETERMINISTIC_STATIC'
                      ? 'deterministic'
                      : 'ai'
                  }
                >
                  {msg.isError
                    ? 'Unavailable'
                    : msg.model || (msg.provenance === 'DETERMINISTIC_STATIC' ? 'Static Engine' : 'LLM Reasoning')}
                </Badge>
                <span>{msg.timestamp}</span>
              </div>
            </div>

            <div
              className={`p-3 rounded border leading-relaxed whitespace-pre-wrap ${
                msg.isError
                  ? 'bg-status-error-bg/40 border-status-error/30 text-status-error'
                  : msg.role === 'user'
                  ? 'bg-accent-primary/10 border-accent-primary/20 text-text-primary'
                  : 'bg-bg-subtle border-border-subtle text-text-secondary'
              }`}
            >
              {msg.content || (msg.isStreaming ? 'Generating grounded response...' : '')}
              {msg.isStreaming && (
                <span className="inline-block w-1.5 h-3 ml-1 bg-accent-ai animate-pulse align-middle" />
              )}
            </div>

            {(msg.referencedLines || msg.provenanceNotice) && (
              <div className="flex items-center space-x-1 text-[10px] text-accent-primary font-mono pl-1">
                <Terminal className="w-3 h-3 shrink-0" />
                <span className="truncate" title={msg.provenanceNotice}>
                  {msg.contextScope === 'PARTIAL_SLICED' && msg.analyzedLineRange
                    ? `Slice L${msg.analyzedLineRange[0]}-L${msg.analyzedLineRange[1]} (${msg.omittedLineCount ?? 0} omitted)`
                    : msg.referencedLines
                    ? `Grounded on lines ${msg.referencedLines[0]}-${msg.referencedLines[1]}`
                    : msg.provenanceNotice}
                </span>
              </div>
            )}
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Quick Prompts */}
      <div className="px-3 py-2 border-t border-border-subtle bg-bg-main/50 space-y-1">
        <span className="text-[10px] text-text-muted block font-medium">Quick Prompts:</span>
        <div className="flex flex-wrap gap-1.5">
          {quickPrompts.map((prompt, i) => (
            <button
              key={i}
              type="button"
              disabled={isAssistantStreaming}
              onClick={() => sendAssistantMessage(prompt)}
              className="text-[11px] bg-bg-subtle hover:bg-bg-hover text-text-secondary hover:text-text-primary px-2 py-0.5 rounded border border-border-subtle transition-colors truncate max-w-full disabled:opacity-40"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>

      {/* Input Form */}
      <form onSubmit={handleSend} className="p-3 border-t border-border-subtle bg-bg-subtle flex items-center space-x-2">
        <input
          type="text"
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          placeholder="Ask about your code, errors, or metrics..."
          disabled={isAssistantStreaming}
          className="flex-1 bg-bg-panel border border-border-subtle rounded px-3 py-1.5 text-xs text-text-primary placeholder:text-text-muted focus:outline-none focus:border-accent-primary/60 font-sans disabled:opacity-60"
        />
        {isAssistantStreaming ? (
          <button
            type="button"
            onClick={stopAssistantStream}
            title="Stop generating"
            className="p-1.5 bg-status-error/20 hover:bg-status-error/30 text-status-error border border-status-error/40 rounded transition-colors"
          >
            <Square className="w-3.5 h-3.5 fill-current" />
          </button>
        ) : (
          <button
            type="submit"
            disabled={!inputText.trim()}
            className="p-1.5 bg-accent-primary hover:bg-accent-hover text-white rounded transition-colors disabled:opacity-40"
          >
            <Send className="w-3.5 h-3.5" />
          </button>
        )}
      </form>
    </div>
  );
};
