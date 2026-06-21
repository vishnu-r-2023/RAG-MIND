import { SettingsPanel } from "@/components/settings/settings-panel";

export default function SettingsPage() {
  return (
    <main className="scrollbar-thin h-full overflow-y-auto p-4 md:p-8">
      <div className="mx-auto max-w-5xl">
        <div className="mb-6">
          <h1 className="text-xl font-semibold">Settings</h1>
          <p className="mt-1 text-sm text-muted-foreground">Tune model behavior and interface preferences.</p>
        </div>
        <SettingsPanel />
      </div>
    </main>
  );
}
