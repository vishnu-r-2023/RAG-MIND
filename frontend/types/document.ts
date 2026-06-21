export interface DocumentItem {
  id: number;
  filename: string;
  mime_type: string;
  status: string;
  created_at: string;
  pages?: number | null;
  size?: number | null;
  chunk_count: number;
}

export interface DocumentMetadata extends DocumentItem {
  stored_path: string;
  snippets: string[];
}

export interface SearchResult {
  filename: string;
  page?: number | null;
  text: string;
  score: number;
  document_id?: number | null;
}

export interface UploadResponse {
  document_id: number;
  filename: string;
  status: string;
}

export interface UploadProgress {
  fileName: string;
  loaded: number;
  total: number;
  percent: number;
  status: "queued" | "uploading" | "success" | "error";
  message?: string;
}
