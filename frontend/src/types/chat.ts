export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  isStreaming?: boolean;
  isError?: boolean;
  model?: string;
  contextScope?: 'active_file' | 'selection' | 'full_project' | 'FULL_SOURCE' | 'PARTIAL_SLICED' | 'EMPTY' | 'NO_CODE';
  analyzedLineRange?: [number, number];
  omittedLineCount?: number;
  provenanceNotice?: string;
  referencedLines?: [number, number];
  provenance: 'DETERMINISTIC_STATIC' | 'LLM_REASONING' | 'SANDBOX_EXECUTION';
}

export interface OllamaStatus {
  available: boolean;
  status: string;
  configured_model: string;
  detail: string;
}
