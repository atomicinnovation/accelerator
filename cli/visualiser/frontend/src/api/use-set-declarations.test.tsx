import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { describe, expect, it, vi } from "vitest";
import { declareNoSets, declareSet } from "../test/doc-types";
import * as fetchModule from "./fetch";
import { queryKeys } from "./query-keys";
import type { DocTypeSet } from "./types";
import { useSetDeclarations } from "./use-set-declarations";

const NOTES_SET: DocTypeSet = {
  root: "index.md",
  documentSlots: ["a/b/c/*.md"],
  assetSlots: ["a/*.png"],
  presentation: "entry-point",
};

function renderWithQueryClient(queryClient = newQueryClient()) {
  function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  }
  return {
    queryClient,
    ...renderHook(() => useSetDeclarations(), { wrapper: Wrapper }),
  };
}

function newQueryClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false } } });
}

describe("useSetDeclarations", () => {
  it("reports the declaration a type carries", async () => {
    declareSet("notes", NOTES_SET);
    const { result } = renderWithQueryClient();

    await waitFor(() => expect(result.current.status).toBe("known"));
    if (result.current.status !== "known") throw new Error("unreachable");
    expect(result.current.setDeclarationOf("notes")).toEqual(NOTES_SET);
  });

  it("reports null for a type that declares no set", async () => {
    declareNoSets();
    const { result } = renderWithQueryClient();

    await waitFor(() => expect(result.current.status).toBe("known"));
    if (result.current.status !== "known") throw new Error("unreachable");
    expect(result.current.setDeclarationOf("plans")).toBeNull();
  });

  it("is pending until the types arrive", () => {
    vi.spyOn(fetchModule, "fetchTypes").mockImplementation(
      () => new Promise(() => {}),
    );
    const { result } = renderWithQueryClient();

    expect(result.current).toEqual({ status: "pending" });
  });

  it("surfaces a types failure", async () => {
    const failure = new Error("types-boom");
    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(failure);
    const { result } = renderWithQueryClient();

    await waitFor(() =>
      expect(result.current).toEqual({ status: "unreadable", error: failure }),
    );
  });

  it("keeps the declarations it has when a refetch fails", async () => {
    declareSet("notes", NOTES_SET);
    const { result, queryClient } = renderWithQueryClient();
    await waitFor(() => expect(result.current.status).toBe("known"));

    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(new Error("later"));
    await queryClient.refetchQueries({ queryKey: queryKeys.types() });

    await waitFor(() =>
      expect(queryClient.getQueryState(queryKeys.types())?.status).toBe(
        "error",
      ),
    );
    if (result.current.status !== "known") throw new Error("still known");
    expect(result.current.setDeclarationOf("notes")).toEqual(NOTES_SET);
  });
});
