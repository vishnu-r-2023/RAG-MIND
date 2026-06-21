import { apiRequest } from "@/services/api-client";
import type { LoginPayload, RegisterPayload, TokenResponse, User } from "@/types/auth";

export const authService = {
  login(payload: LoginPayload) {
    return apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      authenticated: false,
      body: JSON.stringify(payload)
    });
  },
  register(payload: RegisterPayload) {
    return apiRequest<User>("/auth/register", {
      method: "POST",
      authenticated: false,
      body: JSON.stringify(payload)
    });
  },
  me() {
    return apiRequest<User>("/auth/me");
  },
  refresh() {
    return apiRequest<TokenResponse>("/auth/refresh", {
      method: "POST"
    });
  }
};
