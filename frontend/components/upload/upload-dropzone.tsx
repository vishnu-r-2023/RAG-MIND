"use client";

import { useQueryClient } from "@tanstack/react-query";
import { FileUp, Loader2, UploadCloud, XCircle, Check, ArrowRight } from "lucide-react";
import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { MAX_UPLOAD_SIZE } from "@/lib/constants";
import { cn, formatBytes } from "@/lib/utils";
import { documentService } from "@/services/document-service";
import type { UploadProgress } from "@/types/document";

export function UploadDropzone() {
  const queryClient = useQueryClient();
  const router = useRouter();
  const [progress, setProgress] = useState<Record<string, UploadProgress>>({});
  const [isSuccess, setIsSuccess] = useState(false);
  const [successFileName, setSuccessFileName] = useState("");

  const onDrop = useCallback(
    async (files: File[]) => {
      let succeeded = false;
      let lastFileName = "";

      for (const file of files) {
        setProgress((current) => ({
          ...current,
          [file.name]: {
            fileName: file.name,
            loaded: 0,
            total: file.size,
            percent: 0,
            status: "queued"
          }
        }));

        try {
          await documentService.upload(file, (nextProgress) => {
            setProgress((current) => ({ ...current, [file.name]: nextProgress }));
          });
          queryClient.invalidateQueries({ queryKey: ["documents"] });
          succeeded = true;
          lastFileName = file.name;
        } catch (error) {
          toast.error((error as Error).message);
        }
      }

      if (succeeded) {
        setSuccessFileName(lastFileName);
        setIsSuccess(true);
        toast.success("Document indexed successfully.");
        setTimeout(() => {
          router.push("/chat");
        }, 1500);
      }
    },
    [queryClient, router]
  );

  const { getRootProps, getInputProps, isDragActive, fileRejections } = useDropzone({
    onDrop,
    accept: documentService.acceptedMimeTypes,
    maxSize: MAX_UPLOAD_SIZE,
    multiple: true
  });

  if (isSuccess) {
    return (
      <div className="flex flex-col items-center justify-center p-8 max-w-lg mx-auto text-center border border-white/10 rounded-2xl bg-white/5 backdrop-blur-[20px] shadow-soft mt-16 select-none animate-in fade-in-50 slide-in-from-bottom-5 duration-200">
        <div className="rounded-full bg-emerald-500/10 p-4 text-emerald-400 mb-4 animate-bounce">
          <Check className="h-8 w-8" />
        </div>
        <h3 className="text-lg font-bold text-white">Document indexed successfully</h3>
        <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
          {successFileName} is ready. Ask me anything about it.
        </p>
        <Button className="mt-6 gap-2 bg-primary text-black font-semibold hover:opacity-90 transition-all shadow-[0_0_15px_rgba(148,125,255,0.2)]" onClick={() => router.push("/chat")}>
          Start chatting <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div
        {...getRootProps()}
        className={cn(
          "focus-ring glass-panel p-12 rounded-2xl glow-hover transition-all duration-500 relative min-h-[324px] flex flex-col items-center justify-center text-center cursor-pointer group",
          isDragActive && "bg-white/5 border-primary/50 scale-[0.99]"
        )}
      >
        {/* SVG Animated Border */}
        <svg className="absolute inset-4 w-[calc(100%-2rem)] h-[calc(100%-2rem)] pointer-events-none" preserveAspectRatio="none">
          <rect className="animate-dash" fill="none" height="100%" rx="14.4" stroke="rgba(148, 125, 255, 0.2)" strokeWidth="2" width="100%" x="0" y="0"></rect>
        </svg>

        <input {...getInputProps()} aria-label="Upload documents" />

        <div className="relative z-10 flex flex-col items-center gap-6">
          {/* Animated Cloud Icon */}
          <div className="w-20 h-20 rounded-full bg-primary/10 flex items-center justify-center group-hover:scale-110 transition-transform duration-500 relative">
            <div className="absolute inset-0 bg-primary/20 blur-xl rounded-full animate-pulse"></div>
            <UploadCloud className="h-10 w-10 text-primary relative z-10" />
          </div>

          <div className="space-y-2">
            <h3 className="text-xl font-semibold text-white">
              {isDragActive ? "Release to upload files" : "Drag & drop files here"}
            </h3>
            <p className="text-sm text-muted-foreground max-w-sm">
              Securely upload to RAG Mind's encrypted vector database index
            </p>
          </div>

          <button 
            type="button" 
            className="px-8 py-3 rounded-xl bg-gradient-to-r from-white to-zinc-300 text-black font-semibold shadow-lg shadow-white/10 hover:shadow-white/20 active:scale-95 transition-all"
          >
            Browse files
          </button>

          <div className="flex flex-col items-center gap-2">
            <div className="flex items-center gap-4 text-xs text-muted-foreground font-medium">
              <span className="flex items-center gap-1">PDF</span>
              <span className="w-1 h-1 rounded-full bg-white/20"></span>
              <span className="flex items-center gap-1">DOCX</span>
              <span className="w-1 h-1 rounded-full bg-white/20"></span>
              <span className="flex items-center gap-1">TXT</span>
            </div>
            <span className="px-2 py-0.5 rounded bg-white/5 text-[8px] text-muted-foreground uppercase tracking-widest border border-white/5">
              Max size: {formatBytes(MAX_UPLOAD_SIZE)} per file
            </span>
          </div>
        </div>
      </div>

      {fileRejections.length ? (
        <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-4 text-sm text-red-400">
          {fileRejections.map((rejection) => (
            <p key={rejection.file.name} className="truncate">
              <strong>{rejection.file.name}</strong>: {rejection.errors[0]?.message}
            </p>
          ))}
        </div>
      ) : null}

      {Object.values(progress).length ? (
        <div className="rounded-2xl border border-white/10 bg-white/2 overflow-hidden shadow-soft">
          <div className="border-b border-white/10 px-5 py-4 bg-white/3">
            <h4 className="text-sm font-semibold text-white">Upload Progress</h4>
          </div>
          <div className="divide-y divide-white/5">
            {Object.values(progress).map((item) => (
              <div key={item.fileName} className="p-5 hover:bg-white/2 transition-colors">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <FileUp className="h-5 w-5 shrink-0 text-primary animate-pulse" aria-hidden="true" />
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-white">{item.fileName}</p>
                      <p className="text-xs text-muted-foreground">{formatBytes(item.total)}</p>
                    </div>
                  </div>
                  <UploadStatus status={item.status} message={item.message} />
                </div>
                <Progress value={item.percent} className="h-1.5 bg-white/10" />
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function UploadStatus({ status, message }: { status: UploadProgress["status"]; message?: string }) {
  if (status === "uploading" || status === "queued") {
    return (
      <Badge variant="secondary">
        <Loader2 className="mr-1 h-3 w-3 animate-spin" aria-hidden="true" />
        {status === "queued" ? "Queued" : "Uploading"}
      </Badge>
    );
  }
  if (status === "error") {
    return (
      <Badge variant="outline" className="border-destructive/40 text-destructive">
        <XCircle className="mr-1 h-3 w-3" aria-hidden="true" />
        {message ?? "Error"}
      </Badge>
    );
  }
  return <Badge>Processed</Badge>;
}
