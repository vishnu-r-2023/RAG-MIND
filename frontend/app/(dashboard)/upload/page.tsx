import { UploadDropzone } from "@/components/upload/upload-dropzone";

export default function UploadPage() {
  return (
    <main className="scrollbar-thin h-full overflow-y-auto p-4 md:p-8">
      <div className="mx-auto max-w-4xl">
        <div className="mb-6">
          <h1 className="text-xl font-semibold">Upload</h1>
          <p className="mt-1 text-sm text-muted-foreground">Add documents for retrieval and citation.</p>
        </div>
        <UploadDropzone />
      </div>
    </main>
  );
}
