"use client";

import { create } from "zustand";

interface ChatState {
  currentSessionId: string | null;
  composerValue: string;
  lastSentMessage: string;
  setCurrentSession: (sessionId: string | null) => void;
  setComposerValue: (value: string) => void;
  setLastSentMessage: (value: string) => void;
  startNewChat: () => string;
}

function createSessionId() {
  return typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `chat-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

function logChatState(label: string, state: Pick<ChatState, "currentSessionId" | "composerValue">) {
  console.log(label, {
    currentSessionId: state.currentSessionId,
    composerValue: state.composerValue
  });
}

export const useChatStore = create<ChatState>((set) => ({
  currentSessionId: null,
  composerValue: "",
  lastSentMessage: "",
  setCurrentSession: (sessionId) =>
    set((state) => {
      logChatState("Before Current Chat Update", state);
      const nextState = { currentSessionId: sessionId, composerValue: state.composerValue };
      logChatState("After Current Chat Update", nextState);
      return { currentSessionId: sessionId };
    }),
  setComposerValue: (value) => set({ composerValue: value }),
  setLastSentMessage: (value) => set({ lastSentMessage: value }),
  startNewChat: () => {
    const sessionId = createSessionId();
    set((state) => {
      logChatState("Before New Chat", state);
      const nextState = { currentSessionId: sessionId, composerValue: "" };
      logChatState("After New Chat", nextState);
      return { currentSessionId: sessionId, composerValue: "" };
    });
    return sessionId;
  }
}));
