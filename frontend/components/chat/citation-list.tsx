"use client";

import { ChevronDown } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { Citation } from "@/types/chat";

function getFileIcon(filename: string) {
  const ext = filename.split(".").pop()?.toLowerCase();
  if (ext === "pdf") return "📄";
  if (ext === "docx" || ext === "doc") return "📝";
  if (ext === "txt") return "📃";
  return "📄";
}

export function CitationList({ citations }: { citations?: Citation[] }) {
  const [open, setOpen] = useState(false);
  const [expandedIndices, setExpandedIndices] = useState<Record<number, boolean>>({});

  if (!citations || citations.length === 0) return null;

  function toggleExcerpt(index: number) {
    setExpandedIndices((prev) => ({
      ...prev,
      [index]: !prev[index]
    }));
  }

  return (
    <div className="citation-block">
      <div className="citation-divider" />
      <button
        type="button"
        className="citation-toggle"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >
        <span>Sources ({citations.length})</span>
        <ChevronDown className={cn("h-3.5 w-3.5 transition-transform duration-200", open && "rotate-180")} />
      </button>

      {open && (
        <div className="citation-list">
          {citations.map((citation, index) => {
            const isExcerptOpen = expandedIndices[index];
            const fileIcon = getFileIcon(citation.filename);

            return (
              <div key={index} className="flex flex-col gap-1">
                <button
                  type="button"
                  className="source-item w-full text-left"
                  onClick={() => toggleExcerpt(index)}
                >
                  <span className="flex items-center gap-1.5 select-none">{fileIcon}</span>
                  <span className="truncate font-medium">{citation.filename}</span>
                  {citation.page ? (
                    <span className="page">Page {citation.page}</span>
                  ) : null}
                </button>

                {isExcerptOpen && citation.text && (
                  <div className="ml-7 rounded bg-background/50 border border-border p-2.5 text-[9.9px] font-mono whitespace-pre-wrap text-muted-foreground">
                    &quot;{citation.text.trim()}&quot;
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
