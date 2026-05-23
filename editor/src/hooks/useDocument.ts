import { useState, useEffect, useCallback } from "react";
import type { DocumentData, BlockNode, UseDocumentOptions } from "../types/document";

interface UseDocumentReturn {
  document: DocumentData | null;
  loading: boolean;
  error: string | null;
  save: (content: BlockNode) => Promise<void>;
  updateTitle: (title: string) => Promise<void>;
}

export function useDocument(
  documentId: string,
  options: UseDocumentOptions
): UseDocumentReturn {
  const [document, setDocument] = useState<DocumentData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const buildHeaders = () => ({
    "Content-Type": "application/json",
    Authorization: `Bearer ${options.token}`,
  });

  useEffect(() => {
    if (!documentId) return;
    setLoading(true);
    fetch(`${options.apiBaseUrl}/api/v1/documents/${documentId}/`, {
      headers: buildHeaders(),
    })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<DocumentData>;
      })
      .then((data) => {
        setDocument(data);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [documentId, options.apiBaseUrl, options.token]);

  const save = useCallback(
    async (content: BlockNode): Promise<void> => {
      const res = await fetch(
        `${options.apiBaseUrl}/api/v1/documents/${documentId}/`,
        {
          method: "PATCH",
          headers: buildHeaders(),
          body: JSON.stringify({ content }),
        }
      );
      if (!res.ok) throw new Error(`Erro ao salvar: HTTP ${res.status}`);
      const updated = (await res.json()) as DocumentData;
      setDocument(updated);
    },
    [documentId, options.apiBaseUrl, options.token]
  );

  const updateTitle = useCallback(
    async (title: string): Promise<void> => {
      const res = await fetch(
        `${options.apiBaseUrl}/api/v1/documents/${documentId}/`,
        {
          method: "PATCH",
          headers: buildHeaders(),
          body: JSON.stringify({ title }),
        }
      );
      if (!res.ok) throw new Error(`Erro ao atualizar título: HTTP ${res.status}`);
      const updated = (await res.json()) as DocumentData;
      setDocument(updated);
    },
    [documentId, options.apiBaseUrl, options.token]
  );

  return { document, loading, error, save, updateTitle };
}
