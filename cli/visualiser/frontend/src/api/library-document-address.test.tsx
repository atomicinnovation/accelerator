import { Link } from "@tanstack/react-router";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithRouterAt } from "../test/router-helpers";
import {
  descriptiveSlugOf,
  displayedIdentifierOf,
  documentIdOf,
  libraryHref,
  libraryLink,
  resolveLibraryDocument,
} from "./library-document-address";
import { makeIndexEntry } from "./test-fixtures";

describe("resolveLibraryDocument", () => {
  it("matches the entry whose id is the document id", () => {
    const set = makeIndexEntry({
      type: "topic-research",
      relPath: "meta/research/topics/prompt-caching/manifest.md",
      documentId: "prompt-caching",
      slug: null,
    });
    const other = makeIndexEntry({
      type: "topic-research",
      relPath: "meta/research/topics/mcp/manifest.md",
      documentId: "mcp",
      slug: null,
    });

    expect(resolveLibraryDocument([other, set], "prompt-caching")).toBe(set);
  });

  it("prefers an id match over an earlier entry whose slug is the document id", () => {
    const bySlug = makeIndexEntry({
      relPath: "meta/plans/2026-01-01-foo.md",
      documentId: "2026-01-01-foo",
      slug: "x",
    });
    const byId = makeIndexEntry({
      relPath: "meta/plans/2026-02-02-bar.md",
      documentId: "x",
      slug: "bar",
    });

    expect(resolveLibraryDocument([bySlug, byId], "x")).toBe(byId);
  });

  it("matches a slug when no id matches", () => {
    const plan = makeIndexEntry({
      relPath: "meta/plans/2026-01-01-foo.md",
      documentId: "2026-01-01-foo",
      slug: "foo",
    });

    expect(resolveLibraryDocument([plan], "foo")).toBe(plan);
  });

  it("matches a filename stem when neither an id nor a slug matches", () => {
    const plan = makeIndexEntry({
      relPath: "meta/plans/2026-01-01-foo.md",
      documentId: null,
      slug: "foo",
    });

    expect(resolveLibraryDocument([plan], "2026-01-01-foo")).toBe(plan);
  });

  it("prefers a stem match over an earlier entry whose slug is the document id", () => {
    const bySlug = makeIndexEntry({
      relPath: "meta/notes/2026-01-01-foo.md",
      documentId: null,
      slug: "foo",
    });
    const byStem = makeIndexEntry({
      relPath: "meta/notes/foo.md",
      documentId: null,
      slug: "other",
    });

    expect(resolveLibraryDocument([bySlug, byStem], "foo")).toBe(byStem);
  });

  it("opens a review by its stem when two reviews share a slug", () => {
    const first = makeIndexEntry({
      type: "plan-reviews",
      relPath: "meta/reviews/plans/2026-01-01-x-review-1.md",
      documentId: null,
      slug: "x-review",
    });
    const second = makeIndexEntry({
      type: "plan-reviews",
      relPath: "meta/reviews/plans/2026-01-01-x-review-2.md",
      documentId: null,
      slug: "x-review",
    });

    expect(
      resolveLibraryDocument([first, second], "2026-01-01-x-review-2"),
    ).toBe(second);
  });

  it("finds nothing when no entry matches", () => {
    const plan = makeIndexEntry({
      relPath: "meta/plans/foo.md",
      documentId: "foo",
      slug: "foo",
    });

    expect(resolveLibraryDocument([plan], "missing")).toBeUndefined();
  });
});

describe("documentIdOf", () => {
  it("is the document's id", () => {
    expect(
      documentIdOf({
        type: "plans",
        documentId: "PP-1",
        relPath: "meta/plans/2026-01-01-foo.md",
      }),
    ).toBe("PP-1");
  });

  it("is the filename stem when the document has no id", () => {
    expect(
      documentIdOf({
        type: "plans",
        documentId: null,
        relPath: "meta/plans/2026-01-01-foo.md",
      }),
    ).toBe("2026-01-01-foo");
  });
});

describe("libraryLink", () => {
  it("addresses a research set by its id", () => {
    expect(
      libraryLink({
        type: "topic-research",
        documentId: "b",
        relPath: "meta/research/topics/b/manifest.md",
      }),
    ).toEqual({
      to: "/library/$type/$documentId",
      params: { type: "topic-research", documentId: "b" },
    });
  });

  it("addresses a document with no id by its filename stem", () => {
    expect(
      libraryLink({
        type: "plans",
        documentId: null,
        relPath: "meta/plans/foo.md",
      }),
    ).toEqual({
      to: "/library/$type/$documentId",
      params: { type: "plans", documentId: "foo" },
    });
  });
});

describe("libraryHref", () => {
  it("renders the link as a path", () => {
    expect(
      libraryHref(
        libraryLink({
          type: "plans",
          documentId: null,
          relPath: "meta/plans/foo.md",
        }),
      ),
    ).toBe("/library/plans/foo");
  });

  it("percent-encodes a reserved character in an id", () => {
    expect(
      libraryHref(
        libraryLink({
          type: "plans",
          documentId: "a b?c",
          relPath: "meta/plans/x.md",
        }),
      ),
    ).toBe("/library/plans/a%20b%3Fc");
  });

  it.each([
    ["a plain id", "PP-1"],
    ["an id with a reserved character", "a b?c#d"],
  ])("matches a rendered router link's href for %s", async (_, id) => {
    const link = libraryLink({
      type: "plans",
      documentId: id,
      relPath: "meta/plans/x.md",
    });

    renderWithRouterAt(<Link {...link}>doc</Link>);

    expect(await screen.findByRole("link", { name: "doc" })).toHaveAttribute(
      "href",
      libraryHref(link),
    );
  });
});

describe("round trip", () => {
  it("resolves every document's link back to that document", () => {
    const entries = [
      makeIndexEntry({
        type: "topic-research",
        relPath: "meta/research/topics/a/manifest.md",
        documentId: "a",
        slug: null,
      }),
      makeIndexEntry({
        type: "topic-research",
        relPath: "meta/research/topics/b/manifest.md",
        documentId: "b",
        slug: null,
      }),
      makeIndexEntry({
        relPath: "meta/plans/2026-01-01-manifest.md",
        documentId: "2026-01-01-manifest",
        slug: "manifest",
      }),
    ];

    for (const entry of entries) {
      expect(resolveLibraryDocument(entries, documentIdOf(entry))).toBe(entry);
    }
  });

  it("resolves a stem link back to its document when another document has that slug", () => {
    const entries = [
      makeIndexEntry({
        relPath: "meta/notes/2026-01-01-foo.md",
        documentId: null,
        slug: "foo",
      }),
      makeIndexEntry({
        relPath: "meta/notes/foo.md",
        documentId: null,
        slug: "bar",
      }),
    ];

    for (const entry of entries) {
      expect(resolveLibraryDocument(entries, documentIdOf(entry))).toBe(entry);
    }
  });
});

describe("displayedIdentifierOf", () => {
  it("is a work item's ID", () => {
    expect(
      displayedIdentifierOf(
        makeIndexEntry({
          type: "work-items",
          relPath: "meta/work/0042-foo.md",
          documentId: "42",
          workItemId: "0042",
        }),
      ),
    ).toBe("0042");
  });

  it("is the document id its URL uses, not its slug", () => {
    expect(
      displayedIdentifierOf(
        makeIndexEntry({
          relPath: "meta/plans/2026-04-18-foo.md",
          documentId: null,
          slug: "foo",
          workItemId: null,
        }),
      ),
    ).toBe("2026-04-18-foo");
  });
});

describe("descriptiveSlugOf", () => {
  it("is the document's slug", () => {
    expect(
      descriptiveSlugOf({
        slug: "foo",
        relPath: "meta/plans/2026-01-01-foo.md",
      }),
    ).toBe("foo");
  });

  it("is the filename stem when the document has no slug", () => {
    expect(
      descriptiveSlugOf({
        slug: null,
        relPath: "meta/research/topics/a/manifest.md",
      }),
    ).toBe("manifest");
  });
});
