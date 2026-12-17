import { useOpenSetMember } from "./open-set-member";
import { useLibraryAddress } from "./use-library-address";
import { useLibraryDocument } from "./use-library-document";

export function useActiveDocRelPath(): string | undefined {
  const openSetMember = useOpenSetMember();
  const setPageMounted = openSetMember.setPage === "mounted";
  const lookup = useLibraryDocument(useLibraryAddress(), {
    enabled: !setPageMounted,
  });
  if (setPageMounted) return openSetMember.watchedMember ?? undefined;
  return lookup.status === "found" ? lookup.document.relPath : undefined;
}
