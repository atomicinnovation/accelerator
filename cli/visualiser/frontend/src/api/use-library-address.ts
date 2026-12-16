import { useParams } from "@tanstack/react-router";
import { type DocTypeKey, isDocTypeKey } from "./types";

export type LibraryAddress = {
  names: "listed-document";
  type: DocTypeKey;
  documentId: string;
};

export function useLibraryAddress(): LibraryAddress | undefined {
  const { type, documentId } = useParams({ strict: false }) as {
    type?: string;
    documentId?: string;
  };
  if (!type || !isDocTypeKey(type) || !documentId) return undefined;
  return { names: "listed-document", type, documentId };
}
