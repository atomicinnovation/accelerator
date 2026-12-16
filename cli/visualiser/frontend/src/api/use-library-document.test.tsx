import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { describe, expect, it, vi } from "vitest";
import { declareNoSets, declareSet } from "../test/doc-types";
import * as fetchModule from "./fetch";
import type { LibraryAddress } from "./library-document-address";
import { queryKeys } from "./query-keys";
import { makeIndexEntry } from "./test-fixtures";
import type { DocTypeKey, DocTypeSet, IndexEntry } from "./types";
import { useLibraryDocument } from "./use-library-document";

const TOPIC_RESEARCH_SET: DocTypeSet = {
  root: "manifest.md",
  documentSlots: ["findings/*.md"],
  assetSlots: [],
  presentation: "set-page",
};

const NOTES_SET: DocTypeSet = {
  root: "index.md",
  documentSlots: ["a/b/c/*.md"],
  assetSlots: ["a/*.png"],
  presentation: "entry-point",
};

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

function never<T>(): Promise<T> {
  return new Promise(() => {});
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
    });
  });

  it("reports missing without an address", async () => {
    declareNoSets();
    const docs = listing([plan]);

    expect(await settledStatus(undefined)).toEqual({ status: "missing" });
    expect(docs).not.toHaveBeenCalled();
  });

  it("reports the listing failure or the types failure as unreadable", async () => {
    const listingFailure = new Error("list-boom");
    declareNoSets();
    vi.spyOn(fetchModule, "fetchDocs").mockRejectedValue(listingFailure);
    expect(await settledStatus(listed("plans", "PP-1"))).toEqual({
      status: "unreadable",
      error: listingFailure,
    });

    const typesFailure = new Error("types-boom");
    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(typesFailure);
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation(never);
    expect(await settledStatus(listed("plans", "PP-1"))).toEqual({
      status: "unreadable",
      error: typesFailure,
    });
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
