import { useQueries } from "@tanstack/react-query";
import { useMemo } from "react";
import { fetchDocs } from "../../../api/fetch";
import { descriptiveSlugOf } from "../../../api/library-document-address";
import { queryKeys } from "../../../api/query-keys";
import { DOC_TYPE_KEYS, isPhysicalDocTypeKey } from "../../../api/types";
import {
  type DocumentCandidate,
  isSuggestible,
  rankDocumentSuggestions,
} from "./rank-document-suggestions";

const PHYSICAL_KEYS = DOC_TYPE_KEYS.filter(isPhysicalDocTypeKey);

export interface NearbyDocumentSuggestions {
  /** Ranked suggestions. Empty until the fan-out has settled (see `isPending`). */
  suggestions: DocumentCandidate[];
  /** True while the surface is enabled and at least one enabled query is still
   *  in flight — the surface shows a loading hint and withholds the list until
   *  this is false, so suggestions appear once in final ranked order rather than
   *  popping in and re-sorting as queries resolve. */
  isPending: boolean;
}

export function useNearbyDocumentSuggestions(
  missingDocumentId: string,
): NearbyDocumentSuggestions {
  const enabled = isSuggestible(missingDocumentId);

  const results = useQueries({
    queries: PHYSICAL_KEYS.map((type) => ({
      queryKey: queryKeys.docs(type),
      queryFn: () => fetchDocs(type),
      enabled,
    })),
  });

  // Settled = enabled and no enabled query still fetching. `r.isPending` for an
  // `enabled:false` query is irrelevant because `enabled` short-circuits below.
  const isPending = enabled && results.some((r) => r.isPending);

  // `results` is a fresh array identity every render; the meaningful inputs are
  // the per-query `data` references plus the settle flag, which we list
  // explicitly below. Gating the body on `!isPending` means the rank runs once,
  // when all data is ready.
  // biome-ignore lint/correctness/useExhaustiveDependencies: results identity churns every render; we depend on per-query data + the settle flag explicitly
  return useMemo(() => {
    if (!enabled) return { suggestions: [], isPending: false };
    // Withhold the (re-)ranked list until the fan-out settles, so the rendered
    // block doesn't shuffle as individual queries resolve.
    if (isPending) return { suggestions: [], isPending: true };

    const candidates: DocumentCandidate[] = [];
    for (const r of results) {
      for (const e of r.data ?? []) {
        candidates.push({
          type: e.type,
          documentId: e.documentId,
          workItemId: e.workItemId,
          slug: descriptiveSlugOf(e),
          title: e.title,
          mtimeMs: e.mtimeMs,
          relPath: e.relPath,
        });
      }
    }
    return {
      suggestions: rankDocumentSuggestions(missingDocumentId, candidates),
      isPending: false,
    };
  }, [enabled, isPending, missingDocumentId, ...results.map((r) => r.data)]);
}
