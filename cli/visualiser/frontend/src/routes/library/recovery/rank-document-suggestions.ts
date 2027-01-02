import type { DocTypeKey } from "../../../api/types";

/** Minimum missing document id length before suggestions are generated. Mirrors the
 *  search hook's gate (`use-search.ts:7-8`) and the server-side intent. */
export const MIN_SUGGESTION_LEN = 2;
export const MAX_SUGGESTIONS = 5;

/** A suggestion candidate sourced from an `IndexEntry`. `slug` is the
 *  document's descriptive slug, ranked against the missing document id; it is
 *  never the address a suggestion links to. */
export interface DocumentCandidate {
  type: DocTypeKey;
  documentId: string;
  workItemId: string | null;
  slug: string;
  title: string;
  mtimeMs: number;
  relPath: string;
}

/** The single normalisation used everywhere a missing document id is measured/matched:
 *  trim, then lowercase. */
export function normaliseMissingDocumentId(missingDocumentId: string): string {
  return missingDocumentId.trim().toLowerCase();
}

/** The single suggestibility gate. Both the hook's `enabled` flag and
 *  `rankDocumentSuggestions` call this so the gate has exactly one definition and
 *  cannot drift (was previously expressed three times with `trim` vs
 *  `trim().toLowerCase()` inconsistency — review finding). */
export function isSuggestible(missingDocumentId: string): boolean {
  return (
    normaliseMissingDocumentId(missingDocumentId).length >= MIN_SUGGESTION_LEN
  );
}

// An exact match belongs to another type: one of the missing document's own
// type would have been found.
const EXACT = 0;
const PREFIX = 1;
const INTERIOR = 2;
const SLUG_WITHIN = 3;

const NUMBERED_OPENING = /^(?:[a-z]+-)?\d[\d-]*-$/;

function bucketOf(name: string, missingLc: string): number | null {
  const n = name.toLowerCase();
  if (n === missingLc) return EXACT;
  if (n.startsWith(missingLc)) return PREFIX;
  if (n.includes(missingLc)) return INTERIOR;
  return null;
}

/** Whether `missingLc` is `slug` with the date or number that opens a
 *  filename, and perhaps a suffix, around it. */
function wraps(missingLc: string, slug: string): boolean {
  const s = slug.toLowerCase();
  const at = missingLc.indexOf(s);
  if (s === "" || at < 1) return false;
  const after = missingLc.slice(at + s.length);
  return (
    NUMBERED_OPENING.test(missingLc.slice(0, at)) &&
    (after === "" || after.startsWith("-"))
  );
}

function bestBucketOf(c: DocumentCandidate, missingLc: string): number | null {
  const named = [c.slug, c.documentId]
    .map((name) => bucketOf(name, missingLc))
    .filter((b) => b !== null);
  if (named.length > 0) return Math.min(...named);
  return wraps(missingLc, c.slug) ? SLUG_WITHIN : null;
}

/** Rank candidates against a missing document id. Returns up to MAX_SUGGESTIONS,
 *  ordered by (bucket asc, mtimeMs desc, relPath asc). Returns [] when the
 *  missing document id is not suggestible (after normalisation). */
export function rankDocumentSuggestions(
  missingDocumentId: string,
  candidates: readonly DocumentCandidate[],
): DocumentCandidate[] {
  if (!isSuggestible(missingDocumentId)) return [];
  const missingLc = normaliseMissingDocumentId(missingDocumentId);

  const scored: { c: DocumentCandidate; b: number }[] = [];
  for (const c of candidates) {
    const b = bestBucketOf(c, missingLc);
    if (b !== null) scored.push({ c, b });
  }

  scored.sort(
    (x, y) =>
      x.b - y.b ||
      y.c.mtimeMs - x.c.mtimeMs ||
      x.c.relPath.localeCompare(y.c.relPath),
  );

  return scored.slice(0, MAX_SUGGESTIONS).map((s) => s.c);
}
