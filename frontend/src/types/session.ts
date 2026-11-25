import { ExecutionRunResult } from './analysis';

export interface CodeSession {
  id: string;
  title: string;
  description: string;
  language: 'python';
  code: string;
  createdAt: string;
  updatedAt: string;
  qualityScore?: number;
  lastRunStatus?: ExecutionRunResult['status'];
  tags: string[];
}

export interface SubmissionHistoryItem {
  id: string;
  sessionId: string;
  timestamp: string;
  codeSnippet: string;
  fullCode: string;
  lineCount: number;
  qualityScore: number;
  executionStatus: 'SUCCESS' | 'ERROR' | 'TIMEOUT';
  issuesCount: number;
  durationMs: number;
}
