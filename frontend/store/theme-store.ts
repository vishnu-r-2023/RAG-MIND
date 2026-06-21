"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { ThemeMode } from "@/types/settings";

interface ThemeState {
  mode: ThemeMode;
  resolvedMode: "light" | "dark";
  initialize: () => void;
  setMode: (mode: ThemeMode) => void;
}

function resolveTheme(mode: ThemeMode): "light" | "dark" {
  return "dark";
}

function applyTheme(mode: ThemeMode) {
  if (typeof document === "undefined") return "dark";
  document.documentElement.classList.add("dark");
  document.documentElement.classList.remove("light");
  return "dark";
}

export const useThemeStore = create<ThemeState>()(
  persist(
    (set, get) => ({
      mode: "dark",
      resolvedMode: "dark",
      initialize: () => set({ mode: "dark", resolvedMode: applyTheme("dark") }),
      setMode: (mode) => set({ mode: "dark", resolvedMode: applyTheme("dark") })
    }),
    { name: "rag-theme" }
  )
);
