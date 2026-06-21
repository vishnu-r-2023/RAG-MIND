"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { useAuthStore } from "@/store/auth-store";
import { useThemeStore } from "@/store/theme-store";

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            refetchOnWindowFocus: false,
            retry: 1
          }
        }
      })
  );
  const initializeTheme = useThemeStore((state) => state.initialize);
  const bootstrap = useAuthStore((state) => state.bootstrap);

  useEffect(() => {
    initializeTheme();
    void bootstrap();
  }, [bootstrap, initializeTheme]);

  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}
