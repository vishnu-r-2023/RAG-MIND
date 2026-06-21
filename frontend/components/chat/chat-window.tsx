"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { Square, ArrowDown, Sparkles, UploadCloud, X, FileText, CheckCircle2, Lightbulb, Table, BookOpen, AlertCircle, Plus, ArrowRight, Bot, BrainCircuit } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";

import { ChatComposer } from "@/components/chat/chat-composer";
import { ChatMessage } from "@/components/chat/chat-message";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { chatService } from "@/services/chat-service";
import { documentService } from "@/services/document-service";
import { historyService } from "@/services/history-service";
import { useChatStore } from "@/store/chat-store";
import { useDocumentStore } from "@/store/document-store";
import { useSettingsStore } from "@/store/settings-store";
import type { Citation, ChatMessage as ChatMessageType } from "@/types/chat";
import { uid } from "@/lib/utils";


const warningMessage = "⚠️ Unable to generate a response.\n\nPlease try again.";


function upsertAssistantMessage(
  messages: ChatMessageType[],
  assistantId: string,
  updater: (message: ChatMessageType) => ChatMessageType
) {
  const index = messages.findIndex((message) => message.id === assistantId);
  if (index === -1) {
    return [...messages, updater({ id: assistantId, role: "assistant" as const, content: "", createdAt: new Date().toISOString(), sources: [], pending: true })];
  }

  const next = [...messages];
  next[index] = updater(next[index]);
  return next;
}

function replacePendingAssistant(messages: ChatMessageType[], updater: (message: ChatMessageType) => ChatMessageType) {
  const index = messages.findIndex((message) => message.role === "assistant" && message.pending);
  if (index === -1) return messages;

  const next = [...messages];
  next[index] = updater(next[index]);
  return next;
}

export function ChatWindow() {
  const queryClient = useQueryClient();
  const router = useRouter();
  const params = useParams<{ sessionId?: string }>();
  const currentSessionId = useChatStore((state) => state.currentSessionId);
  const setCurrentSession = useChatStore((state) => state.setCurrentSession);
  const startNewChat = useChatStore((state) => state.startNewChat);
  const setComposerValue = useChatStore((state) => state.setComposerValue);
  const selectedDocumentIds = useDocumentStore((state) => state.selectedDocumentIds);
  const toggleDocument = useDocumentStore((state) => state.toggleDocument);
  const streaming = useSettingsStore((state) => state.streaming);
  const [messages, setMessages] = useState<ChatMessageType[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const autoScrollRef = useRef(true);
  const abortControllerRef = useRef<AbortController | null>(null);
  
  const [showScrollPill, setShowScrollPill] = useState(false);

  const routeSessionId = Array.isArray(params.sessionId) ? params.sessionId[0] : params.sessionId ?? null;
  const activeSessionId = routeSessionId ?? currentSessionId;

  const historyQuery = useQuery({
    queryKey: ["history", activeSessionId],
    queryFn: () => historyService.listHistory(activeSessionId),
    enabled: Boolean(activeSessionId)
  });

  const documentsQuery = useQuery({
    queryKey: ["documents", "selected-context"],
    queryFn: () => documentService.list(),
    staleTime: 60_000
  });

  const sessionsQuery = useQuery({
    queryKey: ["history", "sessions"],
    queryFn: historyService.listSessions
  });

  const selectedDocuments = useMemo(
    () => (documentsQuery.data ?? []).filter((document) => selectedDocumentIds.includes(document.id)),
    [documentsQuery.data, selectedDocumentIds]
  );

  const currentSessionSummary = useMemo(() => {
    return (sessionsQuery.data ?? []).find((s) => s.session_id === activeSessionId);
  }, [sessionsQuery.data, activeSessionId]);

  const displayTitle = useMemo(() => {
    if (!currentSessionSummary) return "New Chat";
    return currentSessionSummary.title
      .replace(/^#{1,6}\s+/g, "")
      .replace(/\*\*/g, "")
      .trim() || "New Chat";
  }, [currentSessionSummary]);

  const historyMessages = useMemo<ChatMessageType[]>(() => {
    return (historyQuery.data ?? [])
      .slice()
      .reverse()
      .flatMap((item) => [
        {
          id: `q-${item.id}`,
          role: "user" as const,
          content: item.question,
          createdAt: item.created_at
        },
        {
          id: `a-${item.id}`,
          role: "assistant" as const,
          content: item.answer.trim() ? item.answer : warningMessage,
          createdAt: item.created_at
        }
      ]);
  }, [historyQuery.data]);

  useEffect(() => {
    if (routeSessionId && routeSessionId !== currentSessionId) {
      setCurrentSession(routeSessionId);
    }
  }, [currentSessionId, routeSessionId, setCurrentSession]);

  useEffect(() => {
    if (isStreaming) return;
    if (!activeSessionId) return;
    if ((historyQuery.data?.length ?? 0) > 0) setMessages(historyMessages);
  }, [activeSessionId, historyMessages, historyQuery.data, isStreaming]);

  const scrollToBottom = (behavior: ScrollBehavior = "smooth") => {
    const container = scrollContainerRef.current;
    if (container) {
      container.scrollTo({
        top: container.scrollHeight,
        behavior
      });
    }
  };

  useEffect(() => {
    if (autoScrollRef.current) {
      scrollToBottom("smooth");
    }
  }, [messages]);

  useEffect(() => {
    if (!isStreaming) {
      setShowScrollPill(false);
      autoScrollRef.current = true;
    }
  }, [isStreaming]);

  function handleScroll() {
    const container = scrollContainerRef.current;
    if (!container) return;
    const isAtBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 40;
    const isScrolledUp = container.scrollTop < (container.scrollHeight - container.clientHeight - 200);
    setShowScrollPill(isScrolledUp);
    if (isAtBottom) {
      autoScrollRef.current = true;
    } else {
      if (isStreaming) {
        autoScrollRef.current = false;
      }
    }
  }

  function handleStop() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsStreaming(false);
    setMessages((current) => {
      const lastMsgIndex = [...current].reverse().findIndex((m) => m.role === "assistant");
      if (lastMsgIndex !== -1) {
        const idx = current.length - 1 - lastMsgIndex;
        const next = [...current];
        next[idx] = {
          ...next[idx],
          content: next[idx].content + "\n\n*(generation stopped)*",
          pending: false
        };
        return next;
      }
      return current;
    });
    toast.info("Generation stopped");
    invalidateHistory(activeSessionId);
  }

  function handleRegenerate() {
    if (isStreaming) return;
    const lastUserIdx = [...messages].reverse().findIndex((m) => m.role === "user");
    if (lastUserIdx !== -1) {
      const idx = messages.length - 1 - lastUserIdx;
      const question = messages[idx].content;
      setMessages((current) => current.slice(0, idx));
      handleSubmit(question);
    }
  }

  function invalidateHistory(sessionId?: string | null) {
    queryClient.invalidateQueries({ queryKey: ["history", "sessions"] });
    if (sessionId) queryClient.invalidateQueries({ queryKey: ["history", sessionId] });
  }

  function appendQuestion(question: string, sessionId: string) {
    const now = new Date().toISOString();
    const assistantId = uid("assistant");
    setMessages((current) => {
      const next = [
        ...current,
        { id: uid("user"), role: "user" as const, content: question, createdAt: now },
        { id: assistantId, role: "assistant" as const, content: "", createdAt: now, pending: true, sources: [] }
      ];
      return next;
    });
    return assistantId;
  }

  const nonStreamingMutation = useMutation({
    mutationFn: chatService.chat,
    onSuccess: (response, variables) => {
      const sessionId = response.session_id ?? variables.session_id ?? null;
      if (sessionId) setCurrentSession(sessionId);
      setMessages((current) =>
        (() => {
          const updated = replacePendingAssistant(current, (message) => ({
            ...message,
            content: response.answer,
            sources: response.sources,
            pending: false
          }));
          if (updated !== current) return updated;
          return [
            ...current,
            {
              id: uid("assistant"),
              role: "assistant" as const,
              content: response.answer,
              createdAt: new Date().toISOString(),
              sources: response.sources,
              pending: false
            }
          ];
        })()
      );
      invalidateHistory(sessionId);
    },
    onError: (error) => {
      setMessages((current) =>
        replacePendingAssistant(current, (message) => ({
          ...message,
          content: warningMessage,
          pending: false,
          sources: []
        }))
      );
      toast.error((error as Error).message);
    }
  });

  async function handleSubmit(question: string) {
    const isNewChat = messages.length === 0;
    const sessionId = activeSessionId ?? startNewChat();
    if (sessionId !== currentSessionId) setCurrentSession(sessionId);
    const assistantId = appendQuestion(question, sessionId);
    const payload = { question, session_id: sessionId };

    if (!streaming) {
      nonStreamingMutation.mutate(payload, {
        onSuccess: (response) => {
          const resolvedId = response.session_id ?? sessionId;
          if (isNewChat && resolvedId) {
            chatService.generateTitle(question)
              .then((res) => historyService.renameSession(resolvedId, res.title))
              .then(() => {
                queryClient.invalidateQueries({ queryKey: ["history", "sessions"] });
              })
              .catch((err) => console.error("Failed to auto-rename session", err));
          }
        }
      });
      return;
    }

    const controller = new AbortController();
    abortControllerRef.current = controller;
    setIsStreaming(true);
    let resolvedSessionId: string | null = sessionId;
    
    await chatService.streamChat(payload, {
      onToken: (token, nextSessionId) => {
        if (nextSessionId) {
          resolvedSessionId = nextSessionId;
          setCurrentSession(nextSessionId);
        }
        setMessages((current) =>
          upsertAssistantMessage(current, assistantId, (message) => ({
            ...message,
            content: `${message.content}${token}`,
            pending: false
          }))
        );
      },
      onSources: (sources: Citation[], nextSessionId) => {
        if (nextSessionId) {
          resolvedSessionId = nextSessionId;
          setCurrentSession(nextSessionId);
        }
        setMessages((current) =>
          upsertAssistantMessage(current, assistantId, (message) => ({
            ...message,
            sources
          }))
        );
      },
      onDone: () => {
        setMessages((current) => {
          const next = upsertAssistantMessage(current, assistantId, (message) => ({
            ...message,
            content: message.content.trim() ? message.content : warningMessage,
            pending: false
          }));
          return next;
        });

        if (isNewChat && resolvedSessionId) {
          chatService.generateTitle(question)
            .then((res) => historyService.renameSession(resolvedSessionId, res.title))
            .then(() => {
              queryClient.invalidateQueries({ queryKey: ["history", "sessions"] });
            })
            .catch((err) => console.error("Failed to auto-rename session", err));
        }

        setIsStreaming(false);
        abortControllerRef.current = null;
        if (resolvedSessionId) setCurrentSession(resolvedSessionId);
        queryClient.invalidateQueries({ queryKey: ["history", "sessions"] });
        if (resolvedSessionId) queryClient.invalidateQueries({ queryKey: ["history", resolvedSessionId] });
      },
      onError: (error) => {
        setIsStreaming(false);
        abortControllerRef.current = null;
        setMessages((current) =>
          upsertAssistantMessage(current, assistantId, (message) => ({
            ...message,
            content: warningMessage,
            pending: false,
            sources: []
          }))
        );
        toast.error(error.message);
      }
    }, controller.signal);
  }

  const busy = isStreaming || nonStreamingMutation.isPending;
  const shouldShowLoading = historyQuery.isLoading && Boolean(activeSessionId) && messages.length === 0;

  const noDocuments = !documentsQuery.isLoading && (!documentsQuery.data || documentsQuery.data.length === 0);
  const noChats = !sessionsQuery.isLoading && (!sessionsQuery.data || sessionsQuery.data.length === 0);

  return (
    <main className="flex h-full min-h-0 flex-1 flex-col overflow-hidden bg-background">
      <header className="sticky top-0 z-40 w-full bg-background/60 backdrop-blur-xl border-b border-white/5 flex items-center justify-between px-6 py-3.5 shrink-0">
        <div className="flex items-center gap-3.5 min-w-0">
          {/* Glowing Icon Badge */}
          <div className="relative flex items-center justify-center w-10 h-10 rounded-xl bg-white/[0.03] border border-white/10 text-primary shadow-glow shrink-0">
            <Bot className="h-5 w-5 text-white" />
          </div>
          
          <div className="flex flex-col min-w-0">
            <h1 className="text-sm md:text-base font-semibold text-white tracking-tight truncate max-w-[240px] md:max-w-[450px]">
              {displayTitle}
            </h1>
            <div className="flex items-center gap-1.5 mt-0.5">
              <span className={`w-1.5 h-1.5 rounded-full ${selectedDocuments.length > 0 ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-500'}`} />
              <span className="text-[10px] md:text-xs text-muted-foreground font-medium">
                {selectedDocuments.length > 0 
                  ? `${selectedDocuments.length} document${selectedDocuments.length > 1 ? 's' : ''} in context`
                  : 'No document context'}
              </span>
            </div>
          </div>
        </div>

        {/* Right side status badges */}
        <div className="flex items-center gap-3 shrink-0">
          {selectedDocuments.length > 0 && (
            <div className="hidden md:flex items-center gap-1.5 rounded-xl bg-white/[0.02] border border-white/5 px-3 py-1.5 text-xs text-white">
              <FileText className="h-3.5 w-3.5 text-primary shrink-0" />
              <span className="truncate max-w-[120px] font-medium">
                {selectedDocuments[0].filename}
              </span>
              {selectedDocuments.length > 1 && (
                <span className="text-[10px] text-muted-foreground font-bold">
                  +{selectedDocuments.length - 1} more
                </span>
              )}
            </div>
          )}
          
          <div className="flex items-center gap-2 rounded-xl bg-white/[0.02] border border-white/5 px-3 py-1.5 text-xs text-muted-foreground select-none font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
            <span>RAG Active</span>
          </div>
        </div>
      </header>

      <div className="relative min-h-0 flex-1 overflow-y-auto scrollbar-thin" ref={scrollContainerRef} onScroll={handleScroll}>
        {shouldShowLoading ? (
          <div className="mx-auto max-w-4xl space-y-4 p-6">
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-24 w-3/4" />
          </div>
        ) : noDocuments ? (
          <div className="flex flex-col items-center justify-center p-8 max-w-lg mx-auto text-center border border-dashed rounded-2xl bg-card border-border mt-16 shadow-soft">
            <div className="rounded-full bg-primary/10 p-4 text-primary mb-4">
              <UploadCloud className="h-8 w-8" />
            </div>
            <h3 className="text-lg font-semibold text-foreground">No documents yet</h3>
            <p className="mt-2 text-sm text-muted-foreground">
              Upload a PDF to get started. Your assistant will read it and answer questions about its content.
            </p>
            <Button className="mt-6 gap-2" onClick={() => router.push("/upload")}>
              <UploadCloud className="h-4 w-4" /> Upload your first document
            </Button>
          </div>
        ) : messages.length === 0 ? (
          <div className="mx-auto max-w-4xl px-6 py-12 flex flex-col space-y-10 w-full">
            {/* Hero Section */}
            <section className="flex flex-col items-center text-center space-y-4">
              <div className="relative w-20 h-20 animate-float flex items-center justify-center rounded-full bg-gradient-to-tr from-primary/10 to-primary/30 border border-primary/20 shadow-soft">
                <BrainCircuit className="h-10 w-10 text-primary" />
                <div className="absolute inset-0 bg-primary/20 blur-2xl -z-10 animate-pulse"></div>
              </div>
              <h2 className="font-display text-2xl md:text-3xl tracking-tight text-white font-bold ai-gradient-text">
                Workspace Assistant
              </h2>
              <p className="text-sm italic text-muted-foreground max-w-xl mx-auto leading-relaxed">
                "Feel free to ask questions to complete your tasks and gain deeper insights from your documents."
              </p>
            </section>

            {/* Active Context Panel */}
            <section className="rounded-2xl border border-white/5 bg-white/[0.02] p-6 backdrop-blur-sm">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <div className={`w-2.5 h-2.5 rounded-full ${selectedDocuments.length ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-500'}`} />
                  <h3 className="text-sm font-semibold text-white">
                    {selectedDocuments.length 
                      ? `Active Context (${selectedDocuments.length} document${selectedDocuments.length > 1 ? 's' : ''})` 
                      : 'No Documents in Context'}
                  </h3>
                </div>
                {selectedDocuments.length > 0 && (
                  <Button 
                    variant="ghost" 
                    size="sm" 
                    onClick={() => useDocumentStore.getState().clearSelectedDocuments()}
                    className="text-xs text-muted-foreground hover:text-white"
                  >
                    Clear All
                  </Button>
                )}
              </div>

              {selectedDocuments.length ? (
                <div className="space-y-6">
                  {/* Selected Documents Badges */}
                  <div className="flex flex-wrap gap-2">
                    {selectedDocuments.map((doc) => (
                      <div 
                        key={doc.id} 
                        className="flex items-center gap-2 rounded-xl bg-white/5 border border-white/5 pl-3 pr-2 py-1.5 text-xs text-white"
                      >
                        <FileText className="h-3.5 w-3.5 text-primary shrink-0" />
                        <span className="truncate max-w-[180px]" title={doc.filename}>{doc.filename}</span>
                        <button 
                          onClick={() => toggleDocument(doc.id)}
                          className="rounded-full p-0.5 hover:bg-white/10 text-muted-foreground hover:text-white transition-colors"
                          title="Remove from context"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    ))}
                  </div>

                  {/* Suggestion Starter Prompts */}
                  <div className="space-y-3">
                    <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Suggested Actions</p>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {[
                        {
                          title: "Executive Summary",
                          desc: "Draft a comprehensive summary of the main points and findings.",
                          prompt: "Provide a detailed executive summary of the selected documents.",
                          icon: FileText
                        },
                        {
                          title: "Extract Key Metrics",
                          desc: "Identify and list all quantitative data, tables, and statistics.",
                          prompt: "Extract all key metrics, statistics, tables, and numerical data from the documents.",
                          icon: Table
                        },
                        {
                          title: "Core Takeaways",
                          desc: "Highlight the top 5 key takeaways and conclusions.",
                          prompt: "What are the top 5 key takeaways and main conclusions from these files?",
                          icon: Lightbulb
                        },
                        {
                          title: "Critical Concepts",
                          desc: "Explain the main terminology, methodologies, or theories.",
                          prompt: "Explain the main concepts, terminology, and methodologies discussed in the documents.",
                          icon: BookOpen
                        }
                      ].map((action) => {
                        const Icon = action.icon;
                        return (
                          <div
                            key={action.title}
                            onClick={() => {
                              setComposerValue(action.prompt);
                              handleSubmit(action.prompt);
                            }}
                            className="glass-card p-4 rounded-xl cursor-pointer group flex items-start gap-3 border border-white/5 bg-white/[0.01]"
                          >
                            <div className="rounded-lg bg-white/5 p-2 text-primary group-hover:bg-primary/20 transition-colors">
                              <Icon className="h-4 w-4" />
                            </div>
                            <div className="min-w-0">
                              <h4 className="text-sm font-semibold text-white group-hover:text-primary transition-colors flex items-center gap-1">
                                {action.title}
                                <ArrowRight className="h-3 w-3 opacity-0 -translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all" />
                              </h4>
                              <p className="text-xs text-muted-foreground mt-0.5 line-clamp-1">
                                {action.desc}
                              </p>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center py-6 text-center">
                  <AlertCircle className="h-8 w-8 text-muted-foreground/60 mb-2" />
                  <p className="text-xs text-muted-foreground max-w-xs">
                    Select documents from the list below to enable context-aware AI chat and start analyzing.
                  </p>
                </div>
              )}
            </section>

            {/* Document Selection Grid */}
            <section className="space-y-4">
              <div className="flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                    Select Documents to Chat With ({(documentsQuery.data ?? []).length})
                  </h3>
                  <Button 
                    variant="outline" 
                    size="sm" 
                    onClick={() => router.push("/upload")}
                    className="h-8 text-xs border-white/10 hover:bg-white/5 gap-1.5"
                  >
                    <Plus className="h-3.5 w-3.5" /> Upload New
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground max-w-2xl leading-relaxed">
                  Add documents to your session context. Your questions will be answered using semantic search across the selected files.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {(documentsQuery.data ?? []).map((doc) => {
                  const isSelected = selectedDocumentIds.includes(doc.id);
                  return (
                    <div
                      key={doc.id}
                      onClick={() => toggleDocument(doc.id)}
                      className={`glass-card p-4 rounded-xl cursor-pointer flex items-center justify-between border transition-all ${
                        isSelected 
                          ? 'border-primary bg-primary/5 hover:bg-primary/10 shadow-glow' 
                          : 'border-white/5 bg-white/[0.01] hover:bg-white/[0.04]'
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div className={`p-2 rounded-lg ${isSelected ? 'bg-primary/20 text-primary' : 'bg-white/5 text-muted-foreground'}`}>
                          <FileText className="h-4 w-4" />
                        </div>
                        <div className="min-w-0">
                          <p className="text-sm font-medium text-white truncate" title={doc.filename}>
                            {doc.filename}
                          </p>
                          <p className="text-[10px] text-muted-foreground mt-0.5">
                            {doc.pages ? `${doc.pages} pages` : 'Unknown pages'} · {doc.chunk_count} chunks
                          </p>
                        </div>
                      </div>
                      <div className={`rounded-full p-1 border transition-colors ${
                        isSelected 
                          ? 'border-primary bg-primary text-white' 
                          : 'border-white/20 bg-transparent'
                      }`}>
                        {isSelected ? (
                          <CheckCircle2 className="h-3 w-3" />
                        ) : (
                          <div className="h-3 w-3" />
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>
        ) : (
          <div className="chat-messages">
            <AnimatePresence initial={false}>
              {messages.map((message, index) => (
                <motion.div key={message.id} className="message-row" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
                  <ChatMessage 
                    message={message} 
                    isLast={index === messages.length - 1} 
                    onRegenerate={handleRegenerate}
                  />
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        )}
        <div ref={bottomRef} />

        {/* Floating Scroll to Bottom */}
        <AnimatePresence>
          {showScrollPill && (
            <motion.button
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              onClick={() => {
                autoScrollRef.current = true;
                scrollToBottom("smooth");
              }}
              className="fixed bottom-32 right-12 w-10 h-10 rounded-full glass-panel flex items-center justify-center text-primary shadow-lg hover:scale-110 transition-all z-50 border border-white/10"
              title="Scroll to bottom"
            >
              <ArrowDown className="h-5 w-5" />
            </motion.button>
          )}
        </AnimatePresence>
      </div>

      {/* Footer Area with Composer & Stop Button */}
      <div className="relative border-t bg-background/95 p-3 backdrop-blur md:p-4">
        {isStreaming && (
          <div className="absolute -top-12 left-1/2 -translate-x-1/2 z-10">
            <Button
              variant="outline"
              size="sm"
              onClick={handleStop}
              className="flex items-center gap-2 bg-background border shadow-sm border-red-500/30 hover:bg-red-500/10 text-red-400 rounded-full"
            >
              <Square className="h-3 w-3 fill-red-400" />
              Stop generating
            </Button>
          </div>
        )}
        <ChatComposer disabled={busy} onSubmit={handleSubmit} />
      </div>
    </main>
  );
}
