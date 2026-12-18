import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { render, screen, waitFor, within } from "@testing-library/react";
import type React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../api/fetch";
import type { LibraryAddress } from "../../api/library-document-address";
import { libraryHref, libraryLink } from "../../api/library-document-address";
import { createQueryClient } from "../../api/query-client";
import { queryKeys } from "../../api/query-keys";
import { makeIndexEntry, makeLifecycleCluster } from "../../api/test-fixtures";
import type { DocTypeKey, IndexEntry } from "../../api/types";
import { dispatchSseEvent } from "../../api/use-doc-events";
import { buildWikiLinkIndex, resolveWikiLink } from "../../api/wiki-links";
import { routerOptions } from "../../router";
import {
  declareNoSets,
  declareSet,
  declareSets,
  TEST_RAMP,
  TOPIC_RESEARCH_SET,
  typesDeclaring,
  withTestRamp,
} from "../../test/doc-types";
import {
  assetInSet,
  documentInSet,
  NOTES_SET,
  notesRoot,
  notesSet,
} from "../../test/notes-set";
import {
  MemoryRouter,
  renderWithRouterAndQueryAt,
} from "../../test/router-helpers";
import { LibraryDocView } from "./LibraryDocView";

const mockEntry: IndexEntry = {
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
  frontmatter: { status: "draft" },
  frontmatterState: "parsed",
  workItemRefs: [],
  mtimeMs: 1_700_000_000_000,
  size: 100,
  etag: "sha256-a",
  bodyPreview: "",
  completeness: null,
  linkedCount: 0,
  clusterKey: null,
  setId: null,
  setRelativePath: null,
};

function listedDocument(type: DocTypeKey, documentId: string): LibraryAddress {
  return { names: "listed-document", type, documentId };
}

function Wrapper({ children }: { children: React.ReactNode }) {
  // Disable retries in tests so rejected fetches surface as error state
  // immediately instead of re-firing the mock and slowing the suite.
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe("LibraryDocView", () => {
  // Wiring useDocCluster into the view makes every resolved-document test
  // call fetchLifecycleClusters. Default it to an empty list (no matching
  // cluster) so the suite never hits a real /api/lifecycle fetch; the
  // cluster-present/error tests override this inside the test body.
  // (restoreMocks: true resets spies per test, so this must re-run here.)
  beforeEach(() => {
    vi.spyOn(fetchModule, "fetchLifecycleClusters").mockResolvedValue([]);
    declareNoSets();
  });

  it("renders the doc title", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    // Use content that doesn't repeat the title to avoid duplicate h1s in DOM
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body text.",
      etag: '"sha256-a"',
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(await screen.findByText("Foo Plan")).toBeInTheDocument();
  });

  it.each([
    ["id", "2026-01-01-foo-plan"],
    ["slug", "foo"],
    ["filename stem", "2026-01-01-foo"],
  ])("opens a document addressed by its %s", async (_, documentId) => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      { ...mockEntry, documentId: "2026-01-01-foo-plan" },
    ]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body text.",
      etag: '"sha256-a"',
    });
    renderWithRouterAndQueryAt(
      <LibraryDocView />,
      `/library/plans/${documentId}`,
    );
    expect(await screen.findByText("Foo Plan")).toBeInTheDocument();
  });

  it("opens a document whose id has reserved characters at its library href", async () => {
    const plan: IndexEntry = { ...mockEntry, documentId: "a b?c#d/e%f" };
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([plan]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body text.",
      etag: '"sha256-a"',
    });

    renderWithRouterAndQueryAt(
      <LibraryDocView />,
      libraryHref(libraryLink(plan)),
    );

    expect(await screen.findByText("Foo Plan")).toBeInTheDocument();
  });

  it("opens a decision at the address its wiki link gives", async () => {
    const decision: IndexEntry = {
      ...mockEntry,
      type: "decisions",
      path: "/p/meta/decisions/ADR-0067-baz.md",
      relPath: "meta/decisions/ADR-0067-baz.md",
      slug: "baz",
      documentId: "ADR-0067",
      title: "Baz decision",
      frontmatter: { adr_id: "ADR-0067" },
    };
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) =>
      Promise.resolve(type === "decisions" ? [decision] : []),
    );
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body text.",
      etag: '"sha256-a"',
    });
    const href = resolveWikiLink(
      "ADR",
      "0067",
      buildWikiLinkIndex([decision], []),
    )?.href;

    renderWithRouterAndQueryAt(<LibraryDocView />, href);

    expect(await screen.findByText("Baz decision")).toBeInTheDocument();
  });

  it("renders frontmatter chips", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# Title",
      etag: '"sha256-a"',
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    // 'draft' appears both in the chip strip and in the FrontmatterTable.
    expect((await screen.findAllByText("draft")).length).toBeGreaterThan(0);
  });

  it("renders the markdown body", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# Foo Plan\nBody text here.",
      etag: '"sha256-a"',
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(await screen.findByText("Body text here.")).toBeInTheDocument();
  });

  it("renders the not-found surface when the slug does not match any entry", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    render(
      <LibraryDocView address={listedDocument("plans", "nonexistent")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Document not found/i,
      }),
    ).toBeInTheDocument();
    // The new surface, not the old inline `Document not found.` paragraph.
    expect(screen.queryByText("Document not found.")).toBeNull();
    expect(
      screen
        .getByRole("link", { name: /Back to library/i })
        .getAttribute("href"),
    ).toBe("/library");
  });

  it("renders the not-found surface naming the document when its body is gone", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockRejectedValue(
      new fetchModule.FetchError(404, "GET /api/docs/plans/foo.md: 404"),
    );
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      { wrapper: Wrapper },
    );
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Document not found/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("not-found-body")).toHaveTextContent(
      "2026-01-01-foo",
    );
  });

  it("renders Loading while the content fetch is pending", async () => {
    // fetchDocs resolves so the entry is found, but fetchDocContent never
    // resolves — keeps the component in isLoading state indefinitely.
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockImplementation(
      () =>
        new Promise(() => {
          /* pending forever */
        }),
    );
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect((await screen.findAllByText(/Loading…/i)).length).toBeGreaterThan(0);
  });

  it("renders the load-error surface (no suggestions) when fetchDocs rejects", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockRejectedValue(
      new Error("list-boom"),
    );
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Something went wrong loading this document/i,
      }),
    ).toBeInTheDocument();
    // A fetch failure is not a missing document — no suggestions block.
    expect(screen.queryByRole("heading", { name: /Did you mean/i })).toBeNull();
    expect(
      screen.getByRole("link", { name: /Back to library/i }),
    ).toBeInTheDocument();
  });

  it("renders the load-error surface with the content error when fetchDocContent rejects", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockRejectedValue(
      new Error("content-boom-distinct"),
    );
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Something went wrong loading this document/i,
      }),
    ).toBeInTheDocument();
    // The content rejection's own message is threaded through (not the list
    // error) — confirms errorMessage(content.error) for this branch.
    expect(screen.getByRole("alert")).toHaveTextContent(
      "content-boom-distinct",
    );
    expect(screen.queryByRole("heading", { name: /Did you mean/i })).toBeNull();
  });

  it("matches a null-slug entry by its relPath stem; falls to the 404 otherwise", async () => {
    const nullSlugEntry: IndexEntry = {
      ...mockEntry,
      slug: null,
      relPath: "meta/plans/2026-01-01-foo.md",
    };
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([nullSlugEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body text.",
      etag: '"sha256-a"',
    });
    // A matching null-slug entry resolves as a found document.
    const { unmount } = render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      { wrapper: Wrapper },
    );
    expect(await screen.findByText("Foo Plan")).toBeInTheDocument();
    unmount();

    // A non-matching slug under the same null-slug list falls to the 404.
    render(
      <LibraryDocView address={listedDocument("plans", "no-such-slug")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Document not found/i,
      }),
    ).toBeInTheDocument();
  });

  it("explains that documents share the id in the URL", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      {
        ...mockEntry,
        relPath: "meta/plans/original.md",
        documentId: "original",
        frontmatterId: "the-plan",
      },
      {
        ...mockEntry,
        relPath: "meta/plans/copy.md",
        documentId: "copy",
        frontmatterId: "the-plan",
      },
    ]);

    render(<LibraryDocView address={listedDocument("plans", "the-plan")} />, {
      wrapper: Wrapper,
    });

    expect(
      await screen.findByRole("heading", { level: 1, name: "Id is shared" }),
    ).toBeInTheDocument();
  });

  // ── Step 6.6 ──────────────────────────────────────────────────────────
  it("fetches related on mount and renders an inbound declared row when present", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    const review: IndexEntry = {
      ...mockEntry,
      type: "plan-reviews",
      path: "/p/meta/reviews/plans/2026-01-01-foo-review-1.md",
      relPath: "meta/reviews/plans/2026-01-01-foo-review-1.md",
      title: "Foo review",
    };
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [review],
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    // Option B: the inbound entry renders as a single declared-tagged row.
    const link = await screen.findByRole("link", { name: "Foo review" });
    expect(link).toBeInTheDocument();
    expect(screen.getByText("(declared)")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 4 })).toBeNull();
  });

  // ── Step 6.6b ─────────────────────────────────────────────────────────
  it("renders error path with role=alert when fetchRelated fails", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockRejectedValue(
      new Error("related-boom"),
    );
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(
      await screen.findByText(/Failed to load related artifacts/i),
    ).toBeInTheDocument();
  });

  // ── Step 6.7 ──────────────────────────────────────────────────────────
  it("real wiring resolves wiki-link to anchor when ADR is in cache", async () => {
    const adrEntry: IndexEntry = {
      ...mockEntry,
      type: "decisions",
      relPath: "meta/decisions/ADR-0001-example.md",
      documentId: "ADR-0001",
      title: "Example decision",
      frontmatter: { adr_id: "ADR-0001" },
    };
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) => {
      if (type === "decisions") return Promise.resolve([adrEntry]);
      if (type === "plans") return Promise.resolve([mockEntry]);
      return Promise.resolve([]);
    });
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Reference: [[ADR-0001]] in body.",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    const link = await screen.findByRole("link", { name: "Example decision" });
    expect(link.getAttribute("href")).toBe("/library/decisions/ADR-0001");
    expect(link.getAttribute("title")).toBe("[[ADR-0001]]");
  });

  // ── Step 6.8 ──────────────────────────────────────────────────────────
  it("renders unresolved-wiki-link span when ADR is not in cache after settle", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) => {
      // Both decisions and work items settle as empty arrays — resolver
      // moves from kind=pending to kind=unresolved.
      if (type === "plans") return Promise.resolve([mockEntry]);
      return Promise.resolve([]);
    });
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Missing ref: [[ADR-9999]].",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    const { container } = render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      { wrapper: Wrapper },
    );
    // Wait for the pending → unresolved flip after both fetchDocs
    // queries settle. The unresolved span appears once the resolver
    // rotates and MarkdownRenderer re-runs the plugin pipeline.
    const span = await waitFor(() => {
      const el = container.querySelector("span.unresolved-wiki-link");
      if (!el) throw new Error("not yet");
      return el;
    });
    expect(span.textContent).toBe("[[ADR-9999]]");
    expect(span.getAttribute("title")).toBe(
      "No matching ADR found for ID 9999",
    );
  });

  // ── Phase 10.6: Malformed-frontmatter banner ─────────────────────────
  it("renders a malformed-frontmatter banner when entry.frontmatterState is malformed", async () => {
    const malformedEntry: IndexEntry = {
      ...mockEntry,
      frontmatterState: "malformed",
    };
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([malformedEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# body",
      etag: '"sha256-a"',
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    const banner = await screen.findByLabelText(/metadata header/i);
    expect(banner).toHaveTextContent(
      /We couldn.t read this document.s metadata header/i,
    );
    expect(banner).not.toHaveAttribute("role", "status");
  });

  it("does not render the malformed banner for parsed or absent state", async () => {
    for (const state of ["parsed", "absent"] as const) {
      const entry: IndexEntry = {
        ...mockEntry,
        relPath: `meta/plans/2026-01-01-${state}.md`,
        frontmatterState: state,
      };
      vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([entry]);
      vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
        content: "# body",
        etag: '"sha256-a"',
      });
      const { unmount } = render(
        <LibraryDocView
          address={listedDocument("plans", `2026-01-01-${state}`)}
        />,
        { wrapper: Wrapper },
      );
      await screen.findByRole("article");
      expect(screen.queryByLabelText(/metadata header/i)).toBeNull();
      unmount();
    }
  });

  // ── Phase 0078: FrontmatterTable integration ─────────────────────────
  it("renders the FrontmatterTable when frontmatterState is parsed", async () => {
    const entry: IndexEntry = {
      ...mockEntry,
      frontmatter: { kind: "story", status: "ready", parent: "" },
      frontmatterState: "parsed",
    };
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([entry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# Body",
      etag: '"sha256-a"',
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    expect(
      await screen.findByLabelText("Document metadata"),
    ).toBeInTheDocument();
  });

  it("does NOT render the FrontmatterTable when frontmatterState is malformed", async () => {
    const entry: IndexEntry = {
      ...mockEntry,
      frontmatter: {},
      frontmatterState: "malformed",
    };
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([entry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# Body",
      etag: '"sha256-a"',
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    await screen.findByLabelText(/metadata header/i);
    expect(screen.queryByLabelText("Document metadata")).toBeNull();
  });

  it("does NOT render the FrontmatterTable when frontmatterState is absent", async () => {
    const entry: IndexEntry = {
      ...mockEntry,
      frontmatter: {},
      frontmatterState: "absent",
    };
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([entry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# Body",
      etag: '"sha256-a"',
    });
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );
    await screen.findByRole("article");
    expect(screen.queryByLabelText("Document metadata")).toBeNull();
  });

  it("strips a leading YAML frontmatter block before rendering the markdown body", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content:
        "---\ntitle: Foo\nstatus: draft\n---\n\n# Body heading\n\nBody text here.",
      etag: '"sha256-a"',
    });
    const { container } = render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      { wrapper: Wrapper },
    );
    // Body still renders.
    expect(await screen.findByText("Body text here.")).toBeInTheDocument();
    // No HR from the trailing `---` of the frontmatter block.
    expect(container.querySelector("article hr")).toBeNull();
    // The setext-H1 collision (title line followed by `---`) is gone — the
    // body markdown contains exactly one h1, sourced from `# Body heading`.
    const h1s = container.querySelectorAll("article h1");
    expect(h1s.length).toBe(1);
    expect(h1s[0].textContent).toBe("Body heading");
  });

  it("linkifies a WORK-ITEM scalar value via the shared resolver (end-to-end)", async () => {
    const referenced: IndexEntry = {
      ...mockEntry,
      type: "work-items",
      relPath: "meta/work/0041-page-wrapper.md",
      slug: "0041-page-wrapper",
      documentId: "0041",
      workItemId: "0041",
      workItemKey: null,
      title: "Page wrapper",
    };
    const subject: IndexEntry = {
      ...mockEntry,
      type: "work-items",
      relPath: "meta/work/0078-detail-page-frontmatter-table.md",
      slug: "0078-detail-page-frontmatter-table",
      workItemId: "0078",
      workItemKey: null,
      frontmatter: { parent: "WORK-ITEM-0041" },
      frontmatterState: "parsed",
    };
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) => {
      if (type === "work-items") return Promise.resolve([subject, referenced]);
      return Promise.resolve([]);
    });
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# Body",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });

    const { container } = render(
      <LibraryDocView
        address={listedDocument(
          "work-items",
          "0078-detail-page-frontmatter-table",
        )}
      />,
      { wrapper: Wrapper },
    );

    await screen.findByLabelText("Document metadata");
    const link = await waitFor(() => {
      const el = container.querySelector('a[href$="/library/work-items/0041"]');
      if (!el) throw new Error("not yet");
      return el;
    });
    expect(link.textContent).toBe("WORK-ITEM-0041");
  });

  it("shows the malformed banner mid-session when docs query refetches with malformed state", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "# body",
      etag: '"sha256-a"',
    });
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    function WrapperWithQC({ children }: { children: React.ReactNode }) {
      return (
        <QueryClientProvider client={qc}>
          <MemoryRouter>{children}</MemoryRouter>
        </QueryClientProvider>
      );
    }
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: WrapperWithQC,
      },
    );
    await screen.findByRole("article");
    expect(screen.queryByLabelText(/metadata header/i)).toBeNull();

    // Simulate: SSE doc-invalid flips entry to malformed on refetch
    const malformedEntry: IndexEntry = {
      ...mockEntry,
      frontmatterState: "malformed",
    };
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([malformedEntry]);
    dispatchSseEvent(
      { type: "doc-invalid", docType: "plans", path: mockEntry.relPath },
      qc,
    );
    await screen.findByLabelText(/metadata header/i);
  });

  // ── 0079: Cluster block ───────────────────────────────────────────────
  it("renders a Cluster section after File when the doc is in a cluster", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    vi.spyOn(fetchModule, "fetchLifecycleClusters").mockResolvedValue([
      makeLifecycleCluster({
        slug: "0001",
        title: "Foo cluster",
        entries: [makeIndexEntry({ path: mockEntry.path })],
      }),
    ]);
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );

    const clusterLink = await screen.findByRole("link", {
      name: /Foo cluster/,
    });
    expect(clusterLink.getAttribute("href")).toBe("/lifecycle/0001");

    // DOM order: Related artifacts → File → Cluster.
    const headings = screen
      .getAllByRole("heading", { level: 3 })
      .map((h) => h.textContent);
    expect(headings).toEqual(["Related artifacts", "File", "Cluster"]);
  });

  it("shows the Cluster heading + Loading while the cluster query is pending", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    vi.spyOn(fetchModule, "fetchLifecycleClusters").mockImplementation(
      () =>
        new Promise(() => {
          /* pending forever */
        }),
    );
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );

    // The section shell does not vanish: heading + a loading state show.
    const clusterHeading = await screen.findByRole("heading", {
      name: "Cluster",
    });
    const section = clusterHeading.closest("section")!;
    expect(within(section).getByText("Loading…")).toBeInTheDocument();
  });

  it("shows a role=alert in the Cluster section when fetchLifecycleClusters rejects", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    vi.spyOn(fetchModule, "fetchLifecycleClusters").mockRejectedValue(
      new Error("lifecycle-boom"),
    );
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );

    expect(
      await screen.findByText(/Could not load cluster/i),
    ).toBeInTheDocument();
    const clusterHeading = screen.getByRole("heading", { name: "Cluster" });
    const section = clusterHeading.closest("section")!;
    expect(within(section).getByRole("alert")).toBeInTheDocument();
  });

  // ── 0080: Detail-page header actions ──────────────────────────────────
  it("renders both header actions in the actions slot for a resolved doc", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body text.",
      etag: '"sha256-a"',
    });
    const { container } = render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      { wrapper: Wrapper },
    );
    await screen.findByText("Foo Plan");
    const actions = container.querySelector('[data-slot="actions"]');
    expect(actions).not.toBeNull();
    // Both affordances live in the slot. Open-in-editor renders disabled
    // (no editor configured / config fetch unavailable in this harness) but is
    // still present and reachable.
    expect(
      within(actions as HTMLElement).getByRole("button", { name: "Copy path" }),
    ).toBeInTheDocument();
    expect(
      within(actions as HTMLElement).getByRole("button", {
        name: "Open in editor",
      }),
    ).toBeInTheDocument();
  });

  it("does not render the actions slot while the document is loading", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockImplementation(
      () =>
        new Promise(() => {
          /* pending forever */
        }),
    );
    const { container } = render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      { wrapper: Wrapper },
    );
    expect((await screen.findAllByText(/Loading…/i)).length).toBeGreaterThan(0);
    expect(container.querySelector('[data-slot="actions"]')).toBeNull();
    expect(screen.queryByRole("button", { name: "Copy path" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Open in editor" })).toBeNull();
  });

  it("renders no Cluster section once the query settles with no matching cluster", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"sha256-a"',
    });
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    // Default beforeEach stub resolves []; the doc is in no cluster.
    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );

    await screen.findByText("Foo Plan");
    // Anchor on the settled signal: the would-be Cluster section's Loading…
    // clears and the heading is absent (it must not pass against the
    // still-loading shell).
    await waitFor(() => {
      expect(screen.queryByRole("heading", { name: "Cluster" })).toBeNull();
    });
  });

  describe("a set type", () => {
    function setRoot(type: DocTypeKey, id: string, root: string): IndexEntry {
      return {
        ...mockEntry,
        type,
        path: `/p/meta/${type}/${id}/${root}`,
        relPath: `meta/${type}/${id}/${root}`,
        slug: null,
        documentId: id,
        title: `Set ${id}`,
        setId: id,
        setRelativePath: root,
      };
    }

    beforeEach(() => {
      vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
        content: "Body text.",
        etag: '"sha256-a"',
      });
    });

    async function expectNotFound() {
      expect(
        await screen.findByRole("heading", {
          level: 1,
          name: /Document not found/i,
        }),
      ).toBeInTheDocument();
    }

    it("renders the not-found surface for a set root's filename", async () => {
      declareSet("topic-research", TOPIC_RESEARCH_SET);
      vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
        setRoot("topic-research", "x", "manifest.md"),
        setRoot("topic-research", "y", "manifest.md"),
      ]);

      renderWithRouterAndQueryAt(
        <LibraryDocView />,
        "/library/topic-research/manifest",
      );

      await expectNotFound();
    });

    it("suggests the set a saved slug URL named", async () => {
      declareSet("design-inventories", {
        ...TOPIC_RESEARCH_SET,
        root: "inventory.md",
      });
      const inventory = {
        ...setRoot(
          "design-inventories",
          "2026-05-06-135214-current-app",
          "inventory.md",
        ),
        slug: "current-app",
      };
      vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) =>
        Promise.resolve(type === "design-inventories" ? [inventory] : []),
      );

      renderWithRouterAndQueryAt(
        <LibraryDocView />,
        "/library/design-inventories/current-app",
      );

      await expectNotFound();
      const suggestion = await screen.findByRole("link", {
        name: /Set 2026-05-06-135214-current-app/,
      });
      expect(suggestion.getAttribute("href")).toBe(
        "/library/design-inventories/2026-05-06-135214-current-app",
      );
    });

    it("renders the not-found surface for a declared set's root filename", async () => {
      declareSet("notes", {
        root: "index.md",
        documentSlots: ["a/b/c/*.md"],
        assetSlots: ["a/*.png"],
        presentation: "entry-point",
        statusRamp: null,
      });
      vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
        setRoot("notes", "x", "index.md"),
      ]);

      renderWithRouterAndQueryAt(<LibraryDocView />, "/library/notes/index");

      await expectNotFound();
    });

    it("renders a set root by its id", async () => {
      declareSet("topic-research", TOPIC_RESEARCH_SET);
      vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
        setRoot("topic-research", "x", "manifest.md"),
        setRoot("topic-research", "manifest", "manifest.md"),
      ]);

      renderWithRouterAndQueryAt(
        <LibraryDocView />,
        "/library/topic-research/manifest",
      );

      expect(await screen.findByText("Set manifest")).toBeInTheDocument();
    });

    it("colours a set root's status chip by its stage on the declared ramp", async () => {
      declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });
      vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
        {
          ...setRoot("topic-research", "x", "manifest.md"),
          frontmatter: { status: TEST_RAMP[1] },
        },
      ]);

      renderWithRouterAndQueryAt(
        <LibraryDocView />,
        "/library/topic-research/x",
      );

      expect(await screen.findByTestId("status-badge")).toHaveAttribute(
        "data-variant",
        "lifecycle-stage-2",
      );
    });

    it("shows no status chip until the ramp is declared", async () => {
      let declare: (
        types: Awaited<ReturnType<typeof fetchModule.fetchTypes>>,
      ) => void = () => {};
      vi.spyOn(fetchModule, "fetchTypes").mockImplementation(
        () =>
          new Promise((resolve) => {
            declare = resolve;
          }),
      );
      vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
        {
          ...setRoot("topic-research", "x", "manifest.md"),
          frontmatter: { status: TEST_RAMP[1] },
        },
      ]);

      renderWithRouterAndQueryAt(
        <LibraryDocView />,
        "/library/topic-research/x",
      );

      await waitFor(() => expect(fetchModule.fetchTypes).toHaveBeenCalled());
      expect(screen.queryByTestId("status-badge")).toBeNull();

      declare(
        typesDeclaring({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) }),
      );

      expect(await screen.findByTestId("status-badge")).toHaveAttribute(
        "data-variant",
        "lifecycle-stage-2",
      );
    });

    it("a work item's related items open a member whose parent names it", async () => {
      declareSet("topic-research", TOPIC_RESEARCH_SET);
      const workItem: IndexEntry = {
        ...mockEntry,
        type: "work-items",
        path: "/p/meta/work/PP-1-foo.md",
        relPath: "meta/work/PP-1-foo.md",
        documentId: "PP-1",
        title: "Foo work item",
      };
      const finding: IndexEntry = {
        ...setRoot("topic-research", "x", "findings/01-a.md"),
        title: "Finding A",
        frontmatter: { parent: "work-item:PP-1" },
      };
      vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([workItem]);
      vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
        inferredCluster: [],
        declaredOutbound: [],
        declaredInbound: [finding],
      });

      renderWithRouterAndQueryAt(
        <LibraryDocView />,
        "/library/work-items/PP-1",
      );

      const row = await screen.findByRole("link", { name: "Finding A" });
      await waitFor(() =>
        expect(row).toHaveAttribute(
          "href",
          "/library/topic-research/x/findings/01-a.md",
        ),
      );
    });
  });

  it("shows a listed document's size", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([mockEntry]);
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body text.",
      etag: '"sha256-a"',
    });

    render(
      <LibraryDocView address={listedDocument("plans", "2026-01-01-foo")} />,
      {
        wrapper: Wrapper,
      },
    );

    expect(await screen.findByText("size · 100 B")).toBeInTheDocument();
  });
});

describe("LibraryDocView at a set member's URL", () => {
  const MEMBER_URL = "/library/notes/x/a/b/c/doc.md";
  const MEMBER_REL_PATH = "meta/notes/x/a/b/c/doc.md";
  const deepMember = documentInSet("a/b/c/doc.md", {
    title: "Deep doc",
    frontmatter: { status: "draft", author: "Ann Author" },
    etag: "sha256-member-etag",
  });
  const otherMember = documentInSet("a/b/c/other.md", { title: "Other doc" });
  const setX = notesSet("x", [deepMember, otherMember, assetInSet("a/x.png")]);

  beforeEach(() => {
    declareSet("notes", NOTES_SET);
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue({
      phases: [],
      templates: {
        id: "templates",
        label: "Templates",
        count: 0,
        filteredCount: 0,
        latest: null,
        filterFacets: [],
      },
    });
    vi.spyOn(fetchModule, "fetchLifecycleClusters").mockResolvedValue([]);
    vi.spyOn(fetchModule, "fetchRelated").mockResolvedValue({
      inferredCluster: [],
      declaredOutbound: [],
      declaredInbound: [],
    });
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation((type) =>
      Promise.resolve(type === "notes" ? [notesRoot("x")] : []),
    );
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(setX);
    serveBodies({
      [MEMBER_REL_PATH]: "---\nstatus: draft\n---\nThe member's body.",
      "meta/notes/x/index.md": "The root's body.",
    });
  });

  function serveBodies(bodies: Record<string, string>) {
    return vi
      .spyOn(fetchModule, "fetchDocContent")
      .mockImplementation((relPath) =>
        relPath in bodies
          ? Promise.resolve({ content: bodies[relPath], etag: "e" })
          : Promise.reject(
              new fetchModule.FetchError(404, `GET /api/docs/${relPath}: 404`),
            ),
      );
  }

  function renderAt(url: string) {
    const queryClient = createQueryClient({ retry: false });
    const router = createRouter({
      ...routerOptions,
      history: createMemoryHistory({ initialEntries: [url] }),
    });
    const view = render(
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    return { ...view, router, queryClient };
  }

  async function pageTitled(title: string) {
    return screen.findByRole("heading", { level: 1, name: title });
  }

  async function expectNotFound() {
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Document not found/i,
      }),
    ).toBeInTheDocument();
  }

  async function expectLoadError() {
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Something went wrong loading this document/i,
      }),
    ).toBeInTheDocument();
  }

  it("renders a member three directories deep with its title, frontmatter and body, and a breadcrumb that opens its set", async () => {
    renderAt(MEMBER_URL);

    expect(await pageTitled("Deep doc")).toBeInTheDocument();
    const frontmatterTable = await screen.findByLabelText("Document metadata");
    expect(
      within(frontmatterTable).getByText("Ann Author"),
    ).toBeInTheDocument();
    expect(await screen.findByText("The member's body.")).toBeInTheDocument();
    const breadcrumb = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(
      within(breadcrumb).getByRole("link", { name: "x" }).getAttribute("href"),
    ).toBe("/library/notes/x");
    expect(within(breadcrumb).getByText("a/b/c/doc.md")).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("colours a member's status by the shared lexicon, since a ramp covers its set's root alone", async () => {
    declareSet("notes", withTestRamp(NOTES_SET));
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      notesSet("x", [
        documentInSet("a/b/c/doc.md", {
          title: "Deep doc",
          frontmatter: { status: TEST_RAMP[1] },
        }),
      ]),
    );

    renderAt(MEMBER_URL);

    expect(await screen.findByTestId("status-badge")).toHaveAttribute(
      "data-variant",
      "neutral",
    );
  });

  it("renders the root through its set-relative path and keeps that URL", async () => {
    const { router } = renderAt("/library/notes/x/index.md");

    expect(await pageTitled("Set x")).toBeInTheDocument();
    expect(await screen.findByText("The root's body.")).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/library/notes/x/index.md");
  });

  it("renders a member with unclosed frontmatter by its body, titled by its filename", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      notesSet("x", [
        documentInSet("a/b/c/doc.md", {
          title: "doc.md",
          frontmatter: {},
          frontmatterState: "malformed",
        }),
      ]),
    );
    serveBodies({ [MEMBER_REL_PATH]: "---\ntitle: Unclosed\nThe body." });
    renderAt(MEMBER_URL);

    expect(await pageTitled("doc.md")).toBeInTheDocument();
    expect(
      await screen.findByRole("note", {
        name: "Document metadata header notice",
      }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/The body\./)).toBeInTheDocument();
  });

  it("renders a member with no frontmatter by its body, titled by its filename", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      notesSet("x", [
        documentInSet("a/b/c/doc.md", {
          title: "doc.md",
          frontmatter: {},
          frontmatterState: "absent",
        }),
      ]),
    );
    serveBodies({ [MEMBER_REL_PATH]: "Just a body." });
    renderAt(MEMBER_URL);

    expect(await pageTitled("doc.md")).toBeInTheDocument();
    expect(await screen.findByText("Just a body.")).toBeInTheDocument();
  });

  it.each([
    ["a member that does not exist", "/library/notes/x/a/b/c/missing.md"],
    ["an asset path", "/library/notes/x/a/x.png"],
    ["a directory path", "/library/notes/x/a/b"],
    ["an unknown set id", "/library/notes/zzz/a/b/c/doc.md"],
  ])("shows not-found for a member that does not exist, an asset path, a directory path, and an unknown set id (%s)", async (_, url) => {
    renderAt(url);

    await expectNotFound();
  });

  it("shows not-found for a path beneath a non-set document", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      makeIndexEntry({
        type: "plans",
        relPath: "meta/plans/foo.md",
        documentId: "foo",
      }),
    ]);
    renderAt("/library/plans/foo/bar");

    await expectNotFound();
    expect(screen.getByTestId("not-found-body")).toHaveTextContent(
      "We couldn’t find the document foo/bar in this library.",
    );
  });

  it("links a missing member's not-found page back to its set", async () => {
    renderAt("/library/notes/x/a/b/c/missing.md");

    await expectNotFound();
    expect(
      screen.getByRole("link", { name: "Back to set" }).getAttribute("href"),
    ).toBe("/library/notes/x");
  });

  it("shows a load error when the set fails to load", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockRejectedValue(
      new fetchModule.FetchError(500, "GET /api/sets/notes/x: 500"),
    );
    renderAt(MEMBER_URL);

    await expectLoadError();
  });

  it("shows no link to any other member", async () => {
    const { container } = renderAt(MEMBER_URL);

    await screen.findByText("The member's body.");
    const hrefs = Array.from(container.querySelectorAll("a")).map((a) =>
      a.getAttribute("href"),
    );
    expect(hrefs).not.toContain("/library/notes/x/a/b/c/other.md");
    expect(screen.queryByText("Other doc")).toBeNull();
  });

  it("shows the member's project-relative path and etag, and no size", async () => {
    renderAt(MEMBER_URL);

    const fileHeading = await screen.findByRole("heading", { name: "File" });
    const file = fileHeading.closest("section") as HTMLElement;
    expect(within(file).getByText(MEMBER_REL_PATH)).toBeInTheDocument();
    expect(within(file).getByTitle("sha256-member-etag")).toBeInTheDocument();
    expect(within(file).queryByText(/^size ·/)).toBeNull();
  });

  it("names the member's set-relative path on its not-found surface, with no suggestions", async () => {
    const docs = vi.spyOn(fetchModule, "fetchDocs");
    renderAt("/library/notes/x/a/b/c/missing.md");

    await expectNotFound();
    expect(screen.getByTestId("not-found-body")).toHaveTextContent(
      "a/b/c/missing.md",
    );
    expect(docs.mock.calls.map(([type]) => type)).toEqual(["notes"]);
  });

  it.each([
    [
      "a missing member's set-relative path",
      "x/a/b/c/missing.md",
      "a/b/c/missing.md in the set Set x",
    ],
    ["an unknown set's id", "zzz/a/b/c/doc.md", "zzz in this library"],
  ])("does not call %s a slug", async (_, beneathType, named) => {
    renderAt(`/library/notes/${beneathType}`);

    await expectNotFound();
    expect(screen.getByTestId("not-found-body")).toHaveTextContent(
      `We couldn’t find the document ${named}.`,
    );
  });

  it("names the set id on the not-found surface of a member of an unknown set", async () => {
    renderAt("/library/notes/zzz/a/b/c/doc.md");

    await expectNotFound();
    const body = screen.getByTestId("not-found-body");
    expect(within(body).getByText("zzz")).toBeInTheDocument();
  });

  it("offers Open in editor at the member's absolute path", async () => {
    const { queryClient } = renderAt(MEMBER_URL);
    queryClient.setQueryData(queryKeys.editor(), {
      editor: "vscode",
      editorProject: "p",
    });

    expect(
      await screen.findByRole("link", { name: "Open in editor" }),
    ).toHaveAttribute("href", "vscode://file/p/meta/notes/x/a/b/c/doc.md");
  });

  it("omits Open in editor, and keeps Copy path, for a member with no absolute path", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      notesRoot("x", { path: "/p/elsewhere.md" }),
    ]);
    renderAt(MEMBER_URL);

    await screen.findByText("The member's body.");
    expect(
      screen.getByRole("button", { name: "Copy path" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open in editor" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Open in editor" })).toBeNull();
  });

  it("shows not-found, not a load error, when the member's body is gone", async () => {
    serveBodies({});
    renderAt(MEMBER_URL);

    await expectNotFound();
    expect(screen.getByTestId("not-found-body")).toHaveTextContent(
      "a/b/c/doc.md",
    );
  });

  it("still shows a load error when the member's body fails otherwise", async () => {
    vi.spyOn(fetchModule, "fetchDocContent").mockRejectedValue(
      new fetchModule.FetchError(500, `GET /api/docs/${MEMBER_REL_PATH}: 500`),
    );
    renderAt(MEMBER_URL);

    await expectLoadError();
  });
});
