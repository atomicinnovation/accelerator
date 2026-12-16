import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { describe, expect, it, vi } from "vitest";
import { declareSet } from "../test/doc-types";
import { NOTES_SET } from "../test/notes-set";
import * as fetchModule from "./fetch";
import type { LibraryDocument } from "./library-document-address";
import { queryKeys } from "./query-keys";
import { useLibraryLink } from "./use-library-link";

const MEMBER: LibraryDocument = {
  type: "notes",
  id: "x",
  relPath: "meta/notes/x/a/b/c/doc.md",
  setId: "x",
  setRelativePath: "a/b/c/doc.md",
};

const LINK_BY_ID = {
  to: "/library/$type/$documentId",
  params: { type: "notes", documentId: "x" },
};

function renderLinkHook() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  }
  return {
    queryClient,
    ...renderHook(() => useLibraryLink(), { wrapper: Wrapper }),
  };
}

describe("useLibraryLink", () => {
  it("links a member once the declarations arrive", async () => {
    declareSet("notes", NOTES_SET);
    const { result } = renderLinkHook();

    await waitFor(() =>
      expect(result.current(MEMBER)).toEqual({
        to: "/library/$type/$documentId/$",
        params: { type: "notes", documentId: "x", _splat: "a/b/c/doc.md" },
      }),
    );
  });

  it("links by id while the declarations are pending", () => {
    vi.spyOn(fetchModule, "fetchTypes").mockImplementation(
      () => new Promise(() => {}),
    );
    const { result } = renderLinkHook();

    expect(result.current(MEMBER)).toEqual(LINK_BY_ID);
  });

  it("links by id when the declarations cannot be read", async () => {
    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(new Error("boom"));
    const { result, queryClient } = renderLinkHook();

    await waitFor(() =>
      expect(queryClient.getQueryState(queryKeys.types())?.status).toBe(
        "error",
      ),
    );
    expect(result.current(MEMBER)).toEqual(LINK_BY_ID);
  });
});
