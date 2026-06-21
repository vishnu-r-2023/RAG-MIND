import { apiRequest } from "@/services/api-client";
import type { ChatHistoryItem, ChatSessionSummary } from "@/types/history";

export const historyService = {
  listHistory(sessionId?: string | null) {
    const query = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    return apiRequest<ChatHistoryItem[]>(`/history${query}`);
  },
  listSessions() {
    return apiRequest<ChatSessionSummary[]>("/history/sessions");
  },
  renameSession(sessionId: string, title: string) {
    return apiRequest<ChatSessionSummary>(`/history/sessions/${encodeURIComponent(sessionId)}`, {
      method: "PATCH",
      body: JSON.stringify({ title })
    });
  },
  deleteSession(sessionId: string) {
    return apiRequest<void>(`/history/sessions/${encodeURIComponent(sessionId)}`, {
      method: "DELETE"
    });
  },
  deleteEntry(chatId: number) {
    return apiRequest<void>(`/history/${chatId}`, {
      method: "DELETE"
    });
  }
};
