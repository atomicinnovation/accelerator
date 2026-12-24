import { useLibraryAddress } from "./use-library-address";
import { useLibraryDocument } from "./use-library-document";

export function useActiveDocRelPath(): string | undefined {
  const lookup = useLibraryDocument(useLibraryAddress());
  return lookup.status === "found" ? lookup.document.relPath : undefined;
}
