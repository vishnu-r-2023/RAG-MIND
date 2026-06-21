"use client";

import dynamic from "next/dynamic";
import { memo, useMemo, useState } from "react";
import { Bot, RotateCw, Check, Copy, User } from "lucide-react";
import { toast } from "sonner";

import { CitationList } from "@/components/chat/citation-list";
import { TypingIndicator } from "@/components/chat/typing-indicator";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/auth-store";
import type { ChatMessage as ChatMessageType } from "@/types/chat";

const MarkdownRenderer = dynamic(() => import("@/components/chat/markdown-renderer").then((module) => module.MarkdownRenderer), {
  ssr: false,
  loading: () => <Skeleton className="h-20 w-full animate-pulse" />
});

interface ChatMessageProps {
  message: ChatMessageType;
  onRegenerate?: () => void;
  isLast?: boolean;
}

export const ChatMessage = memo(function ChatMessage({ message, onRegenerate, isLast }: ChatMessageProps) {
  const isUser = message.role === "user";
  const user = useAuthStore((state) => state.user);
  const initials = user?.username?.[0]?.toUpperCase() ?? "U";
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    if (!message.content) return;
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      toast.success("Copied to clipboard");
      window.setTimeout(() => setCopied(false), 1200);
    } catch {
      toast.error("Failed to copy message");
    }
  }

  const timeStr = useMemo(() => {
    if (!message.createdAt) return "";
    try {
      const date = new Date(message.createdAt);
      return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch {
      return "";
    }
  }, [message.createdAt]);

  const cleanContent = useMemo(() => {
    if (isUser || !message.content) return message.content;
    return message.content.replace(/(?:\r?\n)*Sources:\s*(?:[\s\S]*)$/i, "").trim();
  }, [message.content, isUser]);

  if (isUser) {
    return (
      <div className="flex flex-col items-end gap-2 w-full mb-4 message-row">
        <div className="flex items-end gap-3 max-w-[95%] md:max-w-[85%]">
          <div className="flex flex-col min-w-0 user-bubble p-5 text-white">
            <div className="text-base leading-relaxed break-words font-body font-normal text-white">
              {message.content ? (
                <MarkdownRenderer content={message.content} />
              ) : message.pending ? (
                <TypingIndicator />
              ) : null}
            </div>

            {message.content && (
              <div className="mt-3 flex items-center justify-between gap-4 text-[10px] opacity-70 select-none text-white/80">
                <button
                  type="button"
                  onClick={handleCopy}
                  className="flex items-center gap-1.5 hover:text-white transition-colors text-[10px] font-medium"
                >
                  {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                  <span>{copied ? "Copied" : "Copy"}</span>
                </button>
                {timeStr && <span>{timeStr}</span>}
              </div>
            )}
          </div>
          <div className="w-10 h-10 rounded-xl bg-white/5 border border-white/10 flex-shrink-0 flex items-center justify-center select-none self-end">
            <User className="h-5 w-5 text-white/95" aria-hidden="true" />
          </div>
        </div>
      </div>
    );
  }

  // Assistant Message
  return (
    <div className="flex justify-start mb-4 ai-message-row message-row">
      <div className="flex items-start gap-4 max-w-[95%] md:max-w-[90%]">
        <div className="w-10 h-10 rounded-xl glass-panel flex-shrink-0 flex items-center justify-center border border-primary/20 select-none animate-pulse-soft">
          <Bot className="h-5 w-5 text-primary" aria-hidden="true" />
        </div>
        <div className="assistant-card p-5 flex flex-col min-w-0 text-on-background">
          {/* Message content */}
          <div className="text-base leading-relaxed break-words font-body font-normal text-foreground">
            {cleanContent ? (
              <MarkdownRenderer content={cleanContent} />
            ) : message.pending ? (
              <TypingIndicator />
            ) : null}
          </div>

          {/* Citations section */}
          {message.sources && message.sources.length > 0 && (
            <CitationList citations={message.sources} />
          )}

          {/* Action Row */}
          {message.content && (
            <div className="flex items-center gap-4 mt-4 pt-3 border-t border-white/5 text-xs text-muted-foreground">
              <button
                type="button"
                onClick={handleCopy}
                className="flex items-center gap-1.5 hover:text-primary transition-colors text-xs font-medium text-muted-foreground"
              >
                {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{copied ? "Copied" : "Copy"}</span>
              </button>
              {isLast && onRegenerate && (
                <button
                  type="button"
                  onClick={onRegenerate}
                  title="Regenerate response"
                  aria-label="Regenerate response"
                  className="flex items-center gap-1 hover:text-primary transition-colors text-xs font-medium text-muted-foreground"
                >
                  <RotateCw className="h-3.5 w-3.5" />
                  <span>Regenerate</span>
                </button>
              )}
              {timeStr && <span className="ml-auto text-[10px] text-muted-foreground/50">{timeStr}</span>}
            </div>
          )}
        </div>
      </div>
    </div>
  );
});
