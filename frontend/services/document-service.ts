import { API_BASE_URL, SUPPORTED_UPLOADS } from "@/lib/constants";
import { getStoredToken } from "@/lib/token";
import { apiRequest, ApiError } from "@/services/api-client";
import type { DocumentItem, DocumentMetadata, SearchResult, UploadProgress, UploadResponse } from "@/types/document";

export const documentService = {
  list(search?: string) {
    const query = search ? `?search=${encodeURIComponent(search)}` : "";
    return apiRequest<DocumentItem[]>(`/documents${query}`);
  },
  metadata(documentId: number) {
    return apiRequest<DocumentMetadata>(`/documents/${documentId}`);
  },
  delete(documentId: number) {
    return apiRequest<void>(`/documents/${documentId}`, {
      method: "DELETE"
    });
  },
  search(query: string) {
    return apiRequest<SearchResult[]>("/search", {
      method: "POST",
      body: JSON.stringify({ query })
    });
  },
  upload(file: File, onProgress?: (progress: UploadProgress) => void) {
    return new Promise<UploadResponse>((resolve, reject) => {
      const request = new XMLHttpRequest();
      const formData = new FormData();
      const token = getStoredToken();
      formData.append("file", file);

      request.open("POST", `${API_BASE_URL}/upload`);
      if (token) request.setRequestHeader("Authorization", `Bearer ${token}`);

      request.upload.onprogress = (event) => {
        if (!event.lengthComputable) return;
        onProgress?.({
          fileName: file.name,
          loaded: event.loaded,
          total: event.total,
          percent: Math.round((event.loaded / event.total) * 100),
          status: "uploading"
        });
      };

      request.onload = () => {
        const body = request.responseText ? JSON.parse(request.responseText) : {};
        if (request.status >= 200 && request.status < 300) {
          onProgress?.({
            fileName: file.name,
            loaded: file.size,
            total: file.size,
            percent: 100,
            status: "success",
            message: "Processed"
          });
          resolve(body as UploadResponse);
        } else {
          const message = body?.detail ?? `Upload failed with ${request.status}`;
          onProgress?.({
            fileName: file.name,
            loaded: 0,
            total: file.size,
            percent: 0,
            status: "error",
            message
          });
          reject(new ApiError(message, request.status, body));
        }
      };

      request.onerror = () => reject(new ApiError("Network error during upload", request.status || 0));
      request.send(formData);
    });
  },
  acceptedMimeTypes: SUPPORTED_UPLOADS
};
