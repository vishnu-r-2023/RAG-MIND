"use client";

import { RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { useSettingsStore } from "@/store/settings-store";
import { useThemeStore } from "@/store/theme-store";
import { cn } from "@/lib/utils";

const MODELS_BY_PROVIDER = {
  ollama: ["nemotron-3-super:cloud", "llama3", "mistral", "phi3"],
  openai: ["gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"],
  mock: ["mock-model"]
};

export function SettingsPanel() {
  const settings = useSettingsStore();
  const updateSettings = useSettingsStore((state) => state.updateSettings);
  const setTheme = useThemeStore((state) => state.setMode);

  const [connStatus, setConnStatus] = useState<"connected" | "reconnecting" | "failed">("connected");

  // Run connection check whenever provider or model changes
  useEffect(() => {
    let active = true;
    async function checkConn() {
      setConnStatus("reconnecting");
      try {
        // Send a quick probe to local health check or standard endpoint
        const resp = await fetch("/").catch(() => fetch("/api/health"));
        if (!active) return;
        if (resp.ok) {
          setConnStatus("connected");
        } else {
          setConnStatus("failed");
        }
      } catch {
        if (active) setConnStatus("failed");
      }
    }
    checkConn();
    return () => {
      active = false;
    };
  }, [settings.provider, settings.model]);

  function handleReset() {
    updateSettings({
      provider: "ollama",
      model: "nemotron-3-super:cloud",
      temperature: 0.2,
      maxRetrievedChunks: 8,
      chunksSentToLlm: 3,
      theme: "system",
      streaming: true
    });
    setTheme("system");
    toast.success("Settings reset to defaults");
  }

  const currentModels = MODELS_BY_PROVIDER[settings.provider] || [];

  return (
    <div className="max-w-3xl space-y-6 rounded-2xl border border-border bg-card p-6 shadow-soft select-none">
      <div className="flex items-center justify-between pb-3 border-b border-border">
        <h1 className="text-xl font-bold text-foreground">Settings</h1>
        <Button variant="ghost" size="sm" onClick={handleReset} className="text-muted-foreground hover:text-foreground">
          <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
          Reset Defaults
        </Button>
      </div>

      {/* SECTION: Appearance */}
      <div className="space-y-4">
        <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Appearance</h3>
        <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-center">
          <div>
            <Label className="text-sm font-medium text-foreground">Theme</Label>
            <p className="text-xs text-muted-foreground mt-0.5">Choose the interface color mode.</p>
          </div>
          <div className="flex rounded-lg border border-border p-1 bg-background max-w-xs">
            {(["light", "dark", "system"] as const).map((mode) => {
              const active = settings.theme === mode;
              return (
                <button
                  key={mode}
                  type="button"
                  onClick={() => {
                    updateSettings({ theme: mode });
                    setTheme(mode);
                  }}
                  className={cn(
                    "flex-1 px-3 py-1.5 text-xs font-medium rounded-md capitalize transition-all",
                    active ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {mode}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <div className="h-[1px] bg-border" />

      {/* SECTION: AI Configuration */}
      <div className="space-y-5">
        <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">AI Configuration</h3>

        {/* Provider */}
        <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-center">
          <div>
            <Label className="text-sm font-medium text-foreground">LLM Provider</Label>
            <p className="text-xs text-muted-foreground mt-0.5">Select your preferred inference provider.</p>
          </div>
          <select
            value={settings.provider}
            onChange={(e) => {
              const nextProvider = e.target.value as "ollama" | "openai" | "mock";
              const nextDefaultModel = MODELS_BY_PROVIDER[nextProvider][0];
              updateSettings({ provider: nextProvider, model: nextDefaultModel });
            }}
            className="flex h-10 w-full max-w-xs rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground focus-ring"
          >
            <option value="ollama">Ollama</option>
            <option value="openai">OpenAI</option>
            <option value="mock">Mock</option>
          </select>
        </div>

        {/* Model */}
        <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-start">
          <div>
            <Label className="text-sm font-medium text-foreground">Model</Label>
            <p className="text-xs text-muted-foreground mt-0.5">Choose the specific model to run queries against.</p>
          </div>
          <div className="space-y-2">
            <select
              value={settings.model}
              onChange={(e) => updateSettings({ model: e.target.value })}
              className="flex h-10 w-full max-w-xs rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground focus-ring"
            >
              {currentModels.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
            <div className="flex items-center gap-1.5 text-xs">
              {connStatus === "reconnecting" && (
                <span className="text-amber-400 animate-pulse font-medium">Reconnecting...</span>
              )}
              {connStatus === "connected" && (
                <span className="text-emerald-400 font-medium">Connected ✓</span>
              )}
              {connStatus === "failed" && (
                <span className="text-rose-400 font-medium">Connection failed ❌</span>
              )}
            </div>
          </div>
        </div>

        {/* Temperature */}
        <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-center">
          <div>
            <Label className="text-sm font-medium text-foreground">Temperature</Label>
            <p className="text-xs text-muted-foreground mt-0.5">Lower values make responses more deterministic.</p>
          </div>
          <div className="flex items-center gap-4 max-w-xs w-full">
            <input
              type="range"
              min={0}
              max={2}
              step={0.1}
              value={settings.temperature}
              onChange={(e) => updateSettings({ temperature: Number(e.target.value) })}
              className="flex-1 accent-primary h-1 bg-border rounded-lg appearance-none cursor-pointer"
            />
            <span className="text-sm font-mono font-medium text-foreground w-8 text-right">
              {settings.temperature.toFixed(1)}
            </span>
          </div>
        </div>

        {/* Streaming */}
        <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-center">
          <div>
            <Label className="text-sm font-medium text-foreground">Streaming</Label>
            <p className="text-xs text-muted-foreground mt-0.5">Tokens render live on arrival.</p>
          </div>
          <div className="flex items-center gap-2">
            <Switch
              checked={settings.streaming}
              onCheckedChange={(checked) => updateSettings({ streaming: checked })}
              aria-label="Toggle streaming"
            />
            <span className="text-xs font-semibold text-muted-foreground select-none">
              {settings.streaming ? "On" : "Off"}
            </span>
          </div>
        </div>
      </div>

      <div className="h-[1px] bg-border" />

      {/* SECTION: Retrieval */}
      <div className="space-y-5">
        <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Retrieval</h3>

        {/* Chunks returned */}
        <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-center">
          <div>
            <Label className="text-sm font-medium text-foreground">Chunks returned</Label>
            <p className="text-xs text-muted-foreground mt-0.5">Max context blocks pulled from the vector store.</p>
          </div>
          <div className="flex items-center gap-4 max-w-xs w-full">
            <input
              type="range"
              min={1}
              max={20}
              step={1}
              value={settings.maxRetrievedChunks}
              onChange={(e) => updateSettings({ maxRetrievedChunks: Number(e.target.value) })}
              className="flex-1 accent-primary h-1 bg-border rounded-lg appearance-none cursor-pointer"
            />
            <span className="text-sm font-mono font-medium text-foreground w-8 text-right">
              {settings.maxRetrievedChunks}
            </span>
          </div>
        </div>

        {/* Chunks sent to LLM */}
        <div className="grid gap-4 md:grid-cols-[240px_1fr] md:items-center">
          <div>
            <Label className="text-sm font-medium text-foreground">Chunks sent to LLM</Label>
            <p className="text-xs text-muted-foreground mt-0.5">Top-k context blocks passed to model generation.</p>
          </div>
          <div className="flex items-center gap-4 max-w-xs w-full">
            <input
              type="range"
              min={1}
              max={10}
              step={1}
              value={settings.chunksSentToLlm ?? 3}
              onChange={(e) => updateSettings({ chunksSentToLlm: Number(e.target.value) })}
              className="flex-1 accent-primary h-1 bg-border rounded-lg appearance-none cursor-pointer"
            />
            <span className="text-sm font-mono font-medium text-foreground w-8 text-right">
              {settings.chunksSentToLlm ?? 3}
            </span>
          </div>
        </div>
      </div>

      <div className="h-[1px] bg-border" />

      {/* SECTION: Keyboard Shortcuts */}
      <div className="space-y-4">
        <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Keyboard Shortcuts</h3>
        <div className="border border-border rounded-xl bg-card/30 overflow-hidden text-xs">
          <div className="grid grid-cols-2 border-b border-border bg-muted/30 px-4 py-2 font-semibold text-muted-foreground">
            <span>Shortcut</span>
            <span>Action</span>
          </div>
          <div className="divide-y divide-border">
            <div className="grid grid-cols-2 px-4 py-2.5">
              <span className="font-mono text-muted-foreground">Enter</span>
              <span className="text-foreground">Send message</span>
            </div>
            <div className="grid grid-cols-2 px-4 py-2.5">
              <span className="font-mono text-muted-foreground">Shift + Enter</span>
              <span className="text-foreground">Insert newline in message input</span>
            </div>
            <div className="grid grid-cols-2 px-4 py-2.5">
              <span className="font-mono text-muted-foreground">Ctrl + Shift + N</span>
              <span className="text-foreground">New Chat</span>
            </div>
            <div className="grid grid-cols-2 px-4 py-2.5">
              <span className="font-mono text-muted-foreground">Ctrl + K</span>
              <span className="text-foreground">Open global search</span>
            </div>
            <div className="grid grid-cols-2 px-4 py-2.5">
              <span className="font-mono text-muted-foreground">Ctrl + B</span>
              <span className="text-foreground">Toggle sidebar</span>
            </div>
            <div className="grid grid-cols-2 px-4 py-2.5">
              <span className="font-mono text-muted-foreground">Escape</span>
              <span className="text-foreground">Close modal / popover / search</span>
            </div>
            <div className="grid grid-cols-2 px-4 py-2.5">
              <span className="font-mono text-muted-foreground">↑</span>
              <span className="text-foreground">Recall last sent message (in input)</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
