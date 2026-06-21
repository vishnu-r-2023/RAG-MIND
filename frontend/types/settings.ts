export type ThemeMode = "light" | "dark" | "system";

export interface ChatSettings {
  provider: "ollama" | "openai" | "mock";
  model?: string;
  temperature: number;
  maxRetrievedChunks: number;
  chunksSentToLlm?: number;
  theme: ThemeMode;
  streaming: boolean;
}
