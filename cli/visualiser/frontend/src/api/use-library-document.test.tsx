import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { describe, expect, it, vi } from "vitest";
import {
  declareNoSets,
  declareSet,
  TOPIC_RESEARCH_SET,
} from "../test/doc-types";
import {
  assetInSet,
  documentInSet,
  NOTES_SET,
  notesRoot,
  notesSet,
} from "../test/notes-set";
import * as fetchModule from "./fetch";
import type { LibraryAddress } from "./library-document-address";
import { queryKeys } from "./query-keys";
import { makeIndexEntry } from "./test-fixtures";
import type { DocTypeKey, IndexEntry, SetResponse } from "./types";
import { setToRead, useLibraryDocument } from "./use-library-document";

const plan = makeIndexEntry({
  type: "plans",
  path: "/p/meta/plans/2026-01-01-foo.md",
  relPath: "meta/plans/2026-01-01-foo.md",
  documentId: "PP-1",
  slug: "foo",
  title: "Foo Plan",
});

function researchRoot(id: string): IndexEntry {
  return makeIndexEntry({
    type: "topic-research",
    path: `/p/meta/research/topics/${id}/manifest.md`,
    relPath: `meta/research/topics/${id}/manifest.md`,
    documentId: id,
    slug: null,
    setId: id,
    setRelativePath: "manifest.md",
  });
}

function listed(type: DocTypeKey, documentId: string): LibraryAddress {
  return { names: "listed-document", type, documentId };
}

function listing(entries: IndexEntry[]) {
  return vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(entries);
}

function newQueryClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false } } });
}

function renderLookup(
  address: LibraryAddress | undefined,
  queryClient = newQueryClient(),
) {
  function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  }
  return {
    queryClient,
    ...renderHook(() => useLibraryDocument(address), { wrapper: Wrapper }),
  };
}

async function foundRelPath(
  address: LibraryAddress | undefined,
): Promise<string> {
  const { result } = renderLookup(address);
  await waitFor(() => expect(result.current.status).toBe("found"));
  if (result.current.status !== "found") throw new Error("unreachable");
  return result.current.document.relPath;
}

async function settledStatus(address: LibraryAddress | undefined) {
  const { result } = renderLookup(address);
  await waitFor(() => expect(result.current.status).not.toBe("resolving"));
  return result.current;
}

describe("useLibraryDocument", () => {
  it.each([
    ["id", "PP-1"],
    ["stem", "2026-01-01-foo"],
    ["slug", "foo"],
  ])("finds a non-set document by id, stem or slug (%s)", async (_, id) => {
    declareNoSets();
    listing([plan]);

    expect(await foundRelPath(listed("plans", id))).toBe(plan.relPath);
  });

  it("finds a set's root by its id", async () => {
    declareSet("topic-research", TOPIC_RESEARCH_SET);
    const root = researchRoot("manifest");
    listing([researchRoot("x"), root]);

    expect(await foundRelPath(listed("topic-research", "manifest"))).toBe(
      root.relPath,
    );
  });

  it("reports a set root's filename as missing", async () => {
    declareSet("topic-research", TOPIC_RESEARCH_SET);
    listing([researchRoot("x"), researchRoot("y")]);

    expect(await settledStatus(listed("topic-research", "manifest"))).toEqual({
      status: "missing",
      missing: { names: "document", documentId: "manifest" },
    });
  });

  it("reports a declared set's root filename as missing", async () => {
    declareSet("notes", NOTES_SET);
    listing([
      makeIndexEntry({
        type: "notes",
        relPath: "meta/notes/x/index.md",
        documentId: "x",
        setId: "x",
        setRelativePath: "index.md",
      }),
    ]);

    expect(await settledStatus(listed("notes", "index"))).toEqual({
      status: "missing",
      missing: { names: "document", documentId: "index" },
    });
  });

  it("is resolving until both the types and the listing arrive", async () => {
    let declareTypes: (types: []) => void = () => {};
    vi.spyOn(fetchModule, "fetchTypes").mockImplementation(
      () => new Promise((resolve) => (declareTypes = resolve)),
    );
    let deliverListing: (entries: IndexEntry[]) => void = () => {};
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation(
      () => new Promise((resolve) => (deliverListing = resolve)),
    );
    const { result, queryClient } = renderLookup(
      listed("plans", "2026-01-01-foo"),
    );
    expect(result.current).toEqual({ status: "resolving" });

    deliverListing([plan]);
    await waitFor(() =>
      expect(queryClient.getQueryData(queryKeys.docs("plans"))).toEqual([plan]),
    );
    expect(result.current).toEqual({ status: "resolving" });

    declareTypes([]);
    await waitFor(() => expect(result.current.status).toBe("found"));
  });

  it("reports missing when the listing has loaded and nothing matches", async () => {
    declareNoSets();
    listing([plan]);

    expect(await settledStatus(listed("plans", "nonexistent"))).toEqual({
      status: "missing",
      missing: { names: "document", documentId: "nonexistent" },
    });
  });

  it("reports missing without an address", async () => {
    declareNoSets();
    const docs = listing([plan]);

    expect(await settledStatus(undefined)).toEqual({
      status: "missing",
      missing: { names: "page" },
    });
    expect(docs).not.toHaveBeenCalled();
  });

  it("reports the listing failure as unreadable", async () => {
    const listingFailure = new Error("list-boom");
    declareNoSets();
    vi.spyOn(fetchModule, "fetchDocs").mockRejectedValue(listingFailure);
    expect(await settledStatus(listed("plans", "PP-1"))).toEqual({
      status: "unreadable",
      error: listingFailure,
    });
  });

  it.each([
    ["id", "PP-1"],
    ["stem", "2026-01-01-foo"],
    ["slug", "foo"],
  ])("finds a listed document by %s while the types are unreadable", async (_, id) => {
    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(
      new Error("types-boom"),
    );
    listing([plan]);

    expect(await foundRelPath(listed("plans", id))).toBe(plan.relPath);
  });

  it("keeps a found document when a refetch of the listing or the types fails", async () => {
    declareNoSets();
    listing([plan]);
    const { result, queryClient } = renderLookup(listed("plans", "PP-1"));
    await waitFor(() => expect(result.current.status).toBe("found"));

    vi.spyOn(fetchModule, "fetchDocs").mockRejectedValue(new Error("later"));
    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(new Error("later"));
    await queryClient.refetchQueries();

    await waitFor(() => {
      expect(queryClient.getQueryState(queryKeys.docs("plans"))?.status).toBe(
        "error",
      );
      expect(queryClient.getQueryState(queryKeys.types())?.status).toBe(
        "error",
      );
    });
    expect(result.current.status).toBe("found");
  });
});

function member(
  type: DocTypeKey,
  setId: string,
  memberPath: string,
): LibraryAddress {
  return { names: "set-member", type, setId, memberPath };
}

function serveSet(set: SetResponse) {
  return vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(set);
}

const deepMember = documentInSet("a/b/c/doc.md", {
  title: "Doc",
  etag: "sha256-doc",
});
const setX = notesSet("x", [deepMember, assetInSet("a/x.png")]);

async function foundDocument(address: LibraryAddress) {
  const { result } = renderLookup(address);
  await waitFor(() => expect(result.current.status).toBe("found"));
  if (result.current.status !== "found") throw new Error("unreachable");
  return result.current.document;
}

describe("useLibraryDocument for a set member", () => {
  it("finds a member three directories deep", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x")]);
    serveSet(setX);

    expect(await foundDocument(member("notes", "x", "a/b/c/doc.md"))).toEqual({
      path: "/p/meta/notes/x/a/b/c/doc.md",
      relPath: "meta/notes/x/a/b/c/doc.md",
      title: "Doc",
      frontmatter: {},
      frontmatterState: "parsed",
      etag: "sha256-doc",
      size: null,
    });
  });

  it("finds a member with no absolute path when its root's path lacks the root's set-relative path", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x", { path: "/p/elsewhere.md" })]);
    serveSet(setX);

    const found = await foundDocument(member("notes", "x", "a/b/c/doc.md"));
    expect(found.path).toBeNull();
    expect(found.relPath).toBe("meta/notes/x/a/b/c/doc.md");
  });

  it("reports the whole path missing when its root carries no set id", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x", { setId: null })]);
    const set = serveSet(setX);

    expect(await settledStatus(member("notes", "x", "a/b/c/doc.md"))).toEqual({
      status: "missing",
      missing: { names: "path", path: "x/a/b/c/doc.md" },
    });
    expect(set).not.toHaveBeenCalled();
  });

  it("keeps a found member when a refetch of the set fails", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x")]);
    serveSet(setX);
    const { result, queryClient } = renderLookup(
      member("notes", "x", "a/b/c/doc.md"),
    );
    await waitFor(() => expect(result.current.status).toBe("found"));

    vi.spyOn(fetchModule, "fetchSet").mockRejectedValue(new Error("later"));
    await queryClient.refetchQueries({ queryKey: queryKeys.set("notes", "x") });

    await waitFor(() =>
      expect(
        queryClient.getQueryState(queryKeys.set("notes", "x"))?.status,
      ).toBe("error"),
    );
    expect(result.current.status).toBe("found");
  });

  it("finds the root through its set-relative path", async () => {
    declareSet("notes", NOTES_SET);
    const root = notesRoot("x");
    listing([root]);
    serveSet(setX);

    expect(await foundDocument(member("notes", "x", "index.md"))).toEqual({
      path: root.path,
      relPath: root.relPath,
      title: root.title,
      frontmatter: root.frontmatter,
      frontmatterState: root.frontmatterState,
      etag: root.etag,
      size: root.size,
    });
  });

  it.each([
    ["an asset path", "a/x.png"],
    ["a directory", "a/b"],
    ["an unknown member", "a/b/c/other.md"],
  ])("reports %s as a member missing from its set", async (_, memberPath) => {
    declareSet("notes", NOTES_SET);
    const root = notesRoot("x");
    listing([root]);
    serveSet(setX);

    expect(await settledStatus(member("notes", "x", memberPath))).toEqual({
      status: "missing",
      missing: { names: "member", memberPath, set: root },
    });
  });

  it("reports an unknown set as a missing document", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x")]);
    serveSet(setX);

    expect(await settledStatus(member("notes", "zzz", "a/b/c/doc.md"))).toEqual(
      {
        status: "missing",
        missing: { names: "document", documentId: "zzz" },
      },
    );
  });

  it("reports the whole path missing beneath a non-set document", async () => {
    declareNoSets();
    listing([makeIndexEntry({ type: "plans", relPath: "meta/plans/foo.md" })]);
    const set = serveSet(setX);

    expect(await settledStatus(member("plans", "foo", "x"))).toEqual({
      status: "missing",
      missing: { names: "path", path: "foo/x" },
    });
    expect(set).not.toHaveBeenCalled();
  });

  it("is resolving while the set is still loading", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x")]);
    let deliverSet: (set: SetResponse) => void = () => {};
    const set = vi
      .spyOn(fetchModule, "fetchSet")
      .mockImplementation(
        () => new Promise((resolve) => (deliverSet = resolve)),
      );
    const statuses: string[] = [];
    const { result } = renderLookup(member("notes", "x", "a/b/c/doc.md"));
    await waitFor(() => expect(set).toHaveBeenCalled());
    statuses.push(result.current.status);

    deliverSet(setX);
    await waitFor(() => expect(result.current.status).toBe("found"));
    expect(statuses).toEqual(["resolving"]);
  });

  it("reports a set that has vanished from the server as missing", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockRejectedValue(
      new fetchModule.FetchError(404, "GET /api/sets/notes/x: 404"),
    );

    expect(await settledStatus(member("notes", "x", "a/b/c/doc.md"))).toEqual({
      status: "missing",
      missing: { names: "document", documentId: "x" },
    });
  });

  it("reports a member as unreadable while the types are unreadable", async () => {
    const typesFailure = new Error("types-boom");
    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(typesFailure);
    listing([notesRoot("x")]);
    serveSet(setX);

    expect(await settledStatus(member("notes", "x", "a/b/c/doc.md"))).toEqual({
      status: "unreadable",
      error: typesFailure,
    });
  });

  it("reports a set failure other than 404 as unreadable", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x")]);
    const failure = new fetchModule.FetchError(
      500,
      "GET /api/sets/notes/x: 500",
    );
    vi.spyOn(fetchModule, "fetchSet").mockRejectedValue(failure);

    expect(await settledStatus(member("notes", "x", "a/b/c/doc.md"))).toEqual({
      status: "unreadable",
      error: failure,
    });
  });

  it("reports a member missing once a refetched set no longer lists it", async () => {
    declareSet("notes", NOTES_SET);
    listing([notesRoot("x")]);
    serveSet(setX);
    const { result, queryClient } = renderLookup(
      member("notes", "x", "a/b/c/doc.md"),
    );
    await waitFor(() => expect(result.current.status).toBe("found"));

    serveSet(notesSet("x", []));
    await queryClient.refetchQueries({ queryKey: queryKeys.set("notes", "x") });

    await waitFor(() =>
      expect(result.current).toEqual({
        status: "missing",
        missing: {
          names: "member",
          memberPath: "a/b/c/doc.md",
          set: notesRoot("x"),
        },
      }),
    );
  });
});

describe("setToRead", () => {
  const root = notesRoot("x");
  const address = member("notes", "x", "a/b/c/doc.md");

  it("setToRead names the set of a member address whose root has resolved, and nothing otherwise", () => {
    expect(
      setToRead(address, {
        status: "listed",
        setDeclaration: NOTES_SET,
        entry: root,
      }),
    ).toEqual({ type: "notes", setId: "x", root });

    expect(
      setToRead(listed("notes", "x"), {
        status: "listed",
        setDeclaration: NOTES_SET,
        entry: root,
      }),
    ).toBeUndefined();
    expect(setToRead(undefined, { status: "resolving" })).toBeUndefined();
    expect(setToRead(address, { status: "resolving" })).toBeUndefined();
    expect(
      setToRead(address, { status: "unreadable", error: new Error("boom") }),
    ).toBeUndefined();
    expect(
      setToRead(address, {
        status: "listed",
        setDeclaration: null,
        entry: root,
      }),
    ).toBeUndefined();
    expect(
      setToRead(address, {
        status: "listed",
        setDeclaration: NOTES_SET,
        entry: undefined,
      }),
    ).toBeUndefined();
    expect(
      setToRead(address, {
        status: "listed",
        setDeclaration: NOTES_SET,
        entry: { ...root, setId: null },
      }),
    ).toBeUndefined();
  });
});
