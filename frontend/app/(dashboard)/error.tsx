"use client";

import { AlertTriangle } from "lucide-react";

import { Button } from "@/components/ui/button";

export default function DashboardError({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <main className="flex h-full items-center justify-center p-6">
      <div className="max-w-md rounded-md border bg-card p-6 text-center shadow-soft">
        <AlertTriangle className="mx-auto mb-4 h-8 w-8 text-destructive" aria-hidden="true" />
        <h1 className="text-lg font-semibold">This view could not load</h1>
        <p className="mt-2 text-sm text-muted-foreground">{error.message}</p>
        <Button className="mt-5" onClick={reset}>
          Retry
        </Button>
      </div>
    </main>
  );
}
