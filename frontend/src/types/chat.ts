export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  isStreaming?: boolean;
  contextScope?: 'active_file' | 'selection' | 'full_project';
  referencedLines?: [number, number];
  provenance: 'DETERMINISTIC_STATIC' | 'LLM_REASONING' | 'SANDBOX_EXECUTION';
}
