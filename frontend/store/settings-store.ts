"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { ChatSettings } from "@/types/settings";

interface SettingsState extends ChatSettings {
  updateSettings: (settings: Partial<ChatSettings>) => void;
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      provider: "ollama",
      model: "nemotron-3-super:cloud",
      temperature: 0.2,
      maxRetrievedChunks: 8,
      chunksSentToLlm: 3,
      theme: "system",
      streaming: true,
      updateSettings: (settings) => set(settings)
    }),
    { name: "rag-chat-settings" }
  )
);
