import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import type React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../api/fetch";
import type { LibraryAddress } from "../../api/library-document-address";
import type { DocTypeKey, IndexEntry } from "../../api/types";
import { dispatchSseEvent } from "../../api/use-doc-events";
import { declareNoSets, declareSet } from "../../test/doc-types";
import {
  documentInSet,
  NOTES_SET,
  notesRoot,
  notesSet,
} from "../../test/notes-set";
import { MemoryRouter } from "../../test/router-helpers";
import { LibraryDocView } from "./LibraryDocView";

const planEntry: IndexEntry = {
  type: "plans",
  path: "/p/meta/plans/2026-01-01-foo.md",
  relPath: "meta/plans/2026-01-01-foo.md",
  slug: "foo",
  documentId: "2026-01-01-foo",
  frontmatterId: null,
  workItemId: null,
  workItemKey: null,
  draft: false,
  title: "Foo Plan",
  frontmatter: {},
  frontmatterState: "parsed",
  workItemRefs: [],
  mtimeMs: 0,
  size: 0,
  etag: "sha256-a",
  bodyPreview: "",
  completeness: null,
  linkedCount: 0,
  clusterKey: null,
  setId: null,
  setRelativePath: null,
};

const reviewEntry: IndexEntry = {
  ...planEntry,
  type: "plan-reviews",
  relPath: "meta/reviews/plans/2026-01-01-foo-review-1.md",
  title: "Foo review",
};

function listedDocument(type: DocTypeKey, documentId: string): LibraryAddress {
  return { names: "listed-document", type, documentId };
}

function buildQueryClient(): QueryClient {
  // Disable retries so rejected fetches surface fast; default
  // gcTime keeps inactive queries cached — load-bearing for Test B.
  return new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
}

function makeWrapper(qc: QueryClient) {
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={qc}>
        <MemoryRouter>{children}</MemoryRouter>
      </QueryClientProvider>
    );
  };
}

describe("LibraryDocView smoke", () => {
  // useDocCluster fires fetchLifecycleClusters on the resolved-document
  // branch; default it to an empty list so these SSE-refetch smoke tests
  // never reach a real /api/lifecycle fetch.
  beforeEach(() => {
    vi.spyOn(fetchModule, "fetchLifecycleClusters").mockResolvedValue([]);
    declareNoSets();
  });

  // ── Step 7.2a ────────────────────────────────────────────────────────
  it("active refetch re-renders the DOM after SSE doc-changed", async () => {
    const qc = buildQueryClient();
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) => {
      if (type === "plans") return Promise.resolve([planEntry]);
      return Promise.resolve([]);
    });
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    const fetchRelated = vi.spyOn(fetchModule, "fetchRelated");
    fetchRelated.mockResolvedValueOnce({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [reviewEntry],
    });
    fetchRelated.mockResolvedValueOnce({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });

    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: makeWrapper(qc),
      },
    );
    // Option B: the inbound review surfaces as a single declared-tagged row.
    expect(
      await screen.findByRole("link", { name: "Foo review" }),
    ).toBeInTheDocument();
    expect(fetchRelated).toHaveBeenCalledTimes(1);

    // Dispatch a doc-changed event while the view is still mounted.
    dispatchSseEvent(
      {
        type: "doc-changed",
        action: "edited",
        docType: "plan-reviews",
        path: "meta/reviews/plans/2026-01-01-foo-review-1.md",
        etag: "sha256-new",
        timestamp: "2026-05-13T00:00:00Z",
      },
      qc,
    );

    await waitFor(() => expect(fetchRelated).toHaveBeenCalledTimes(2));
    await waitFor(() => {
      expect(screen.queryByRole("link", { name: "Foo review" })).toBeNull();
    });
  });

  // ── Step 7.2b ────────────────────────────────────────────────────────
  it("inactive cached query refetches on remount after SSE invalidation", async () => {
    const qc = buildQueryClient();
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) => {
      if (type === "plans") return Promise.resolve([planEntry]);
      return Promise.resolve([]);
    });
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    const fetchRelated = vi.spyOn(fetchModule, "fetchRelated");
    fetchRelated.mockResolvedValueOnce({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [reviewEntry],
    });
    fetchRelated.mockResolvedValueOnce({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });

    // First mount — observe inbound review present.
    const first = render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      { wrapper: makeWrapper(qc) },
    );
    expect(
      await screen.findByRole("link", { name: "Foo review" }),
    ).toBeInTheDocument();

    // Unmount — query becomes inactive but stays cached per gcTime.
    first.unmount();

    // Dispatch SSE event while unmounted — refetchType: 'all' triggers
    // a refetch on the inactive cached query.
    dispatchSseEvent(
      {
        type: "doc-changed",
        action: "edited",
        docType: "plan-reviews",
        path: "meta/reviews/plans/2026-01-01-foo-review-1.md",
        etag: "sha256-new",
        timestamp: "2026-05-13T00:00:00Z",
      },
      qc,
    );

    await waitFor(() => expect(fetchRelated).toHaveBeenCalledTimes(2));

    // Remount — DOM must reflect the *new* (empty) response on first
    // paint. Without refetchType: 'all', the cache would still hold
    // the original response and the heading would briefly reappear.
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: makeWrapper(qc),
      },
    );

    // Wait for any settled "Loading…" to clear, then assert the
    // Referenced by group never appears.
    await screen.findByText("Foo Plan");
    await waitFor(() => {
      expect(screen.queryByRole("link", { name: "Foo review" })).toBeNull();
    });
  });
});

describe("LibraryDocView smoke for a set member", () => {
  const MEMBER_REL_PATH = "meta/notes/x/a/b/c/doc.md";
  const openMember: LibraryAddress = {
    names: "set-member",
    type: "notes",
    setId: "x",
    memberPath: "a/b/c/doc.md",
  };

  beforeEach(() => {
    vi.spyOn(fetchModule, "fetchLifecycleClusters").mockResolvedValue([]);
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    declareSet("notes", NOTES_SET);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      notesSet("x", [documentInSet("a/b/c/doc.md", { title: "Deep doc" })]),
    );
  });

  function memberChanged(qc: QueryClient, action: "edited" | "deleted") {
    dispatchSseEvent(
      {
        type: "doc-changed",
        action,
        docType: "notes",
        path: MEMBER_REL_PATH,
        etag: "sha256-new",
        timestamp: "2026-05-13T00:00:00Z",
      },
      qc,
    );
  }

  it("refreshes an open member's body on its doc-changed event without a reload", async () => {
    const qc = buildQueryClient();
    vi.spyOn(fetchModule, "fetchDocContent")
      .mockResolvedValueOnce({ content: "First body.", etag: "e1" })
      .mockResolvedValueOnce({ content: "Second body.", etag: "e2" });
    render(<LibraryDocView address={openMember} />, {
      wrapper: makeWrapper(qc),
    });
    expect(await screen.findByText("First body.")).toBeInTheDocument();

    memberChanged(qc, "edited");

    expect(await screen.findByText("Second body.")).toBeInTheDocument();
    expect(fetchModule.fetchDocContent).toHaveBeenLastCalledWith(
      MEMBER_REL_PATH,
    );
  });

  it("shows not-found without a reload once an open member is deleted", async () => {
    const qc = buildQueryClient();
    vi.spyOn(fetchModule, "fetchDocContent")
      .mockResolvedValueOnce({ content: "First body.", etag: "e1" })
      .mockRejectedValue(
        new fetchModule.FetchError(
          404,
          `GET /api/docs/${MEMBER_REL_PATH}: 404`,
        ),
      );
    render(<LibraryDocView address={openMember} />, {
      wrapper: makeWrapper(qc),
    });
    expect(await screen.findByText("First body.")).toBeInTheDocument();

    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(notesSet("x", []));
    memberChanged(qc, "deleted");

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { level: 1, name: /Document not found/i }),
      ).toBeInTheDocument();
      expect(screen.getByTestId("not-found-body")).toHaveTextContent(
        "a/b/c/doc.md",
      );
    });
    await waitFor(() => expect(qc.isFetching()).toBe(0));
    expect(
      screen.getByRole("heading", { level: 1, name: /Document not found/i }),
    ).toBeInTheDocument();
  });
});
