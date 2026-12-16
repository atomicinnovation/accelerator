import { useLibraryAddress } from "./use-library-address";
import { useLibraryDocument } from "./use-library-document";

/**
 * Resolves the relPath of the document currently being viewed, purely from
 * the URL (no prop overrides, no error surfacing). Returns `undefined`
 * whenever not on a doc route or the document is unresolved — which is
 * exactly the "no toast off-route" behaviour the subscriber relies on.
 */
export function useActiveDocRelPath(): string | undefined {
  const lookup = useLibraryDocument(useLibraryAddress());
  return lookup.status === "found" ? lookup.document.relPath : undefined;
}
