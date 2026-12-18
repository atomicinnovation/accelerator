import { type QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { declareSet, serveSetViews } from "../test/doc-types";
import {
  documentInSet,
  notesRoot,
  PAGED_NOTES_SET,
  pagedNotesSet,
  pageViewHref,
  plainNotesSet,
} from "../test/notes-set";
import * as fetchModule from "./fetch";
import type { LibraryAddress } from "./library-document-address";
import { createQueryClient } from "./query-client";
import { queryKeys } from "./query-keys";
import contract from "./testing/server-contract.json";
import type { SetPageDocument } from "./types";
import { useSetPage } from "./use-set-page";

const PAGE = contract.topicPage as SetPageDocument;
const SET_X = pagedNotesSet("x", [documentInSet("brief.md")]);

const setUrl: LibraryAddress = {
  names: "listed-document",
  type: "notes",
  documentId: "x",
};

function renderLookup(
  address: LibraryAddress,
  client: QueryClient = createQueryClient({ retry: false }),
) {
  const wrapper = ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return {
    ...renderHook(() => useSetPage(address).lookup, { wrapper }),
    client,
  };
}

function failWith(status: number) {
  return () => Promise.reject(new fetchModule.FetchError(status, "failed"));
}

describe("useSetPage", () => {
  beforeEach(() => {
    declareSet("notes", PAGED_NOTES_SET);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(SET_X);
    serveSetViews({ [pageViewHref("x")]: PAGE });
  });

  it("presents a set's page on the set's own URL", async () => {
    const { result } = renderLookup(setUrl);

    await waitFor(() =>
      expect(result.current).toEqual({
        status: "presented",
        set: SET_X,
        page: PAGE,
        memberPath: null,
        setStanding: "current",
        pageStanding: "current",
      }),
    );
  });

  it("carries the member path of a member URL", async () => {
    const { result } = renderLookup({
      names: "set-member",
      type: "notes",
      setId: "x",
      memberPath: "brief.md",
    });

    await waitFor(() => expect(result.current.status).toBe("presented"));
    expect(result.current).toMatchObject({ memberPath: "brief.md" });
  });

  it("lists a set with no view", async () => {
    const plain = plainNotesSet("x", [documentInSet("brief.md")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(plain);
    const view = vi.spyOn(fetchModule, "fetchSetView");

    const { result } = renderLookup(setUrl);

    await waitFor(() =>
      expect(result.current).toEqual({
        status: "listing",
        set: plain,
        memberPath: null,
        setStanding: "current",
      }),
    );
    expect(view).not.toHaveBeenCalled();
  });

  it("is missing a set the listing does not hold", async () => {
    const { result } = renderLookup({ ...setUrl, documentId: "unknown" });

    await waitFor(() =>
      expect(result.current).toEqual({
        status: "missing",
        missing: { names: "document", documentId: "unknown" },
      }),
    );
  });

  it("resolves, never missing, while an invalidated listing lacking the set refetches", async () => {
    const client = createQueryClient({ retry: false });
    client.setQueryData(queryKeys.docs("notes"), []);
    void client.invalidateQueries({ queryKey: queryKeys.docs("notes") });
    let releaseListing: (() => void) | undefined;
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation(
      () =>
        new Promise((resolve) => {
          releaseListing = () => resolve([notesRoot("x")]);
        }),
    );
    const seen: string[] = [];

    const { result } = renderLookup(setUrl, client);
    seen.push(result.current.status);
    await waitFor(() => expect(releaseListing).toBeDefined());
    seen.push(result.current.status);
    releaseListing?.();

    await waitFor(() => expect(result.current.status).toBe("presented"));
    expect(seen).not.toContain("missing");
  });

  it("is unreadable when the set request fails with nothing cached", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockImplementation(failWith(500));

    const { result } = renderLookup(setUrl);

    await waitFor(() => expect(result.current.status).toBe("unreadable"));
  });

  it("is unreadable when the view request fails with nothing cached", async () => {
    vi.spyOn(fetchModule, "fetchSetView").mockImplementation(failWith(500));

    const { result } = renderLookup(setUrl);

    await waitFor(() => expect(result.current.status).toBe("unreadable"));
  });

  it("keeps a cached page when its refetch fails", async () => {
    const { result, client } = renderLookup(setUrl);
    await waitFor(() => expect(result.current.status).toBe("presented"));
    vi.spyOn(fetchModule, "fetchSetView").mockImplementation(failWith(500));

    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });

    await waitFor(() =>
      expect(result.current).toMatchObject({
        status: "presented",
        page: PAGE,
        pageStanding: "failed",
      }),
    );
  });

  it("is missing at once when the set request answers 404 over a cached set", async () => {
    const { result, client } = renderLookup(setUrl);
    await waitFor(() => expect(result.current.status).toBe("presented"));
    vi.spyOn(fetchModule, "fetchSet").mockImplementation(failWith(404));

    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });

    await waitFor(() =>
      expect(result.current).toEqual({
        status: "missing",
        missing: { names: "document", documentId: "x" },
      }),
    );
  });
});
