import { useParams } from "@tanstack/react-router";
import { type LibraryAddress, memberPathOf } from "./library-document-address";
import { isDocTypeKey } from "./types";

export function useLibraryAddress(): LibraryAddress | undefined {
  const { type, documentId, _splat } = useParams({ strict: false }) as {
    type?: string;
    documentId?: string;
    _splat?: string;
  };
  if (!type || !isDocTypeKey(type) || !documentId) return undefined;
  const memberPath = memberPathOf(_splat);
  if (memberPath === undefined) {
    return { names: "listed-document", type, documentId };
  }
  return { names: "set-member", type, setId: documentId, memberPath };
}
