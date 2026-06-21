"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Bot, FileText, LogOut, Menu, MessageSquarePlus, Pencil, Pin, Search, Settings, Upload, X, ChevronLeft, ChevronRight, User } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useMemo, useState, useEffect } from "react";
import { FixedSizeList, type ListChildComponentProps } from "react-window";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useKeyboardShortcuts } from "@/hooks/use-keyboard-shortcuts";
import { cn, clampText } from "@/lib/utils";
import { historyService } from "@/services/history-service";
import { useAuthStore } from "@/store/auth-store";
import { useChatStore } from "@/store/chat-store";
import { useThemeStore } from "@/store/theme-store";
import type { ChatSessionSummary } from "@/types/history";

const navItems = [
  { href: "/chat", label: "Chat", icon: Bot },
  { href: "/upload", label: "Upload", icon: Upload }
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isCollapsed, setIsCollapsed] = useState(() => {
    if (typeof window === "undefined") return false;
    return localStorage.getItem("sidebar_collapsed") === "true";
  });

  useKeyboardShortcuts();

  useEffect(() => {
    function handleToggle() {
      setIsCollapsed((prev) => {
        const next = !prev;
        localStorage.setItem("sidebar_collapsed", String(next));
        return next;
      });
    }
    window.addEventListener("toggle-sidebar", handleToggle);
    return () => window.removeEventListener("toggle-sidebar", handleToggle);
  }, []);

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      {/* Desktop Sidebar container */}
      <aside 
        className={cn(
          "sidebar-panel hidden shrink-0 lg:block transition-[width] duration-300 ease-[var(--ease-out)] relative",
          isCollapsed ? "lg:w-[93.6px]" : "lg:w-[293.4px]"
        )}
      >
        <Sidebar isCollapsed={isCollapsed} onToggleCollapse={() => {
          setIsCollapsed((prev) => {
            const next = !prev;
            localStorage.setItem("sidebar_collapsed", String(next));
            return next;
          });
        }} />
      </aside>

      {/* Mobile Drawer Overlay */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-[9999] lg:hidden">
            <button 
              className="absolute inset-0 bg-background/80 backdrop-blur-sm" 
              aria-label="Close navigation" 
              onClick={() => setMobileOpen(false)} 
            />
            <motion.aside 
              initial={{ x: -293.4 }} 
              animate={{ x: 0 }} 
              exit={{ x: -293.4 }} 
              className="sidebar-panel relative z-50 h-full w-[293.4px] overflow-hidden"
            >
              <Sidebar onNavigate={() => setMobileOpen(false)} />
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      <div className="flex min-w-0 flex-1 flex-col h-full overflow-hidden">
        <header className="flex h-14 items-center justify-between border-b bg-background/92 px-3 backdrop-blur lg:hidden">
          <Button variant="ghost" size="icon" onClick={() => setMobileOpen(true)} aria-label="Open navigation">
            <Menu className="h-5 w-5" aria-hidden="true" />
          </Button>
          <div className="flex items-center gap-2 text-sm font-semibold">
            <Bot className="h-4 w-4 text-primary" aria-hidden="true" />
            RAG MIND
          </div>
          <div className="h-9 w-9" aria-hidden="true" />
        </header>
        {children}
      </div>
    </div>
  );
}

const THEME_OPTIONS = [
  { value: "light" as const, label: "Light" },
  { value: "dark" as const, label: "Dark" },
  { value: "system" as const, label: "Auto" }
];

function Sidebar({ 
  onNavigate, 
  isCollapsed = false, 
  onToggleCollapse 
}: { 
  onNavigate?: () => void; 
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}) {
  const { mode: themeMode, setMode: setThemeMode } = useThemeStore();
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const logout = useAuthStore((state) => state.logout);
  const user = useAuthStore((state) => state.user);
  const currentSessionId = useChatStore((state) => state.currentSessionId);
  const setCurrentSession = useChatStore((state) => state.setCurrentSession);
  const startNewChat = useChatStore((state) => state.startNewChat);

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [deletingSessionId, setDeletingSessionId] = useState<string | null>(null);
  const [pinnedSessionIds, setPinnedSessionIds] = useState<string[]>(() => {
    if (typeof window === "undefined") return [];
    try {
      return JSON.parse(localStorage.getItem("pinned_sessions") || "[]");
    } catch {
      return [];
    }
  });

  // Debounced search effect
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(search);
    }, 200);
    return () => clearTimeout(handler);
  }, [search]);

  const sessionsQuery = useQuery({
    queryKey: ["history", "sessions"],
    queryFn: historyService.listSessions
  });

  const renameMutation = useMutation({
    mutationFn: ({ sessionId, title }: { sessionId: string; title: string }) => historyService.renameSession(sessionId, title),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["history", "sessions"] });
      toast.success("Chat renamed");
    },
    onError: (error) => toast.error((error as Error).message)
  });

  const deleteMutation = useMutation({
    mutationFn: historyService.deleteSession,
    onSuccess: (_, sessionId) => {
      if (currentSessionId === sessionId) {
        const nextSessionId = startNewChat();
        router.push(`/chat/${encodeURIComponent(nextSessionId)}`);
      }
      queryClient.invalidateQueries({ queryKey: ["history", "sessions"] });
      toast.success("Chat deleted");
    },
    onError: (error) => toast.error((error as Error).message)
  });

  const filteredSessions = useMemo(() => {
    const value = debouncedSearch.trim().toLowerCase();
    if (!value) return sessionsQuery.data ?? [];
    return (sessionsQuery.data ?? []).filter((session) => `${session.title} ${session.preview ?? ""}`.toLowerCase().includes(value));
  }, [debouncedSearch, sessionsQuery.data]);

  const pinnedSessions = useMemo(() => {
    return filteredSessions.filter((s) => pinnedSessionIds.includes(s.session_id));
  }, [filteredSessions, pinnedSessionIds]);

  const recentSessions = useMemo(() => {
    return filteredSessions.filter((s) => !pinnedSessionIds.includes(s.session_id));
  }, [filteredSessions, pinnedSessionIds]);

  function openSession(sessionId: string) {
    setCurrentSession(sessionId);
    router.push(`/chat/${encodeURIComponent(sessionId)}`);
    onNavigate?.();
  }

  function startRename(session: ChatSessionSummary) {
    setEditingSessionId(session.session_id);
    setEditTitle(session.title);
  }

  function handleRenameSubmit(sessionId: string) {
    if (editTitle.trim()) {
      renameMutation.mutate({ sessionId, title: editTitle.trim() });
    }
    setEditingSessionId(null);
  }

  function togglePin(sessionId: string) {
    setPinnedSessionIds((current) => {
      const next = current.includes(sessionId)
        ? current.filter((id) => id !== sessionId)
        : [...current, sessionId];
      localStorage.setItem("pinned_sessions", JSON.stringify(next));
      return next;
    });
  }

  return (
    <div className="relative flex h-full w-full flex-col select-none py-4 overflow-hidden">
      <div className="sidebar-overlay" aria-hidden="true" />

      <div className="relative z-10 flex h-full w-full flex-col flex-1 min-h-0">
        {/* Header Area */}
        <div className="flex flex-col px-4 pt-2 pb-1">
          <div className="flex items-center justify-between w-full">
            {!isCollapsed && (
              <div className="flex flex-col">
                <Link href="/chat" onClick={onNavigate} className="sidebar-signature">
                  Rag Mind
                </Link>
              </div>
            )}
            {isCollapsed && (
              <div className="mx-auto">
                <Bot className="h-6 w-6 text-primary animate-pulse" aria-hidden="true" />
              </div>
            )}
            <div className="flex items-center gap-1">
              {onToggleCollapse && (
                <Button 
                  variant="ghost" 
                  size="icon" 
                  onClick={onToggleCollapse} 
                  aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
                  className="hidden lg:flex hover:bg-white/5"
                >
                  {isCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
                </Button>
              )}
              <Button className="lg:hidden hover:bg-white/5" variant="ghost" size="icon" onClick={onNavigate} aria-label="Close navigation">
                <X className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </div>

        {/* Main Navigation links */}
        <div className="px-3">
          {!isCollapsed && <p className="sidebar-section-label">Main</p>}
          <nav className="space-y-1.5" aria-label="Primary">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = pathname.startsWith(item.href);
              const isChatLink = item.href === "/chat";

              const handleClick = (e: React.MouseEvent) => {
                if (isChatLink) {
                  e.preventDefault();
                  const sessionId = startNewChat();
                  router.push(`/chat/${encodeURIComponent(sessionId)}`);
                }
                onNavigate?.();
              };

              return (
                <Link
                  key={item.href}
                  href={isChatLink ? "#" : item.href}
                  onClick={handleClick}
                  title={item.label}
                  className={cn(
                    "sidebar-link group transition-all duration-300",
                    isCollapsed ? "justify-center px-0" : "justify-start",
                    active ? "sidebar-link-active" : ""
                  )}
                >
                  <span className={cn("flex items-center", isCollapsed ? "gap-0" : "gap-3")}>
                    <Icon className="h-[16.2px] w-[16.2px] shrink-0" aria-hidden="true" />
                    {!isCollapsed && <span className="truncate text-[1.02rem] font-medium">{item.label}</span>}
                  </span>
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Search Field */}
        {!isCollapsed && (
          <div className="mt-5 px-3">
            <div className="relative group">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground/50 transition-colors group-focus-within:text-white" aria-hidden="true" />
              <Input 
                id="chat-search" 
                className="pl-10 pr-4 h-10 w-full rounded-xl border border-white/5 bg-white/[0.03] text-sm text-white placeholder:text-muted-foreground/40 transition-all hover:bg-white/[0.05] hover:border-white/15 focus:bg-white/[0.07] focus:border-white/20 focus-visible:ring-0 focus-visible:ring-offset-0 focus-visible:outline-none" 
                placeholder="Search chats..." 
                value={search} 
                onChange={(event) => setSearch(event.target.value)} 
                aria-label="Search chats" 
              />
            </div>
          </div>
        )}

        {/* History section */}
        {!isCollapsed && (
          <div className="mt-4 flex-1 overflow-hidden px-3 flex flex-col min-h-0">
            <div className="flex-1 overflow-y-auto scrollbar-thin pr-1 space-y-4">
              {sessionsQuery.isLoading ? (
                <div className="space-y-2">
                  {Array.from({ length: 6 }).map((_, index) => (
                    <Skeleton key={index} className="h-[52.2px] w-full" />
                  ))}
                </div>
              ) : filteredSessions.length ? (
                <>
                  {/* Pinned section */}
                  {pinnedSessions.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider px-1">Pinned</p>
                      <div className="space-y-2">
                        {pinnedSessions.map((session) => (
                          <HistoryItem 
                            key={session.session_id} 
                            session={session} 
                            currentSessionId={currentSessionId}
                            editingSessionId={editingSessionId}
                            editTitle={editTitle}
                            setEditTitle={setEditTitle}
                            deletingSessionId={deletingSessionId}
                            setDeletingSessionId={setDeletingSessionId}
                            pinnedSessionIds={pinnedSessionIds}
                            togglePin={togglePin}
                            startRename={startRename}
                            handleRenameSubmit={handleRenameSubmit}
                            openSession={openSession}
                            deleteMutation={deleteMutation}
                          />
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Recent section */}
                  <div className="space-y-2">
                    {pinnedSessions.length > 0 && (
                      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider px-1 pt-2">Recent</p>
                    )}
                    <div className="space-y-2">
                      {recentSessions.map((session) => (
                        <HistoryItem 
                          key={session.session_id} 
                          session={session} 
                          currentSessionId={currentSessionId}
                          editingSessionId={editingSessionId}
                          editTitle={editTitle}
                          setEditTitle={setEditTitle}
                          deletingSessionId={deletingSessionId}
                          setDeletingSessionId={setDeletingSessionId}
                          pinnedSessionIds={pinnedSessionIds}
                          togglePin={togglePin}
                          startRename={startRename}
                          handleRenameSubmit={handleRenameSubmit}
                          openSession={openSession}
                          deleteMutation={deleteMutation}
                        />
                      ))}
                    </div>
                  </div>
                </>
              ) : (
                <p className="rounded-md border border-dashed border-white/10 p-4 text-sm text-muted-foreground bg-white/2">No saved chats yet.</p>
              )}
            </div>
          </div>
        )}

        {/* User & Theme Footer Area */}
        <div className="border-t border-white/5 pt-4 px-3 pb-3 mt-auto space-y-3">
          <div className={cn("flex items-center gap-3 rounded-xl bg-white/5 border border-white/5 p-3", isCollapsed && "justify-center px-0 bg-transparent border-none")}>
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white/5 border border-white/10 text-white select-none">
              <User className="h-4.5 w-4.5 text-white/90" aria-hidden="true" />
            </div>
            {!isCollapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{user?.username ?? "User"}</p>
                <p className="truncate text-xs text-muted-foreground/60">{user?.email}</p>
              </div>
            )}
          </div>

          <div className={cn("flex w-full gap-2", isCollapsed ? "flex-col items-center" : "items-center")}>
            <Button 
              className={cn("flex-1 justify-start gap-2 hover:bg-white/5 text-muted-foreground hover:text-foreground", isCollapsed && "justify-center px-0 h-10 w-10 p-0")} 
              variant="ghost" 
              title="Logout"
              onClick={logout}
            >
              <LogOut className="h-4 w-4 shrink-0" aria-hidden="true" />
              {!isCollapsed && "Logout"}
            </Button>
            <Link href="/documents" onClick={onNavigate} title="Docs" className="shrink-0">
              <Button 
                variant="ghost" 
                size="icon" 
                className={cn(
                  "h-10 w-10 text-muted-foreground hover:text-foreground hover:bg-white/5 rounded-xl border border-transparent",
                  pathname.startsWith("/documents") && "text-foreground bg-white/5 border-white/5"
                )}
                aria-label="Docs"
              >
                <FileText className="h-4 w-4 shrink-0" aria-hidden="true" />
              </Button>
            </Link>
            <Link href="/settings" onClick={onNavigate} title="Settings" className="shrink-0">
              <Button 
                variant="ghost" 
                size="icon" 
                className={cn(
                  "h-10 w-10 text-muted-foreground hover:text-foreground hover:bg-white/5 rounded-xl border border-transparent",
                  pathname.startsWith("/settings") && "text-foreground bg-white/5 border-white/5"
                )}
                aria-label="Settings"
              >
                <Settings className="h-4 w-4 shrink-0" aria-hidden="true" />
              </Button>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function HistoryItem({
  session,
  currentSessionId,
  editingSessionId,
  editTitle,
  setEditTitle,
  deletingSessionId,
  setDeletingSessionId,
  pinnedSessionIds,
  togglePin,
  startRename,
  handleRenameSubmit,
  openSession,
  deleteMutation
}: {
  session: ChatSessionSummary;
  currentSessionId: string | null;
  editingSessionId: string | null;
  editTitle: string;
  setEditTitle: (val: string) => void;
  deletingSessionId: string | null;
  setDeletingSessionId: (val: string | null) => void;
  pinnedSessionIds: string[];
  togglePin: (id: string) => void;
  startRename: (s: ChatSessionSummary) => void;
  handleRenameSubmit: (id: string) => void;
  openSession: (id: string) => void;
  deleteMutation: any;
}) {
  const active = session.session_id === currentSessionId;
  const isEditing = editingSessionId === session.session_id;
  const isDeleting = deletingSessionId === session.session_id;
  const isPinned = pinnedSessionIds.includes(session.session_id);

  const displayTitle = session.title
    .replace(/^#{1,6}\s+/g, "")
    .replace(/\*\*/g, "")
    .trim() || "New conversation";

  return (
    <div className="relative group">
      <div
        className={cn(
          "flex h-[52.2px] items-center gap-2 rounded-xl border px-3 transition-all duration-150 ease-[var(--ease-out)]",
          active ? "border-primary/30 bg-white/5 shadow-sm" : "bg-transparent hover:bg-white/5 border-transparent"
        )}
      >
        {isEditing ? (
          <input
            autoFocus
            className="flex-1 bg-transparent text-sm focus:outline-none border-b border-primary py-0.5 text-foreground"
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleRenameSubmit(session.session_id);
              if (e.key === "Escape") setEditTitle(session.title);
            }}
            onBlur={() => handleRenameSubmit(session.session_id)}
          />
        ) : isDeleting ? (
          <div className="flex flex-1 items-center justify-between px-1 text-xs">
            <span className="text-destructive font-medium">Delete chat?</span>
            <div className="flex gap-2">
              <button 
                onClick={() => {
                  deleteMutation.mutate(session.session_id);
                  setDeletingSessionId(null);
                }} 
                className="text-destructive font-semibold hover:underline"
              >
                Yes
              </button>
              <button 
                onClick={() => setDeletingSessionId(null)} 
                className="text-muted-foreground hover:text-foreground"
              >
                No
              </button>
            </div>
          </div>
        ) : (
          <>
            <button
              className="min-w-0 flex-1 text-left"
              onClick={() => openSession(session.session_id)}
              onDoubleClick={() => startRename(session)}
            >
              <p className="truncate text-sm font-medium">{displayTitle}</p>
              <p className="truncate text-xs text-muted-foreground">{clampText(session.preview ?? `${session.message_count} messages`, 80)}</p>
            </button>
            <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition-opacity">
              <Button 
                variant="ghost" 
                size="icon" 
                className="h-7 w-7" 
                onClick={() => togglePin(session.session_id)} 
                title={isPinned ? "Unpin chat" : "Pin chat"}
              >
                <Pin className={cn("h-3.5 w-3.5", isPinned ? "text-primary fill-primary" : "text-muted-foreground")} />
              </Button>
              <Button 
                variant="ghost" 
                size="icon" 
                className="h-7 w-7" 
                onClick={() => startRename(session)} 
                title="Rename chat"
              >
                <Pencil className="h-3.5 w-3.5 text-muted-foreground" />
              </Button>
              <Button 
                variant="ghost" 
                size="icon" 
                className="h-7 w-7" 
                onClick={() => setDeletingSessionId(session.session_id)} 
                title="Delete chat"
              >
                <X className="h-3.5 w-3.5 text-muted-foreground" />
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
