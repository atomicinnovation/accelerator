import { describe, expect, it } from "vitest";
import type { DocTypeKey } from "../../../api/types";
import {
  type DocumentCandidate,
  isSuggestible,
  rankDocumentSuggestions,
} from "./rank-document-suggestions";

/** Build a DocumentCandidate with sensible defaults; the `slug` doubles as the
 *  default `relPath` stem and `title` so cases stay terse. */
function cand(
  overrides: Partial<DocumentCandidate> & { slug: string },
): DocumentCandidate {
  return {
    type: "plans" as DocTypeKey,
    documentId: overrides.slug,
    workItemId: null,
    title: overrides.slug,
    mtimeMs: 0,
    relPath: `meta/plans/${overrides.slug}.md`,
    ...overrides,
  };
}

describe("rankDocumentSuggestions", () => {
  it("ranks the worked example in the AC-specified order", () => {
    // T₂ newer than T₁.
    const candidates: DocumentCandidate[] = [
      cand({ slug: "error-screen-v2", mtimeMs: 2000 }),
      cand({ slug: "error-screens", mtimeMs: 1000 }),
      cand({ slug: "legacy-error-screen", mtimeMs: 5000 }), // interior, newest
      cand({ slug: "error-handling", mtimeMs: 9000 }), // no match
    ];
    const ranked = rankDocumentSuggestions("error-screen", candidates);
    expect(ranked.map((c) => c.slug)).toEqual([
      "error-screen-v2",
      "error-screens",
      "legacy-error-screen",
    ]);
  });

  it("ranks prefix above interior regardless of mtime", () => {
    const candidates: DocumentCandidate[] = [
      cand({ slug: "x-error-y", mtimeMs: 9999 }), // interior, very new
      cand({ slug: "error-thing", mtimeMs: 1 }), // prefix, very old
    ];
    const ranked = rankDocumentSuggestions("error", candidates);
    expect(ranked.map((c) => c.slug)).toEqual(["error-thing", "x-error-y"]);
  });

  it("orders by mtime descending within a bucket", () => {
    const candidates: DocumentCandidate[] = [
      cand({ slug: "error-old", mtimeMs: 100 }),
      cand({ slug: "error-new", mtimeMs: 900 }),
      cand({ slug: "error-mid", mtimeMs: 500 }),
    ];
    const ranked = rankDocumentSuggestions("error", candidates);
    expect(ranked.map((c) => c.slug)).toEqual([
      "error-new",
      "error-mid",
      "error-old",
    ]);
  });

  it("breaks ties on relPath ascending when bucket and mtime are equal", () => {
    const candidates: DocumentCandidate[] = [
      cand({
        slug: "error-b",
        mtimeMs: 500,
        relPath: "meta/plans/zzz-error-b.md",
      }),
      cand({
        slug: "error-a",
        mtimeMs: 500,
        relPath: "meta/plans/aaa-error-a.md",
      }),
    ];
    const ranked = rankDocumentSuggestions("error", candidates);
    expect(ranked.map((c) => c.relPath)).toEqual([
      "meta/plans/aaa-error-a.md",
      "meta/plans/zzz-error-b.md",
    ]);
  });

  it("returns exactly the top five when more than five candidates match", () => {
    const candidates: DocumentCandidate[] = [
      cand({ slug: "error-1", mtimeMs: 6 }),
      cand({ slug: "error-2", mtimeMs: 5 }),
      cand({ slug: "error-3", mtimeMs: 4 }),
      cand({ slug: "error-4", mtimeMs: 3 }),
      cand({ slug: "error-5", mtimeMs: 2 }),
      cand({ slug: "error-6", mtimeMs: 1 }),
    ];
    const ranked = rankDocumentSuggestions("error", candidates);
    expect(ranked).toHaveLength(5);
    expect(ranked.map((c) => c.slug)).toEqual([
      "error-1",
      "error-2",
      "error-3",
      "error-4",
      "error-5",
    ]);
  });

  it("matches case-insensitively on both prefix and interior branches", () => {
    const candidates: DocumentCandidate[] = [
      cand({ slug: "error-screen-v2", mtimeMs: 2 }), // prefix
      cand({ slug: "legacy-error-screen", mtimeMs: 1 }), // interior
    ];
    const ranked = rankDocumentSuggestions("Error-Screen", candidates);
    expect(ranked.map((c) => c.slug)).toEqual([
      "error-screen-v2",
      "legacy-error-screen",
    ]);
  });

  it("returns [] when the missing slug is shorter than two characters", () => {
    expect(rankDocumentSuggestions("a", [cand({ slug: "a-thing" })])).toEqual(
      [],
    );
  });

  it("normalises a whitespace-padded missing slug before matching", () => {
    const candidates: DocumentCandidate[] = [cand({ slug: "error-thing" })];
    expect(
      rankDocumentSuggestions("  er", candidates).map((c) => c.slug),
    ).toEqual(["error-thing"]);
  });

  it("ranks a candidate whose slug was derived from its relPath stem", () => {
    const candidates: DocumentCandidate[] = [
      cand({
        slug: "2026-error-note",
        relPath: "meta/notes/2026-error-note.md",
      }),
    ];
    expect(
      rankDocumentSuggestions("error", candidates).map((c) => c.slug),
    ).toEqual(["2026-error-note"]);
  });

  it("ranks an exact match, which another type holds, above prefix matches", () => {
    const candidates: DocumentCandidate[] = [
      cand({ slug: "error-screen-v2", mtimeMs: 5 }),
      cand({ slug: "error-screen", mtimeMs: 0 }),
    ];
    const ranked = rankDocumentSuggestions("error-screen", candidates);
    expect(ranked.map((c) => c.slug)).toEqual([
      "error-screen",
      "error-screen-v2",
    ]);
  });

  it("matches a document id where the slug leaves part of it out", () => {
    const review = cand({
      type: "plan-reviews",
      slug: "foo",
      documentId: "2026-01-01-foo-review-2",
    });
    const decision = cand({
      type: "decisions",
      slug: "use-bar",
      documentId: "ADR-0042",
    });

    expect(
      rankDocumentSuggestions("2026-01-01-foo-review", [review, decision]),
    ).toEqual([review]);
    expect(rankDocumentSuggestions("adr-0042", [review, decision])).toEqual([
      decision,
    ]);
  });

  it.each([
    "2026-01-01-error-screen",
    "2026-01-01-error-screen-review-1",
    "PP-7-error-screen",
  ])("matches the slug that %s gives a date, a number or a suffix", (missing) => {
    const redated = cand({
      slug: "error-screen",
      documentId: "2026-02-02-error-screen",
    });
    const lastWordOnly = cand({
      slug: "screen",
      documentId: "2026-02-02-screen",
    });

    expect(rankDocumentSuggestions(missing, [lastWordOnly, redated])).toEqual([
      redated,
    ]);
  });

  it("ranks a slug within the missing id below an id that extends it", () => {
    const sameSlug = cand({
      slug: "foo",
      documentId: "2026-02-02-foo",
      mtimeMs: 9,
    });
    const extension = cand({
      slug: "foo",
      documentId: "2026-01-01-foo-review-1",
      mtimeMs: 1,
    });

    expect(
      rankDocumentSuggestions("2026-01-01-foo", [sameSlug, extension]),
    ).toEqual([extension, sameSlug]);
  });

  it("returns [] when no candidate matches", () => {
    expect(
      rankDocumentSuggestions("error", [cand({ slug: "totally-unrelated" })]),
    ).toEqual([]);
  });
});

describe("isSuggestible", () => {
  it("is false for inputs shorter than two chars after normalisation", () => {
    expect(isSuggestible("a")).toBe(false);
    expect(isSuggestible(" ")).toBe(false);
    expect(isSuggestible("")).toBe(false);
  });

  it("is true for two-or-more chars, including whitespace-padded", () => {
    expect(isSuggestible("ab")).toBe(true);
    expect(isSuggestible("  ab ")).toBe(true);
  });
});
