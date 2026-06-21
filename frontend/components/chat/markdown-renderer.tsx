"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { CopyButton } from "@/components/ui/copy-button";
import { cn } from "@/lib/utils";

export function MarkdownRenderer({ content }: { content: string }) {
  return (
    <ReactMarkdown
      className="prose-chat"
      remarkPlugins={[remarkGfm]}
      components={{
        a: ({ className, ...props }) => <a className={cn("text-primary underline-offset-4 hover:underline", className)} target="_blank" rel="noreferrer" {...props} />,
        code: ({ className, children, ...props }: any) => {
          const match = /language-(\w+)/.exec(className || "");
          const value = String(children).replace(/\n$/, "");
          if (!match) {
            return (
              <code className={cn("font-mono text-sm px-1.5 py-0.5 rounded bg-background border border-border text-primary", className)} {...props}>
                {children}
              </code>
            );
          }

          return (
            <div className="my-4 overflow-hidden rounded-xl border border-border bg-background shadow-sm">
              <div className="flex items-center justify-between border-b border-border bg-card/40 px-4 py-2 select-none">
                <span className="text-xs font-mono uppercase text-muted-foreground/80">{match[1]}</span>
                <CopyButton value={value} label="Copy code" />
              </div>
              <pre className="scrollbar-thin overflow-x-auto p-4 font-mono text-sm leading-[1.6] text-foreground bg-background whitespace-pre">
                <code className={className} {...props}>
                  {children}
                </code>
              </pre>
            </div>
          );
        }
      }}
    >
      {content}
    </ReactMarkdown>
  );
}
