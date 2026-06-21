"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { useChatStore } from "@/store/chat-store";

export function useKeyboardShortcuts() {
  const startNewChat = useChatStore((state) => state.startNewChat);
  const router = useRouter();

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const isTyping = target?.tagName === "INPUT" || target?.tagName === "TEXTAREA" || target?.isContentEditable;

      // Focus search: Ctrl + K
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        document.getElementById("chat-search")?.focus();
      }

      // New Chat: Ctrl + Shift + N
      if ((event.metaKey || event.ctrlKey) && event.shiftKey && event.key.toLowerCase() === "n") {
        event.preventDefault();
        const sessionId = startNewChat();
        router.push(`/chat/${encodeURIComponent(sessionId)}`);
      }

      // Toggle Sidebar: Ctrl + B
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "b") {
        event.preventDefault();
        window.dispatchEvent(new Event("toggle-sidebar"));
      }

      // Dismiss Search: Escape
      if (event.key === "Escape") {
        if (document.activeElement?.id === "chat-search") {
          (document.activeElement as HTMLElement).blur();
        }
      }

      // Focus Composer: / (if not typing)
      if (event.key === "/" && !isTyping) {
        event.preventDefault();
        document.getElementById("chat-composer")?.focus();
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [router, startNewChat]);
}
