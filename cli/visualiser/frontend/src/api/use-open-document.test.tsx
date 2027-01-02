import { type QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { declareSet, serveSetViews } from "../test/doc-types";
import {
  documentInSet,
  notesRoot,
  PAGED_NOTES_SET,
  pagedNotesSet,
  pageViewHref,
} from "../test/notes-set";
import * as fetchModule from "./fetch";
import type { LibraryAddress } from "./library-document-address";
import { createQueryClient } from "./query-client";
import { queryKeys } from "./query-keys";
import contract from "./testing/server-contract.json";
import type { SetPageDocument } from "./types";
import { useOpenDocument } from "./use-open-document";

const PAGE = contract.topicPage as SetPageDocument;
const URL_ID = "x";
const SETTLED_ID = "x-settled";
const SET = pagedNotesSet(SETTLED_ID, [
  documentInSet("brief.md"),
  documentInSet("findings/a.md"),
]);
const BRIEF = `meta/notes/${SETTLED_ID}/brief.md`;
const SIBLING = `meta/notes/${SETTLED_ID}/findings/a.md`;

const briefAddress: LibraryAddress = {
  names: "set-member",
  type: "notes",
  setId: URL_ID,
  memberPath: "brief.md",
};

const failure = () => new fetchModule.FetchError(500, "failed");

function renderOpenDocument(address: LibraryAddress) {
  const client: QueryClient = createQueryClient({ retry: false });
  const wrapper = ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return {
    ...renderHook(() => useOpenDocument(address), { wrapper }),
    client,
  };
}

describe("useOpenDocument's way back to the set", () => {
  beforeEach(() => {
    declareSet("notes", PAGED_NOTES_SET);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      notesRoot(URL_ID, { setId: SETTLED_ID }),
    ]);
    serveSetViews({ [pageViewHref(SETTLED_ID)]: PAGE });
  });

  it("reads a failed set again under the id it settled on, not the id in the URL", async () => {
    const fetchSet = vi
      .spyOn(fetchModule, "fetchSet")
      .mockRejectedValueOnce(failure())
      .mockResolvedValue(SET);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "a brief",
      etag: "e1",
    });
    const { result } = renderOpenDocument(briefAddress);
    await waitFor(() =>
      expect(result.current.lookup.status).toBe("unreadable"),
    );

    act(() => result.current.releaseDefault());

    await waitFor(() => expect(result.current.lookup.status).toBe("presented"));
    expect(fetchSet).toHaveBeenCalledTimes(2);
    expect(fetchSet).toHaveBeenLastCalledWith("notes", SETTLED_ID);
  });

  it("reads the open member's failed body again, and leaves a cached sibling body alone", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(SET);
    const fetchDocContent = vi
      .spyOn(fetchModule, "fetchDocContent")
      .mockRejectedValueOnce(failure())
      .mockResolvedValue({ content: "a brief", etag: "e1" });
    const { result, client } = renderOpenDocument(briefAddress);
    client.setQueryData(queryKeys.docContent(SIBLING), {
      content: "a finding",
      etag: "e2",
    });
    await waitFor(() => expect(result.current.body.standing).toBe("failed"));

    act(() => result.current.releaseDefault());

    await waitFor(() => expect(result.current.body.standing).toBe("current"));
    expect(fetchDocContent.mock.calls.map(([path]) => path)).toEqual([
      BRIEF,
      BRIEF,
    ]);
  });
});
