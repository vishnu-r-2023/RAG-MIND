import { DocumentManager } from "@/components/documents/document-manager";

export default function DocumentsPage() {
  return (
    <main className="scrollbar-thin h-full overflow-y-auto p-4 md:p-8">
      <div className="mx-auto max-w-6xl">
        <div className="mb-6">
          <h1 className="text-xl font-semibold">Documents</h1>
          <p className="mt-1 text-sm text-muted-foreground">Manage indexed files and retrieval context.</p>
        </div>
        <DocumentManager />
      </div>
    </main>
  );
}
