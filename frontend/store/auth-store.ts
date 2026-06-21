"use client";

import { create } from "zustand";

import { persistToken, getStoredToken } from "@/lib/token";
import { authService } from "@/services/auth-service";
import type { LoginPayload, RegisterPayload, User } from "@/types/auth";

type AuthStatus = "idle" | "loading" | "authenticated" | "unauthenticated";

interface AuthState {
  token: string | null;
  user: User | null;
  status: AuthStatus;
  error: string | null;
  bootstrap: () => Promise<void>;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  refresh: () => Promise<void>;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  token: null,
  user: null,
  status: "idle",
  error: null,

  async bootstrap() {
    const token = getStoredToken();
    if (!token) {
      set({ token: null, user: null, status: "unauthenticated" });
      return;
    }

    set({ token, status: "loading", error: null });
    try {
      const user = await authService.me();
      set({ user, status: "authenticated" });
      void get().refresh();
    } catch (error) {
      persistToken(null);
      set({ token: null, user: null, status: "unauthenticated", error: (error as Error).message });
    }
  },

  async login(payload) {
    set({ status: "loading", error: null });
    try {
      const token = await authService.login(payload);
      persistToken(token.access_token);
      const user = await authService.me();
      set({ token: token.access_token, user, status: "authenticated" });
    } catch (error) {
      persistToken(null);
      set({ token: null, user: null, status: "unauthenticated", error: (error as Error).message });
      throw error;
    }
  },

  async register(payload) {
    set({ status: "loading", error: null });
    await authService.register(payload);
    await get().login({ username_or_email: payload.username, password: payload.password });
  },

  async refresh() {
    if (!getStoredToken()) return;
    try {
      const refreshed = await authService.refresh();
      persistToken(refreshed.access_token);
      set({ token: refreshed.access_token });
    } catch {
      get().logout();
    }
  },

  logout() {
    persistToken(null);
    set({ token: null, user: null, status: "unauthenticated", error: null });
    if (typeof window !== "undefined") window.location.href = "/login";
  }
}));
