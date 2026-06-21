"use client";

import { Loader2, SendHorizontal, Paperclip, Mic } from "lucide-react";
import { useRouter } from "next/navigation";
import { FormEvent, KeyboardEvent, useEffect, useRef } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { useChatStore } from "@/store/chat-store";

interface ChatComposerProps {
  disabled?: boolean;
  onSubmit: (value: string) => void;
}

export function ChatComposer({ disabled, onSubmit }: ChatComposerProps) {
  const router = useRouter();
  const value = useChatStore((state) => state.composerValue);
  const setValue = useChatStore((state) => state.setComposerValue);
  const lastSentMessage = useChatStore((state) => state.lastSentMessage);
  const setLastSentMessage = useChatStore((state) => state.setLastSentMessage);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    const nextHeight = Math.min(textarea.scrollHeight, 150);
    textarea.style.height = `${nextHeight}px`;
  }, [value]);

  function submit(event?: FormEvent) {
    event?.preventDefault();
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    setValue("");
    setLastSentMessage(trimmed);
    onSubmit(trimmed);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    } else if (event.key === "ArrowUp") {
      if (!value.trim() && lastSentMessage) {
        event.preventDefault();
        setValue(lastSentMessage);
      }
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-full flex-col gap-3 px-1 md:px-4">
      <form 
        className="glass-panel ai-input-glow rounded-2xl p-1.5 flex items-center gap-2 focus-within:ring-2 focus-within:ring-primary/20 transition-all border border-white/10" 
        onSubmit={submit}
      >
        <button 
          type="button" 
          className="p-2.5 text-muted-foreground hover:text-primary transition-colors shrink-0"
          title="Attach file"
          onClick={() => router.push("/upload")}
        >
          <Paperclip className="h-4.5 w-4.5" />
        </button>

        <Textarea
          ref={textareaRef}
          id="chat-composer"
          aria-label="Message"
          className="max-h-[150px] min-h-[40px] resize-none border-0 bg-transparent py-2.5 px-1 shadow-none focus-visible:ring-0 focus-visible:ring-offset-0 overflow-y-auto flex-1 w-full text-foreground placeholder:text-muted-foreground/40"
          placeholder="Ask RAG MIND about the documents..."
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={onKeyDown}
          disabled={disabled}
          rows={1}
        />

        <div className="flex items-center gap-1.5 pr-1.5 shrink-0">
          <button 
            type="button" 
            className="p-2.5 text-muted-foreground hover:text-primary transition-colors"
            title="Use voice input"
            onClick={() => toast.info("Voice input is not supported in this workspace.")}
          >
            <Mic className="h-4.5 w-4.5" />
          </button>
          
          <Button 
            className="w-10 h-10 bg-primary text-black rounded-xl flex items-center justify-center hover:opacity-90 active:scale-95 transition-all p-0 border-0 hover:bg-primary/95" 
            type="submit" 
            disabled={disabled || !value.trim()} 
            aria-label="Send message"
          >
            {disabled ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <SendHorizontal className="h-4 w-4" aria-hidden="true" />}
          </Button>
        </div>
      </form>
    </div>
  );
}
