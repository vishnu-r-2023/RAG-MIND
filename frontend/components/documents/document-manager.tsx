"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, Eye, FileSearch, FileText, Loader2, Search, Trash2, X } from "lucide-react";
import { useDeferredValue, useMemo, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { formatBytes, formatDate } from "@/lib/utils";
import { documentService } from "@/services/document-service";
import { useDocumentStore } from "@/store/document-store";
import type { DocumentItem } from "@/types/document";

export function DocumentManager() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [semanticSearch, setSemanticSearch] = useState("");
  const [metadataId, setMetadataId] = useState<number | null>(null);
  const selectedDocumentIds = useDocumentStore((state) => state.selectedDocumentIds);
  const toggleDocument = useDocumentStore((state) => state.toggleDocument);
  const deferredSemanticSearch = useDeferredValue(semanticSearch.trim());

  const documentsQuery = useQuery({
    queryKey: ["documents", search],
    queryFn: () => documentService.list(search),
    placeholderData: (previous) => previous
  });

  const semanticSearchQuery = useQuery({
    queryKey: ["documents", "search", deferredSemanticSearch],
    queryFn: () => documentService.search(deferredSemanticSearch),
    enabled: Boolean(deferredSemanticSearch),
    placeholderData: (previous) => previous
  });

  const metadataQuery = useQuery({
    queryKey: ["documents", "metadata", metadataId],
    queryFn: () => documentService.metadata(metadataId as number),
    enabled: Boolean(metadataId)
  });

  const deleteMutation = useMutation({
    mutationFn: documentService.delete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      setMetadataId(null);
      toast.success("Document deleted");
    },
    onError: (error) => toast.error((error as Error).message)
  });

  const documents = documentsQuery.data ?? [];
  const totalChunks = useMemo(() => documents.reduce((sum, document) => sum + document.chunk_count, 0), [documents]);

  function remove(document: DocumentItem) {
    if (window.confirm(`Delete ${document.filename}?`)) deleteMutation.mutate(document.id);
  }

  function addToContext(documentId?: number | null) {
    if (!documentId || selectedDocumentIds.includes(documentId)) return;
    toggleDocument(documentId);
  }

  return (
    <div className="grid min-h-0 gap-6 xl:grid-cols-[1fr_324px]">
      <section className="min-w-0 space-y-6">
        <div className="rounded-md border bg-card p-5 shadow-soft">
          <div className="mb-4 flex items-start justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold">Semantic search</h2>
              <p className="mt-1 text-sm text-muted-foreground">Search the indexed corpus before you switch back to chat.</p>
            </div>
            <Badge variant="secondary">{semanticSearchQuery.data?.length ?? 0} matches</Badge>
          </div>

          <label className="relative block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <Input className="pl-9" placeholder="Search for a topic, quote, or phrase" value={semanticSearch} onChange={(event) => setSemanticSearch(event.target.value)} aria-label="Semantic search" />
          </label>

          <div className="mt-4">
            {!deferredSemanticSearch ? (
              <EmptyState
                className="min-h-[198px] border-0 bg-muted/20"
                icon={FileSearch}
                title="Search your knowledge base"
                description="Type a phrase to surface the strongest retrieval matches the chat model would use."
              />
            ) : semanticSearchQuery.isLoading ? (
              <div className="grid gap-3 md:grid-cols-2">
                {Array.from({ length: 4 }).map((_, index) => (
                  <Skeleton key={index} className="h-32 w-full" />
                ))}
              </div>
            ) : semanticSearchQuery.data?.length ? (
              <div className="grid gap-3 md:grid-cols-2">
                {semanticSearchQuery.data.map((result, index) => {
                  const selected = result.document_id ? selectedDocumentIds.includes(result.document_id) : false;
                  return (
                    <article key={`${result.filename}-${result.page}-${index}`} className="rounded-md border bg-background p-4 shadow-sm">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium">{result.filename}</p>
                          <p className="mt-1 text-xs text-muted-foreground">
                            {result.page ? `Page ${result.page}` : "Document match"} · {Math.round(result.score * 100)}% relevance
                          </p>
                        </div>
                        <Badge variant="outline">#{index + 1}</Badge>
                      </div>
                      <p className="mt-3 line-clamp-4 text-sm leading-6 text-muted-foreground">{result.text}</p>
                      <div className="mt-4 flex items-center justify-between gap-2">
                        <Badge variant={selected ? "default" : "secondary"}>{selected ? "In chat context" : "Suggested"}</Badge>
                        <Button type="button" variant="ghost" size="sm" onClick={() => addToContext(result.document_id)} disabled={!result.document_id || selected}>
                          Add to context
                        </Button>
                      </div>
                    </article>
                  );
                })}
              </div>
            ) : (
              <EmptyState
                className="min-h-[198px] border-0 bg-muted/20"
                icon={FileSearch}
                title="No strong matches"
                description="Try a broader term or a direct quote from a source document."
              />
            )}
          </div>
        </div>

        <div className="mb-4 grid gap-3 md:grid-cols-[1fr_auto] md:items-center">
          <label className="relative block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <Input className="pl-9" placeholder="Search documents" value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Search documents" />
          </label>
          <div className="flex gap-2">
            <Badge variant="secondary">{documents.length} documents</Badge>
            <Badge variant="outline">{totalChunks} chunks</Badge>
          </div>
        </div>

        {documentsQuery.isLoading ? (
          <div className="space-y-3">
            {Array.from({ length: 6 }).map((_, index) => (
              <Skeleton key={index} className="h-20 w-full" />
            ))}
          </div>
        ) : documents.length ? (
          <div className="overflow-hidden rounded-md border bg-card">
            <div className="hidden grid-cols-[50.4px_1.4fr_108px_90px_108px_126px] gap-4 border-b bg-muted/55 px-4 py-3 text-xs font-medium uppercase text-muted-foreground md:grid">
              <span>Select</span>
              <span>Filename</span>
              <span>Uploaded</span>
              <span>Pages</span>
              <span>Size</span>
              <span className="text-right">Actions</span>
            </div>
            <div className="divide-y">
              {documents.map((document) => (
                <div key={document.id} className="grid gap-3 p-4 md:grid-cols-[50.4px_1.4fr_108px_90px_108px_126px] md:items-center">
                  <Switch checked={selectedDocumentIds.includes(document.id)} onCheckedChange={() => toggleDocument(document.id)} aria-label={`Select ${document.filename}`} />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                      <p className="truncate text-sm font-medium">{document.filename}</p>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">{document.status} · {document.chunk_count} chunks</p>
                  </div>
                  <p className="text-sm text-muted-foreground">{formatDate(document.created_at)}</p>
                  <p className="text-sm">{document.pages ?? "Unknown"}</p>
                  <p className="text-sm">{formatBytes(document.size)}</p>
                  <div className="flex justify-end gap-1">
                    <Button variant="ghost" size="icon" onClick={() => setMetadataId(document.id)} aria-label={`View metadata for ${document.filename}`} title="View metadata">
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    </Button>
                    <Button variant="ghost" size="icon" onClick={() => remove(document)} aria-label={`Delete ${document.filename}`} title="Delete document">
                      {deleteMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Trash2 className="h-4 w-4" aria-hidden="true" />}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <EmptyState icon={Database} title="No documents found" description="Uploaded documents appear here after processing." />
        )}
      </section>

      <aside className="min-w-0 rounded-md border bg-card">
        <div className="flex items-center justify-between border-b px-4 py-3">
          <h2 className="text-sm font-semibold">Metadata</h2>
          {metadataId ? (
            <Button variant="ghost" size="icon" onClick={() => setMetadataId(null)} aria-label="Close metadata">
              <X className="h-4 w-4" aria-hidden="true" />
            </Button>
          ) : null}
        </div>
        <div className="p-4">
          {!metadataId ? (
            <p className="text-sm text-muted-foreground">Select a document to inspect metadata.</p>
          ) : metadataQuery.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-8 w-2/3" />
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
            </div>
          ) : metadataQuery.data ? (
            <div className="space-y-4">
              <div>
                <h3 className="break-words text-base font-semibold">{metadataQuery.data.filename}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{metadataQuery.data.mime_type}</p>
              </div>
              <dl className="grid grid-cols-2 gap-3 text-sm">
                <Meta label="Status" value={metadataQuery.data.status} />
                <Meta label="Pages" value={metadataQuery.data.pages ?? "Unknown"} />
                <Meta label="Size" value={formatBytes(metadataQuery.data.size)} />
                <Meta label="Chunks" value={metadataQuery.data.chunk_count} />
              </dl>
              <div>
                <h4 className="mb-2 text-sm font-medium">Snippets</h4>
                <div className="space-y-2">
                  {metadataQuery.data.snippets.map((snippet, index) => (
                    <p key={index} className="rounded-md bg-muted p-3 text-sm leading-6 text-muted-foreground">
                      {snippet}
                    </p>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">Metadata unavailable.</p>
          )}
        </div>
      </aside>
    </div>
  );
}

function Meta({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-md bg-muted p-3">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1 font-medium">{value}</dd>
    </div>
  );
}
