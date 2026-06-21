"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface DocumentState {
  selectedDocumentIds: number[];
  toggleDocument: (id: number) => void;
  clearSelectedDocuments: () => void;
}

export const useDocumentStore = create<DocumentState>()(
  persist(
    (set) => ({
      selectedDocumentIds: [],
      toggleDocument: (id) =>
        set((state) => ({
          selectedDocumentIds: state.selectedDocumentIds.includes(id)
            ? state.selectedDocumentIds.filter((documentId) => documentId !== id)
            : [...state.selectedDocumentIds, id]
        })),
      clearSelectedDocuments: () => set({ selectedDocumentIds: [] })
    }),
    { name: "rag-selected-documents" }
  )
);
