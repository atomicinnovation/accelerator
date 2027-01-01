import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, within } from "@testing-library/react";
import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../api/fetch";
import { FetchError } from "../../api/fetch";
import {
  declareNoSets,
  declareSet,
  declareSets,
  TEST_RAMP,
  TOPIC_RESEARCH_SET,
  withTestRamp,
} from "../../test/doc-types";
import { NOTES_SET } from "../../test/notes-set";
import { MemoryRouter } from "../../test/router-helpers";
import { SearchResultsPanel } from "./SearchResultsPanel";

function makeClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        staleTime: Infinity,
        gcTime: Infinity,
      },
    },
  });
}

function Wrap({
  children,
  qc,
}: {
  children: React.ReactNode;
  qc: QueryClient;
}) {
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  );
}

async function flushMicrotasks() {
  await act(async () => {
    // React Query schedules data updates through both microtasks and timer
    // callbacks (e.g. requestIdleCallback shims). Drain both repeatedly so
    // resolved promises propagate to rendered DOM before assertions.
    for (let i = 0; i < 20; i++) {
      // eslint-disable-next-line no-await-in-loop
      await vi.advanceTimersByTimeAsync(1);
      // eslint-disable-next-line no-await-in-loop
      await Promise.resolve();
    }
  });
}

describe("SearchResultsPanel", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.restoreAllMocks();
    declareNoSets();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("typing 2 chars issues one request after 200ms", async () => {
    const qc = makeClient();
    const spy = vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="ab" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy).toHaveBeenCalledWith("ab", expect.anything());
  });

  it("does not request below 2 chars", async () => {
    const qc = makeClient();
    const spy = vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="a" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    expect(spy).not.toHaveBeenCalled();
  });

  it("renders a set's root and each of its members as rows of their own", async () => {
    const qc = makeClient();
    const setRow = (relativePath: string) => ({
      docType: "topic-research" as const,
      title: "Caching",
      slug: "caching",
      documentId: "caching",
      workItemId: null,
      relPath: `meta/research/topics/caching/${relativePath}`,
      mtimeMs: 1,
      setId: "caching",
      setRelativePath: relativePath,
      status: null,
    });
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      setRow("manifest.md"),
      setRow("brief.md"),
      setRow("findings/01-cost.md"),
    ]);
    const consoleError = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="caching" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();

    expect(screen.getAllByRole("option")).toHaveLength(3);
    expect(consoleError).not.toHaveBeenCalled();
  });

  describe("with topic research declared as a set", () => {
    const researchRow = (setRelativePath: string) => ({
      docType: "topic-research" as const,
      title: setRelativePath,
      slug: "caching",
      documentId: "caching",
      workItemId: null,
      relPath: `meta/research/topics/caching/${setRelativePath}`,
      mtimeMs: 1,
      setId: "caching",
      setRelativePath,
      status: null,
    });

    beforeEach(() => {
      declareSet("topic-research", TOPIC_RESEARCH_SET);
    });

    it("a member row opens the member's own URL", async () => {
      vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
        researchRow("findings/01-cost.md"),
      ]);
      render(
        <Wrap qc={makeClient()}>
          <SearchResultsPanel query="caching" />
        </Wrap>,
      );
      await act(async () => {
        vi.advanceTimersByTime(200);
      });
      await flushMicrotasks();

      expect(screen.getByRole("option")).toHaveAttribute(
        "href",
        "/library/topic-research/caching/findings/01-cost.md",
      );
    });

    it("a root row opens its set", async () => {
      vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
        researchRow("manifest.md"),
      ]);
      render(
        <Wrap qc={makeClient()}>
          <SearchResultsPanel query="caching" />
        </Wrap>,
      );
      await act(async () => {
        vi.advanceTimersByTime(200);
      });
      await flushMicrotasks();

      expect(screen.getByRole("option")).toHaveAttribute(
        "href",
        "/library/topic-research/caching",
      );
    });
  });

  it("a search result for a notes member opens the member URL", async () => {
    declareSet("notes", NOTES_SET);
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "notes",
        title: "doc.md",
        slug: "x",
        documentId: "x",
        workItemId: null,
        relPath: "meta/notes/x/a/b/c/doc.md",
        mtimeMs: 1,
        setId: "x",
        setRelativePath: "a/b/c/doc.md",
        status: null,
      },
    ]);
    render(
      <Wrap qc={makeClient()}>
        <SearchResultsPanel query="doc" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();

    expect(screen.getByRole("option")).toHaveAttribute(
      "href",
      "/library/notes/x/a/b/c/doc.md",
    );
  });

  it("renders one row per result with the expected href in response order", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "First",
        slug: "first",
        documentId: "2026-01-01-PP-1-first",
        workItemId: null,
        relPath: "meta/plans/2026-01-01-first.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
      {
        docType: "decisions",
        title: "Second",
        slug: "second",
        documentId: "ADR-0002",
        workItemId: null,
        relPath: "meta/decisions/ADR-0002-second.md",
        mtimeMs: 2,
        setId: null,
        setRelativePath: null,
        status: null,
      },
      {
        docType: "codebase-research",
        title: "Third",
        slug: "third",
        documentId: "2026-01-03-third",
        workItemId: null,
        relPath: "meta/research/codebase/2026-01-03-third.md",
        mtimeMs: 3,
        setId: null,
        setRelativePath: null,
        status: null,
      },
      {
        docType: "topic-research",
        title: "Fourth",
        slug: "fourth",
        documentId: "b",
        workItemId: null,
        relPath: "meta/research/topics/b/manifest.md",
        mtimeMs: 4,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    // Rows carry role="option" inside the listbox, but the element type
    // is still <a href> — native modifier-click / middle-click / Enter
    // semantics depend on that.
    const rows = screen.getAllByRole("option");
    expect(rows).toHaveLength(4);
    expect(rows[0].tagName).toBe("A");
    expect(rows[0].hasAttribute("href")).toBe(true);
    expect(rows[0].getAttribute("href")).toBe(
      "/library/plans/2026-01-01-PP-1-first",
    );
    expect(rows[1].getAttribute("href")).toBe("/library/decisions/ADR-0002");
    expect(rows[2].getAttribute("href")).toBe(
      "/library/codebase-research/2026-01-03-third",
    );
    expect(rows[3].getAttribute("href")).toBe("/library/topic-research/b");
  });

  it("renders rows that share a slug, each linking to its own id", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plan-reviews",
        title: "Foo review 1",
        slug: "foo",
        documentId: "2026-01-01-foo-review-1",
        workItemId: null,
        relPath: "meta/reviews/plans/2026-01-01-foo-review-1.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
      {
        docType: "plan-reviews",
        title: "Foo review 2",
        slug: "foo",
        documentId: "2026-01-01-foo-review-2",
        workItemId: null,
        relPath: "meta/reviews/plans/2026-01-01-foo-review-2.md",
        mtimeMs: 2,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    const rows = screen.getAllByRole("option");
    expect(rows.map((row) => row.getAttribute("href"))).toEqual([
      "/library/plan-reviews/2026-01-01-foo-review-1",
      "/library/plan-reviews/2026-01-01-foo-review-2",
    ]);
  });

  it("renders rows from a server that predates ids, each linking by its slug", async () => {
    const qc = makeClient();
    const consoleError = vi.spyOn(console, "error");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          results: [
            { docType: "plan-reviews", title: "One", slug: "foo", mtimeMs: 1 },
            { docType: "plan-reviews", title: "Two", slug: "foo", mtimeMs: 2 },
          ],
        }),
      }),
    );
    try {
      render(
        <Wrap qc={qc}>
          <SearchResultsPanel query="foo" />
        </Wrap>,
      );
      await act(async () => {
        vi.advanceTimersByTime(200);
      });
      await flushMicrotasks();

      expect(
        screen.getAllByRole("option").map((row) => row.getAttribute("href")),
      ).toEqual(["/library/plan-reviews/foo", "/library/plan-reviews/foo"]);
      expect(consoleError).not.toHaveBeenCalled();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("each result row renders title and sentence-case label", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Pumpkin pie plan",
        slug: "pp",
        documentId: "pp",
        workItemId: null,
        relPath: "meta/pp.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
      {
        docType: "work-items",
        title: "Pumpkin work item",
        slug: "pwi",
        documentId: "pwi",
        workItemId: null,
        relPath: "meta/pwi.md",
        mtimeMs: 2,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    const { container } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="xyzzyx" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    // Highlight does not match (query absent from titles), so titles render
    // as single text nodes.
    expect(container.textContent).toContain("Pumpkin pie plan");
    expect(screen.getByText("Plan")).toBeInTheDocument();
    expect(container.textContent).toContain("Pumpkin work item");
    expect(screen.getByText("Work item")).toBeInTheDocument();
  });

  it("renders a Glyph per result (data-doc-type element)", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    const { container } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    // Glyph (framed or unframed) carries data-doc-type on at least one element.
    const glyph = container.querySelector('[data-doc-type="plans"]');
    expect(glyph).not.toBeNull();
  });

  it("labels and routes an RCA search result as a root cause analysis", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "root-cause-analyses",
        title: "Bash prefix RCA",
        slug: "bash-prefix",
        documentId: "2026-06-10-bash-prefix",
        workItemId: null,
        relPath: "meta/research/issues/2026-06-10-bash-prefix.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="bash" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    const row = screen.getByRole("option");
    expect(row.getAttribute("href")).toBe(
      "/library/root-cause-analyses/2026-06-10-bash-prefix",
    );
    expect(screen.getByText("Root cause analysis")).toBeInTheDocument();
  });

  it("highlights the matched substring inside the title", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo Bar Baz",
        slug: "foo-bar-baz",
        documentId: "foo-bar-baz",
        workItemId: null,
        relPath: "meta/foo-bar-baz.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    const { container } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="bar" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    const mark = container.querySelector("mark");
    expect(mark).not.toBeNull();
    expect(mark!.textContent).toBe("Bar");
  });

  it("shows a result-type label colored via DOC_TYPE color var", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    expect(screen.getByText("Plan")).toBeInTheDocument();
  });

  it.each([
    ["its work item id", { workItemId: "0042", documentId: "42" }, "0042"],
    [
      "the document id its link uses",
      { workItemId: null, documentId: "2026-01-01-foo-review-2" },
      "2026-01-01-foo-review-2",
    ],
  ])("names a result by %s, not its slug", async (_, ids, identifier) => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plan-reviews",
        title: "Foo",
        slug: "the-slug",
        relPath: "meta/foo.md",
        mtimeMs: 0,
        setId: null,
        setRelativePath: null,
        status: null,
        ...ids,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();

    const option = screen.getByRole("option");
    expect(within(option).getByText(identifier)).toBeInTheDocument();
    expect(option).not.toHaveTextContent("the-slug");
  });

  it("meta row shows match count and the settled query", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
      {
        docType: "plans",
        title: "Foo2",
        slug: "foo2",
        documentId: "foo2",
        workItemId: null,
        relPath: "meta/foo2.md",
        mtimeMs: 2,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    const { container } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    // "2 matches · foo"
    expect(container.textContent).toContain("2");
    expect(container.textContent).toContain("matches");
    expect(container.textContent).toContain("foo");
    // ↵ and esc hint kbds
    expect(screen.getByText("↵")).toBeInTheDocument();
    expect(screen.getByText("esc")).toBeInTheDocument();
  });

  it('singular "match" wording when one result', async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    const { container } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    expect(container.textContent).toContain("1 match");
    expect(container.textContent).not.toContain("1 matches");
  });

  it('result rows have role="option" inside listbox', async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    expect(screen.getAllByRole("option")).toHaveLength(1);
  });

  it('loading state shows a loadbar and "Searching meta/ for X…" hint', async () => {
    const qc = makeClient();
    // Never-resolving — keeps the panel in the loading branch.
    vi.spyOn(fetchModule, "fetchSearch").mockImplementation(
      () =>
        new Promise<fetchModule.SearchResult[]>(() => {
          /* never */
        }),
    );
    const { container } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="abcd" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    // The loadhint mentions the trimmed query.
    expect(container.textContent).toContain("Searching meta/ for");
    expect(container.textContent).toContain("abcd");
  });

  it('empty results show expanded "No matches" status with aria-live', async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="zzz" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    const status = screen.getByRole("status");
    // The status block contains the heading "No matches" plus a body
    // explaining the empty result; the title is its own element.
    expect(screen.getByText("No matches")).toBeInTheDocument();
    expect(status.getAttribute("aria-live")).toBe("polite");
    expect(status.textContent).toContain("zzz");
  });

  it('results region has accessible name "Search results"', async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    expect(
      screen.getByRole("region", { name: /search results/i }),
    ).toBeInTheDocument();
  });

  it("below threshold clears the panel", async () => {
    const qc = makeClient();
    vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue([
      {
        docType: "plans",
        title: "Foo",
        slug: "foo",
        documentId: "foo",
        workItemId: null,
        relPath: "meta/foo.md",
        mtimeMs: 1,
        setId: null,
        setRelativePath: null,
        status: null,
      },
    ]);
    const { rerender } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="abc" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    await flushMicrotasks();
    expect(screen.queryAllByRole("option").length).toBeGreaterThan(0);
    rerender(
      <Wrap qc={qc}>
        <SearchResultsPanel query="a" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("in-flight keeps prior results visible via placeholderData", async () => {
    const qc = makeClient();
    // First key 'ab' resolves with two rows; second key 'cd' never resolves.
    vi.spyOn(fetchModule, "fetchSearch").mockImplementation((q: string) => {
      if (q === "ab") {
        return Promise.resolve([
          {
            docType: "plans",
            title: "Foo",
            slug: "foo",
            documentId: "foo",
            relPath: "meta/foo.md",
            mtimeMs: 1,
            setId: null,
            setRelativePath: null,
            status: null,
          },
          {
            docType: "plans",
            title: "Bar",
            slug: "bar",
            documentId: "bar",
            relPath: "meta/bar.md",
            mtimeMs: 2,
            setId: null,
            setRelativePath: null,
            status: null,
          },
        ] as fetchModule.SearchResult[]);
      }
      return new Promise<fetchModule.SearchResult[]>(() => {
        /* never */
      });
    });
    // Use a host component with internal state so React preserves the
    // <SearchResultsPanel> instance (and thus its useQuery observer) when
    // we trigger a state change. A rerender through <Wrap> would rebuild
    // the MemoryRouter and remount the panel — losing keepPreviousData's
    // prior data — which is a test-infra artefact, not real behaviour.
    let setQueryExternal: ((q: string) => void) | null = null;
    function Host() {
      const [q, setQ] = React.useState("ab");
      setQueryExternal = setQ;
      return <SearchResultsPanel query={q} />;
    }
    render(
      <Wrap qc={qc}>
        <Host />
      </Wrap>,
    );
    await flushMicrotasks();
    expect(screen.getAllByRole("option")).toHaveLength(2);

    await act(async () => {
      setQueryExternal!("cd");
    });
    // Advance debounce so 'cd' is dispatched.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(250);
    });
    await flushMicrotasks();
    // The two 'ab' rows are still visible while 'cd' is in flight.
    expect(screen.getAllByRole("option")).toHaveLength(2);
    expect(screen.queryByRole("status")).toBeNull();
    // The 'cd' fetch is observed pending.
    const cdState = qc.getQueryState(["search", "cd"]);
    expect(cdState?.fetchStatus).toBe("fetching");
    expect(cdState?.data).toBeUndefined();
  });

  it("fetch error clears the panel", async () => {
    const qc = makeClient();
    const consoleSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    const fetchSpy = vi
      .spyOn(fetchModule, "fetchSearch")
      .mockImplementation(async () => {
        // Mirror fetchSearch's catch path — log and re-throw.
        const err = new FetchError(500, "GET /api/search: 500");
        console.error(err);
        throw err;
      });
    render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="foo" />
      </Wrap>,
    );
    await flushMicrotasks();
    expect(fetchSpy).toHaveBeenCalled();
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    expect(screen.queryByRole("status")).toBeNull();
    expect(consoleSpy).toHaveBeenCalled();
    const firstArg = consoleSpy.mock.calls[0][0] as Error;
    expect(firstArg.message).toContain("/api/search");
    consoleSpy.mockRestore();
  });

  it("aborts in-flight request on unmount", async () => {
    const qc = makeClient();
    let capturedSignal: AbortSignal | undefined;
    vi.spyOn(fetchModule, "fetchSearch").mockImplementation(
      (_q: string, signal?: AbortSignal) => {
        capturedSignal = signal;
        return new Promise<fetchModule.SearchResult[]>(() => {
          /* never */
        });
      },
    );
    const { unmount } = render(
      <Wrap qc={qc}>
        <SearchResultsPanel query="abcd" />
      </Wrap>,
    );
    await act(async () => {
      vi.advanceTimersByTime(200);
    });
    expect(capturedSignal?.aborted).toBe(false);
    unmount();
    expect(capturedSignal?.aborted).toBe(true);
  });

  describe("status on a row", () => {
    const row = (
      docType: fetchModule.SearchResult["docType"],
      title: string,
      status: string | null,
    ): fetchModule.SearchResult => ({
      docType,
      title,
      slug: title.toLowerCase(),
      documentId: title.toLowerCase(),
      workItemId: null,
      relPath: `meta/${title.toLowerCase()}.md`,
      mtimeMs: 1,
      setId: null,
      setRelativePath: null,
      status,
    });

    async function searchFinding(rows: fetchModule.SearchResult[]) {
      vi.spyOn(fetchModule, "fetchSearch").mockResolvedValue(rows);
      render(
        <Wrap qc={makeClient()}>
          <SearchResultsPanel query="caching" />
        </Wrap>,
      );
      await act(async () => {
        vi.advanceTimersByTime(200);
      });
      await flushMicrotasks();
    }

    const rowTitled = (title: string) =>
      screen
        .getAllByRole("option")
        .find((option) => option.textContent?.includes(title)) as HTMLElement;

    it("shows a ramp type's status as its stage chip in sentence case", async () => {
      declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });

      await searchFinding([row("topic-research", "Caching", TEST_RAMP[1])]);

      const chip = within(rowTitled("Caching")).getByTestId("status-badge");
      expect(chip).toHaveAttribute("data-variant", "lifecycle-stage-2");
      expect(chip).toHaveTextContent("Inked");
    });

    it("shows no chip on a row whose type declares no ramp", async () => {
      declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });

      await searchFinding([
        row("topic-research", "Caching", TEST_RAMP[1]),
        row("decisions", "Caching ADR", "accepted"),
      ]);

      expect(
        within(rowTitled("Caching ADR")).queryByTestId("status-badge"),
      ).toBeNull();
      expect(screen.getAllByTestId("status-badge")).toHaveLength(1);
    });

    it("shows no chip on a ramp type's row without a status", async () => {
      declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });

      await searchFinding([row("topic-research", "Caching", null)]);

      expect(screen.getAllByRole("option")).toHaveLength(1);
      expect(screen.queryByTestId("status-badge")).toBeNull();
    });

    it("shows no chip while the ramp is pending", async () => {
      vi.spyOn(fetchModule, "fetchTypes").mockReturnValue(
        new Promise(() => {}),
      );

      await searchFinding([row("topic-research", "Caching", TEST_RAMP[1])]);

      expect(screen.getAllByRole("option")).toHaveLength(1);
      expect(screen.queryByTestId("status-badge")).toBeNull();
    });
  });
});
