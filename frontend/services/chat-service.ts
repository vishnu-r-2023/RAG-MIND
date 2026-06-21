import { API_BASE_URL } from "@/lib/constants";
import { getStoredToken } from "@/lib/token";
import { apiRequest, ApiError } from "@/services/api-client";
import type { ChatRequest, ChatResponse, Citation, StreamHandlers } from "@/types/chat";

export const chatService = {
  chat(payload: ChatRequest) {
    return apiRequest<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  },

  async streamChat(payload: ChatRequest, handlers: StreamHandlers, signal?: AbortSignal) {
    const token = getStoredToken();
    const response = await fetch(`${API_BASE_URL}/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {})
      },
      body: JSON.stringify(payload),
      signal
    });

    if (!response.ok || !response.body) {
      handlers.onError(new ApiError(`Streaming failed with ${response.status}`, response.status));
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let sawDone = false;

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() ?? "";

        for (const chunk of chunks) {
          const parsed = parseSseChunk(chunk);
          if (!parsed) continue;
          if (parsed.event === "done") {
            sawDone = true;
            handlers.onDone();
            continue;
          }
          const sessionId = parsed.data.session_id as string | null | undefined;
          if (parsed.data.token) handlers.onToken(String(parsed.data.token), sessionId);
          if (parsed.data.sources) handlers.onSources(parsed.data.sources as Citation[], sessionId);
        }
      }

      if (buffer.trim()) {
        const parsed = parseSseChunk(buffer);
        if (parsed?.data.sources) {
          const sessionId = parsed.data.session_id as string | null | undefined;
          handlers.onSources(parsed.data.sources as Citation[], sessionId);
        }
      }
      if (!sawDone) handlers.onDone();
    } catch (error) {
      if ((error as Error).name !== "AbortError") handlers.onError(error as Error);
    }
  },

  generateTitle(question: string) {
    return apiRequest<{ title: string }>("/chat/title", {
      method: "POST",
      body: JSON.stringify({ question })
    });
  }
};

function parseSseChunk(chunk: string): { event?: string; data: Record<string, unknown> } | null {
  const lines = chunk.split("\n").map((line) => line.trim());
  const event = lines.find((line) => line.startsWith("event:"))?.replace("event:", "").trim();
  const dataLine = lines.find((line) => line.startsWith("data:"));
  if (!dataLine) return null;
  const raw = dataLine.replace("data:", "").trim();
  return { event, data: raw ? JSON.parse(raw) : {} };
}
