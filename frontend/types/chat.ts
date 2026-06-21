export interface Citation {
  filename: string;
  page?: number | null;
  text: string;
  score: number;
}

export interface ChatRequest {
  question: string;
  session_id?: string | null;
}

export interface ChatResponse {
  answer: string;
  sources: Citation[];
  session_id?: string | null;
}

export type MessageRole = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  createdAt: string;
  sources?: Citation[];
  pending?: boolean;
}

export interface StreamHandlers {
  onToken: (token: string, sessionId?: string | null) => void;
  onSources: (sources: Citation[], sessionId?: string | null) => void;
  onDone: () => void;
  onError: (error: Error) => void;
}
