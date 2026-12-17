import { Link } from "@tanstack/react-router";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LibraryLinkTo } from "../components/LibraryLinkTo/LibraryLinkTo";
import { TOPIC_RESEARCH_SET } from "../test/doc-types";
import { documentInSet, notesSet } from "../test/notes-set";
import { renderWithRouterAt } from "../test/router-helpers";
import {
  descriptiveSlugOf,
  displayedIdentifierOf,
  documentsClaiming,
  legacyDocumentIdOf,
  libraryHref,
  libraryLink,
  listedDocumentIdOf,
  memberPathOf,
  resolveLibraryDocument,
  resolveSetMemberAddress,
  setLink,
  setMemberLink,
} from "./library-document-address";
import { makeIndexEntry } from "./test-fixtures";
import type { DocTypeSet, SetResponse } from "./types";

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

    expect(resolveLibraryDocument([other, set], "prompt-caching", null)).toBe(
      set,
    );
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

    expect(resolveLibraryDocument([bySlug, byId], "x", null)).toBe(byId);
  });

  it("prefers an id match over an earlier entry whose stem is the document id", () => {
    const byStem = makeIndexEntry({
      relPath: "meta/plans/foo.md",
      documentId: "foo-plan",
    });
    const byId = makeIndexEntry({
      relPath: "meta/plans/2026-02-02-bar.md",
      documentId: "foo",
    });

    expect(resolveLibraryDocument([byStem, byId], "foo", null)).toBe(byId);
  });

  it("matches a slug when no id matches", () => {
    const plan = makeIndexEntry({
      relPath: "meta/plans/2026-01-01-foo.md",
      documentId: "2026-01-01-foo",
      slug: "foo",
    });

    expect(resolveLibraryDocument([plan], "foo", null)).toBe(plan);
  });

  it("matches a filename stem when neither an id nor a slug matches", () => {
    const plan = makeIndexEntry({
      relPath: "meta/plans/2026-01-01-foo.md",
      slug: "foo",
    });

    expect(resolveLibraryDocument([plan], "2026-01-01-foo", null)).toBe(plan);
  });

  it("prefers a stem match over an earlier entry whose slug is the document id", () => {
    const bySlug = makeIndexEntry({
      relPath: "meta/notes/2026-01-01-foo.md",
      slug: "foo",
    });
    const byStem = makeIndexEntry({
      relPath: "meta/notes/foo.md",
      slug: "other",
    });

    expect(resolveLibraryDocument([bySlug, byStem], "foo", null)).toBe(byStem);
  });

  it("opens a review by its stem when two reviews share a slug", () => {
    const first = makeIndexEntry({
      type: "plan-reviews",
      relPath: "meta/reviews/plans/2026-01-01-x-review-1.md",
      slug: "x-review",
    });
    const second = makeIndexEntry({
      type: "plan-reviews",
      relPath: "meta/reviews/plans/2026-01-01-x-review-2.md",
      slug: "x-review",
    });

    expect(
      resolveLibraryDocument([first, second], "2026-01-01-x-review-2", null),
    ).toBe(second);
  });

  it("finds nothing when no entry matches", () => {
    const plan = makeIndexEntry({
      relPath: "meta/plans/foo.md",
      documentId: "foo",
      slug: "foo",
    });

    expect(resolveLibraryDocument([plan], "missing", null)).toBeUndefined();
  });
});

describe("resolveLibraryDocument for a set type", () => {
  const rootX = makeIndexEntry({
    type: "topic-research",
    relPath: "meta/research/topics/x/manifest.md",
    documentId: "x",
    slug: "x-slug",
  });
  const rootY = makeIndexEntry({
    type: "topic-research",
    relPath: "meta/research/topics/y/manifest.md",
    documentId: "y",
    slug: "y-slug",
  });

  it("a set type resolves a document by its id alone", () => {
    const rootNamedManifest = makeIndexEntry({
      type: "topic-research",
      relPath: "meta/research/topics/manifest/manifest.md",
      documentId: "manifest",
      slug: "manifest-slug",
    });
    const entries = [rootX, rootNamedManifest];

    expect(resolveLibraryDocument(entries, "x", TOPIC_RESEARCH_SET)).toBe(
      rootX,
    );
    expect(
      resolveLibraryDocument(entries, "manifest", TOPIC_RESEARCH_SET),
    ).toBe(rootNamedManifest);
    expect(
      resolveLibraryDocument(entries, "x-slug", TOPIC_RESEARCH_SET),
    ).toBeUndefined();
  });

  it("a set type does not resolve a root by its filename", () => {
    expect(
      resolveLibraryDocument([rootX, rootY], "manifest", TOPIC_RESEARCH_SET),
    ).toBeUndefined();
  });

  it("a non-set type keeps its id, stem, slug fallback", () => {
    const plan = makeIndexEntry({
      relPath: "meta/plans/2026-01-01-foo.md",
      documentId: "PP-1",
      slug: "foo",
    });

    expect(resolveLibraryDocument([plan], "PP-1", null)).toBe(plan);
    expect(resolveLibraryDocument([plan], "2026-01-01-foo", null)).toBe(plan);
    expect(resolveLibraryDocument([plan], "foo", null)).toBe(plan);
  });
});

describe("documentsClaiming", () => {
  it("is every document whose frontmatter gives the id", () => {
    const original = makeIndexEntry({
      relPath: "meta/work/PP-1-login.md",
      frontmatterId: "PP-1",
    });
    const copy = makeIndexEntry({
      relPath: "meta/work/PP-1-login-copy.md",
      frontmatterId: "PP-1",
    });
    const other = makeIndexEntry({
      relPath: "meta/work/PP-2-logout.md",
      frontmatterId: "PP-2",
    });

    expect(documentsClaiming([original, other, copy], "PP-1")).toEqual([
      original,
      copy,
    ]);
  });
});

describe("legacyDocumentIdOf", () => {
  it("is the filename stem", () => {
    expect(legacyDocumentIdOf("meta/plans/2026-01-01-foo.md")).toBe(
      "2026-01-01-foo",
    );
  });
});

describe("libraryLink", () => {
  it("addresses a research set by its id", () => {
    expect(
      libraryLink({
        type: "topic-research",
        documentId: "b",
      }),
    ).toEqual({
      to: "/library/$type/$documentId",
      params: { type: "topic-research", documentId: "b" },
    });
  });
});

describe("libraryLink with a set declaration", () => {
  const INDEX_SET: DocTypeSet = { ...TOPIC_RESEARCH_SET, root: "index.md" };

  it("links a member to its set-relative path beneath its set", () => {
    expect(
      libraryLink(
        {
          type: "notes",
          documentId: "x",
          setId: "x",
          setRelativePath: "a/b/c/doc.md",
        },
        INDEX_SET,
      ),
    ).toEqual({
      to: "/library/$type/$documentId/$",
      params: { type: "notes", documentId: "x", _splat: "a/b/c/doc.md" },
    });
  });

  it("links a set root to its set", () => {
    expect(
      libraryLink(
        {
          type: "notes",
          documentId: "x",
          setId: "x",
          setRelativePath: "index.md",
        },
        INDEX_SET,
      ),
    ).toEqual({
      to: "/library/$type/$documentId",
      params: { type: "notes", documentId: "x" },
    });
  });

  it.each([
    ["no set id", { setId: null, setRelativePath: "a/b/c/doc.md" }],
    ["no set-relative path", { setId: "x", setRelativePath: null }],
  ])("links a document of a set type with %s by its id", (_, placement) => {
    expect(
      libraryLink(
        {
          type: "notes",
          documentId: "doc",
          ...placement,
        },
        INDEX_SET,
      ),
    ).toEqual({
      to: "/library/$type/$documentId",
      params: { type: "notes", documentId: "doc" },
    });
  });

  it("links a document of a type with no set declaration by its id", () => {
    expect(
      libraryLink(
        {
          type: "plans",
          documentId: "PP-1",
          setId: "x",
          setRelativePath: "a/b/c/doc.md",
        },
        null,
      ),
    ).toEqual({
      to: "/library/$type/$documentId",
      params: { type: "plans", documentId: "PP-1" },
    });
  });
});
describe("libraryHref", () => {
  it("renders the link as a path", () => {
    expect(
      libraryHref(
        libraryLink({
          type: "plans",
          documentId: "foo",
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
    });

    renderWithRouterAt(<Link {...link}>doc</Link>);

    expect(await screen.findByRole("link", { name: "doc" })).toHaveAttribute(
      "href",
      libraryHref(link),
    );
  });
});

describe("a member's href", () => {
  it.each([
    "a/b/c/doc.md",
    "a/b/c/with space.md",
    "a/b/c/100% done?#1.md",
  ])("a member's href matches the href the router renders (%s)", async (setRelativePath) => {
    const link = libraryLink(
      {
        type: "notes",
        documentId: "x",
        setId: "x",
        setRelativePath,
      },
      { ...TOPIC_RESEARCH_SET, root: "index.md" },
    );

    const { router } = renderWithRouterAt(
      <LibraryLinkTo link={link}>doc</LibraryLinkTo>,
    );

    expect(await screen.findByRole("link", { name: "doc" })).toHaveAttribute(
      "href",
      libraryHref(link),
    );
    await router.navigate({ href: libraryHref(link) });
    const memberMatch = router.state.matches.at(-1);
    expect(memberMatch?.params).toMatchObject({
      documentId: "x",
      _splat: setRelativePath,
    });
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
      expect(
        resolveLibraryDocument(
          entries,
          libraryLink(entry).params.documentId,
          null,
        ),
      ).toBe(entry);
    }
  });

  it("resolves a stem link back to its document when another document has that slug", () => {
    const entries = [
      makeIndexEntry({
        relPath: "meta/notes/2026-01-01-foo.md",
        slug: "foo",
      }),
      makeIndexEntry({
        relPath: "meta/notes/foo.md",
        slug: "bar",
      }),
    ];

    for (const entry of entries) {
      expect(
        resolveLibraryDocument(
          entries,
          libraryLink(entry).params.documentId,
          null,
        ),
      ).toBe(entry);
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

describe("resolveSetMemberAddress", () => {
  const deepMember = documentInSet("a/b/c/doc.md");
  const set: SetResponse = {
    set: {
      type: "notes",
      id: "x",
      directory: "meta/notes/x",
      presentation: "entry-point",
      views: [],
    },
    root: documentInSet("manifest.md"),
    members: [
      deepMember,
      { kind: "asset", setRelativePath: "a/x.png", size: 1, mtimeMs: 0 },
    ],
  };

  it("a member path names the document member at that set-relative path", () => {
    expect(resolveSetMemberAddress(set, "a/b/c/doc.md")).toEqual({
      names: "document",
      member: deepMember,
    });
  });

  it("the root's set-relative path names the root", () => {
    expect(resolveSetMemberAddress(set, "manifest.md")).toEqual({
      names: "root",
    });
  });

  it("an asset's path names nothing", () => {
    expect(resolveSetMemberAddress(set, "a/x.png")).toBeUndefined();
  });

  it("a directory's path names nothing", () => {
    expect(resolveSetMemberAddress(set, "a/b")).toBeUndefined();
  });

  it("an unknown path names nothing", () => {
    expect(resolveSetMemberAddress(set, "a/b/c/other.md")).toBeUndefined();
  });

  it.each([
    "../manifest.md",
    "a/b/../b/c/doc.md",
    "/a/b/c/doc.md",
  ])("a traversal-shaped or absolute path names nothing (%s)", (path) => {
    expect(resolveSetMemberAddress(set, path)).toBeUndefined();
  });
});

describe("setLink", () => {
  it("routes to the set's own URL by its id", () => {
    expect(libraryHref(setLink("notes", "a b"))).toBe("/library/notes/a%20b");
  });
});

describe("setMemberLink", () => {
  const set = notesSet("x", [documentInSet("a/b/c/doc.md")]);

  it("routes a set-relative path to the member route beneath its set", () => {
    expect(setMemberLink("notes", "x", "a/b/c/doc.md")).toEqual({
      to: "/library/$type/$documentId/$",
      params: { type: "notes", documentId: "x", _splat: "a/b/c/doc.md" },
    });
  });

  it.each([
    ["a member", "a/b/c/doc.md", "document"],
    ["the root", "index.md", "root"],
  ])("routes %s to a URL that resolves back to it", async (_, path, names) => {
    const link = setMemberLink("notes", "x", path);
    const { router } = renderWithRouterAt(
      <LibraryLinkTo link={link}>doc</LibraryLinkTo>,
    );

    await router.navigate({ href: libraryHref(link) });
    const splat = router.state.matches.at(-1)?.params as { _splat?: string };
    const memberPath = memberPathOf(splat._splat);

    expect(memberPath).toBe(path);
    expect(resolveSetMemberAddress(set, memberPath ?? "")).toMatchObject({
      names,
    });
  });
});

describe("memberPathOf", () => {
  it.each([
    undefined,
    "",
  ])("an empty splat addresses no member (%s)", (splat) => {
    expect(memberPathOf(splat)).toBeUndefined();
  });

  it("a splat addresses the member at that path", () => {
    expect(memberPathOf("a/b/c/doc.md")).toBe("a/b/c/doc.md");
  });
});

describe("listedDocumentIdOf", () => {
  it("listedDocumentIdOf reads a listed document's id and a member's set id", () => {
    expect(
      listedDocumentIdOf({
        names: "listed-document",
        type: "plans",
        documentId: "foo",
      }),
    ).toBe("foo");
    expect(
      listedDocumentIdOf({
        names: "set-member",
        type: "notes",
        setId: "x",
        memberPath: "a/b/c/doc.md",
      }),
    ).toBe("x");
  });
});
