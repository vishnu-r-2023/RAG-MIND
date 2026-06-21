export interface ChatHistoryItem {
  id: number;
  session_id: string;
  question: string;
  answer: string;
  created_at: string;
}

export interface ChatSessionSummary {
  session_id: string;
  title: string;
  message_count: number;
  updated_at: string;
  preview?: string | null;
}
