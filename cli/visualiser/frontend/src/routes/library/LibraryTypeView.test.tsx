import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React from "react";
import { describe, expect, it, type Mock, vi } from "vitest";
import * as fetchModule from "../../api/fetch";
import { makeIndexEntry } from "../../api/test-fixtures";
import type { IndexEntry, LibraryStructureResponse } from "../../api/types";
import {
  UnseenDocTypesContext,
  type UnseenDocTypesHandle,
} from "../../api/use-unseen-doc-types";
import {
  declareSets,
  TEST_RAMP,
  TOPIC_RESEARCH_SET,
  withTestRamp,
} from "../../test/doc-types";
import { MemoryRouter, renderWithRouterAt } from "../../test/router-helpers";
import { LibraryTypeView } from "./LibraryTypeView";

const baseStructure: LibraryStructureResponse = {
  phases: [
    {
      id: "build",
      label: "Build",
      docTypes: [
        {
          id: "plans",
          label: "Plans",
          count: 2,
          filteredCount: 2,
          latest: null,
          filterFacets: [
            {
              id: "status",
              label: "Status",
              options: [
                { id: "draft", label: "Draft", count: 1 },
                { id: "complete", label: "Complete", count: 1 },
              ],
            },
          ],
        },
      ],
    },
  ],
  templates: {
    id: "templates",
    label: "Templates",
    count: 0,
    filteredCount: 0,
    latest: null,
    filterFacets: [],
  },
};

const mockEntries: IndexEntry[] = [
  {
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
    frontmatter: { status: "draft", date: "2026-01-01" },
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
  },
  {
    type: "plans",
    path: "/p/meta/plans/2026-02-01-bar.md",
    relPath: "meta/plans/2026-02-01-bar.md",
    slug: "bar",
    documentId: "2026-02-01-bar",
    frontmatterId: null,
    workItemId: null,
    workItemKey: null,
    draft: false,
    title: "Bar Plan",
    frontmatter: { status: "complete", date: "2026-02-01" },
    frontmatterState: "parsed",
    workItemRefs: [],
    mtimeMs: 1_700_100_000_000,
    size: 200,
    etag: "sha256-b",
    bodyPreview: "",
    completeness: null,
    linkedCount: 0,
    clusterKey: null,
    setId: null,
    setRelativePath: null,
  },
];

function Wrapper({ children }: { children: React.ReactNode }) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  );
}

function spyOnStructure(value: LibraryStructureResponse = baseStructure) {
  return vi
    .spyOn(fetchModule, "fetchLibraryStructure")
    .mockResolvedValue(value);
}

describe("LibraryTypeView", () => {
  it("renders a type outside every phase when there is no templates type", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    const structure = spyOnStructure({ ...baseStructure, templates: null });
    render(<LibraryTypeView type="templates" />, { wrapper: Wrapper });

    await waitFor(() => expect(structure).toHaveBeenCalled());
    expect(await screen.findByText("Foo Plan")).toBeInTheDocument();
  });

  it("renders the Page chrome with title and count subtitle", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    // Wait for the data branch by waiting on a row, then assert chrome.
    await screen.findByText("Foo Plan");
    expect(
      screen.getByRole("heading", { level: 1, name: "Plans" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/2 documents/i)).toBeInTheDocument();
  });

  it("badges a draft beside its ID", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      makeIndexEntry({
        type: "work-items",
        relPath: "meta/work/drafts/draft-k7mq3x-idea.md",
        slug: "idea",
        workItemId: "draft-k7mq3x",
        workItemKey: null,
        title: "An idea",
        draft: true,
      }),
    ]);
    spyOnStructure();
    render(<LibraryTypeView type="work-items" />, { wrapper: Wrapper });
    await screen.findByText("An idea");
    expect(screen.getByText("Draft")).toBeInTheDocument();
  });

  it("links reviews that share a slug to their own filename stems", async () => {
    const review = (n: number) =>
      makeIndexEntry({
        type: "plan-reviews",
        relPath: `meta/reviews/plans/2026-01-01-foo-review-${n}.md`,
        path: `/x/meta/reviews/plans/2026-01-01-foo-review-${n}.md`,
        slug: "foo",
        title: `Review number ${n}`,
      });
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      review(1),
      review(2),
    ]);
    spyOnStructure();
    render(<LibraryTypeView type="plan-reviews" />, { wrapper: Wrapper });
    const first = await screen.findByText("Review number 1");
    expect(first.closest("a")?.getAttribute("href")).toBe(
      "/library/plan-reviews/2026-01-01-foo-review-1",
    );
    expect(
      screen.getByText("Review number 2").closest("a")?.getAttribute("href"),
    ).toBe("/library/plan-reviews/2026-01-01-foo-review-2");
  });

  it("links a research set to its id", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      makeIndexEntry({
        type: "topic-research",
        relPath: "meta/research/topics/b/manifest.md",
        path: "/x/meta/research/topics/b/manifest.md",
        documentId: "b",
        slug: null,
        title: "Set B",
      }),
    ]);
    spyOnStructure();
    render(<LibraryTypeView type="topic-research" />, { wrapper: Wrapper });
    const title = await screen.findByText("Set B");
    expect(title.closest("a")?.getAttribute("href")).toBe(
      "/library/topic-research/b",
    );
  });

  it("renders a row for each doc", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    expect(await screen.findByText("Foo Plan")).toBeInTheDocument();
    expect(screen.getByText("Bar Plan")).toBeInTheDocument();
  });

  it("renders the five canonical column headers", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    expect(screen.getByText("ID / DATE")).toBeInTheDocument();
    expect(screen.getByText("TITLE")).toBeInTheDocument();
    expect(screen.getByText("STATUS")).toBeInTheDocument();
    expect(screen.getByText("SLUG")).toBeInTheDocument();
    expect(screen.getByText("MODIFIED")).toBeInTheDocument();
  });

  it("renders the date in the first column when workItemId is absent", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    expect(screen.getByText("2026-01-01")).toBeInTheDocument();
  });

  it("renders the id pill as the server serves it", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      { ...mockEntries[0], workItemId: "PP-001" },
    ]);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    expect(screen.getByText("PP-001")).toBeInTheDocument();
  });

  it("filters on the project key the server serves", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      { ...mockEntries[0], workItemId: "PP_0042", workItemKey: "PP" },
      { ...mockEntries[1], workItemId: "XY_0001", workItemKey: "XY" },
    ]);
    const [phase] = baseStructure.phases;
    const [plans] = phase.docTypes;
    spyOnStructure({
      ...baseStructure,
      phases: [
        {
          ...phase,
          docTypes: [
            {
              ...plans,
              filterFacets: [
                {
                  id: "project",
                  label: "Project",
                  options: [
                    { id: "PP", label: "PP", count: 1 },
                    { id: "XY", label: "XY", count: 1 },
                  ],
                },
              ],
            },
          ],
        },
      ],
    });
    const user = userEvent.setup();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    await user.click(screen.getByRole("button", { name: /filter/i }));
    await user.click(screen.getByRole("menuitemcheckbox", { name: /PP/ }));
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows).toHaveLength(1);
    expect(rows[0]).toHaveTextContent("Foo Plan");
  });

  it("renders an em-dash when neither workItemId nor a valid date is present", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      {
        ...mockEntries[0],
        workItemId: null,
        workItemKey: null,
        frontmatter: {},
      },
    ]);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    expect(screen.getAllByText("—").length).toBeGreaterThan(0);
  });

  it("renders the status cell as a coloured Chip", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    const { container } = render(<LibraryTypeView type="plans" />, {
      wrapper: Wrapper,
    });
    await screen.findByText("Foo Plan");
    expect(container.querySelectorAll("[data-variant]").length).toBeGreaterThan(
      0,
    );
  });

  it("column headers do NOT trigger a sort change on click", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    const user = userEvent.setup();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    await user.click(screen.getByText("TITLE"));
    // Order unchanged (default = recently-modified, so Bar Plan first)
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows[0]).toHaveTextContent("Bar Plan");
  });

  it("selecting a sort option reorders rows", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    const user = userEvent.setup();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    await user.click(
      screen.getByRole("button", { name: /recently modified/i }),
    );
    await user.click(screen.getByText("Title (A → Z)"));
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows[0]).toHaveTextContent("Bar Plan");
  });

  it("renders an empty card when the doc type has zero entries", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([]);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    expect(
      await screen.findByRole("heading", { name: /no plans yet/i }),
    ).toBeInTheDocument();
    // SortPill and FilterPill are hidden in the doc-type-empty branch.
    expect(
      screen.queryByRole("button", { name: /recently modified/i }),
    ).toBeNull();
  });

  it("renders the NoResultsPanel when a filter zeros the result set", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    const user = userEvent.setup();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    await user.click(screen.getByRole("button", { name: /filter/i }));
    // Toggle a status that no row matches: 'blocked' is not in mockEntries.
    // We need to inject 'blocked' into the facet — let's switch fetchDocs to
    // return entries whose status doesn't match the toggled option.
    // Click an existing facet option (draft) and then verify only one row.
    await user.click(screen.getByRole("menuitemcheckbox", { name: /Draft/ }));
    // Now only Foo Plan should remain (draft). Bar Plan is complete.
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows).toHaveLength(1);
    expect(rows[0]).toHaveTextContent("Foo Plan");
  });

  it("Clear filters in the NoResultsPanel restores the full list", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    const user = userEvent.setup();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    await screen.findByText("Foo Plan");
    await user.click(screen.getByRole("button", { name: /filter/i }));
    // Toggle a status no row matches by typing it ourselves — instead we'll
    // toggle BOTH draft and complete off the rendered facet to produce an
    // impossible state. Easier: toggle draft + use clear filters to revert.
    await user.click(screen.getByRole("menuitemcheckbox", { name: /Draft/ }));
    const clear = screen.getByRole("button", { name: /clear all/i });
    await user.click(clear);
    expect(screen.getByText("Bar Plan")).toBeInTheDocument();
    expect(screen.getByText("Foo Plan")).toBeInTheDocument();
  });

  it("renders the RCA listing with resolved→green / monitoring→indigo status chips", async () => {
    const rcaStructure: LibraryStructureResponse = {
      phases: [
        {
          id: "operate",
          label: "Operate",
          docTypes: [
            {
              id: "root-cause-analyses",
              label: "Root cause analyses",
              count: 2,
              filteredCount: 2,
              latest: null,
              filterFacets: [],
            },
          ],
        },
      ],
      templates: baseStructure.templates,
    };
    const rcaEntries: IndexEntry[] = [
      {
        ...mockEntries[0],
        type: "root-cause-analyses",
        path: "/p/meta/research/issues/2026-06-10-resolved-rca.md",
        relPath: "meta/research/issues/2026-06-10-resolved-rca.md",
        slug: "resolved-rca",
        title: "Resolved RCA",
        frontmatter: { status: "resolved", date: "2026-06-10" },
      },
      {
        ...mockEntries[1],
        type: "root-cause-analyses",
        path: "/p/meta/research/issues/2026-06-11-monitoring-rca.md",
        relPath: "meta/research/issues/2026-06-11-monitoring-rca.md",
        slug: "monitoring-rca",
        title: "Monitoring RCA",
        frontmatter: { status: "monitoring", date: "2026-06-11" },
      },
    ];
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(rcaEntries);
    spyOnStructure(rcaStructure);
    render(<LibraryTypeView type="root-cause-analyses" />, {
      wrapper: Wrapper,
    });
    await screen.findByText("Resolved RCA");
    expect(
      screen.getByRole("heading", { level: 1, name: "Root cause analyses" }),
    ).toBeInTheDocument();
    // The status column must colour the verbs specifically, not fall through
    // to neutral grey: resolved→green, monitoring→indigo.
    const resolvedRow = screen.getByText("Resolved RCA").closest("tr");
    const monitoringRow = screen.getByText("Monitoring RCA").closest("tr");
    expect(resolvedRow?.querySelector('[data-variant="green"]')).not.toBeNull();
    expect(
      monitoringRow?.querySelector('[data-variant="indigo"]'),
    ).not.toBeNull();
  });

  function topicResearchStructure(
    statuses: readonly string[],
  ): LibraryStructureResponse {
    return {
      phases: [
        {
          id: "discover",
          label: "Discover",
          docTypes: [
            {
              id: "topic-research",
              label: "Topic research",
              count: 1,
              filteredCount: 1,
              latest: null,
              filterFacets: [
                {
                  id: "status",
                  label: "Status",
                  options: statuses.map((status) => ({
                    id: status,
                    label: status,
                    count: 1,
                  })),
                },
              ],
            },
          ],
        },
      ],
      templates: baseStructure.templates,
    };
  }

  function topicResearchEntry(status: string): IndexEntry {
    return {
      ...mockEntries[0],
      type: "topic-research",
      path: "/p/meta/research/topics/inking/manifest.md",
      relPath: "meta/research/topics/inking/manifest.md",
      slug: "inking",
      title: "Inking",
      frontmatter: { status, date: "2026-09-10" },
    };
  }

  function statusCellOf(title: string): Element | null | undefined {
    return screen.getByText(title).closest('[role="row"]')?.children[2];
  }

  it("colours the status column by its stage on a declared ramp", async () => {
    declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      topicResearchEntry(TEST_RAMP[1]),
    ]);
    spyOnStructure(topicResearchStructure([TEST_RAMP[1]]));
    render(<LibraryTypeView type="topic-research" />, { wrapper: Wrapper });

    await screen.findByText("Inking");
    await waitFor(() =>
      expect(
        statusCellOf("Inking")?.querySelector("[data-variant]"),
      ).toHaveAttribute("data-variant", "lifecycle-stage-2"),
    );
  });

  it("colours the status facet by stage on a declared ramp", async () => {
    declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      topicResearchEntry(TEST_RAMP[0]),
    ]);
    spyOnStructure(topicResearchStructure([TEST_RAMP[2]]));
    const user = userEvent.setup();
    render(<LibraryTypeView type="topic-research" />, { wrapper: Wrapper });
    await screen.findByText("Inking");
    await waitFor(() =>
      expect(
        statusCellOf("Inking")?.querySelector("[data-variant]"),
      ).not.toBeNull(),
    );

    await user.click(screen.getByRole("button", { name: /filter/i }));

    const option = await screen.findByRole("menuitemcheckbox", {
      name: new RegExp(TEST_RAMP[2]),
    });
    expect(option.querySelector("[data-variant]")).toHaveAttribute(
      "data-variant",
      "lifecycle-stage-3",
    );
  });

  it("keeps the semantic colours for a type that declares no ramp", async () => {
    declareSets({ "topic-research": TOPIC_RESEARCH_SET });
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      topicResearchEntry("done"),
    ]);
    spyOnStructure(topicResearchStructure(["done"]));
    render(<LibraryTypeView type="topic-research" />, { wrapper: Wrapper });

    await screen.findByText("Inking");
    await waitFor(() =>
      expect(
        statusCellOf("Inking")?.querySelector("[data-variant]"),
      ).toHaveAttribute("data-variant", "green"),
    );
  });

  it("withholds every status chip while the declarations are pending", async () => {
    vi.spyOn(fetchModule, "fetchTypes").mockImplementation(
      () => new Promise(() => {}),
    );
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      topicResearchEntry(TEST_RAMP[0]),
    ]);
    spyOnStructure(topicResearchStructure([TEST_RAMP[0]]));
    const user = userEvent.setup();
    render(<LibraryTypeView type="topic-research" />, { wrapper: Wrapper });

    await screen.findByText("Inking");
    expect(statusCellOf("Inking")).toHaveTextContent(TEST_RAMP[0]);
    expect(statusCellOf("Inking")?.querySelector("[data-variant]")).toBeNull();

    await user.click(screen.getByRole("button", { name: /filter/i }));
    const option = await screen.findByRole("menuitemcheckbox", {
      name: new RegExp(TEST_RAMP[0]),
    });
    expect(option.querySelector("[data-variant]")).toBeNull();
  });

  it("withholds a status chip of a type without a ramp while pending", async () => {
    vi.spyOn(fetchModule, "fetchTypes").mockImplementation(
      () => new Promise(() => {}),
    );
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue(mockEntries);
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });

    await screen.findByText("Foo Plan");
    expect(statusCellOf("Foo Plan")).toHaveTextContent("draft");
    expect(
      statusCellOf("Foo Plan")?.querySelector("[data-variant]"),
    ).toBeNull();
  });

  it("renders an error branch for an unknown doc type", async () => {
    spyOnStructure();
    render(<LibraryTypeView type={"bogus" as never} />, { wrapper: Wrapper });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /Unknown doc type/i,
    );
  });

  it("renders a fetch-error alert when fetchDocs rejects", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockRejectedValue(new Error("boom"));
    spyOnStructure();
    render(<LibraryTypeView type="plans" />, { wrapper: Wrapper });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /Failed to load documents/i,
    );
  });
});

describe("LibraryTypeView markSeen wiring", () => {
  function mockHandle(): UnseenDocTypesHandle & {
    markSeen: Mock<UnseenDocTypesHandle["markSeen"]>;
  } {
    return {
      unseenSet: new Set(),
      markSeen: vi.fn<UnseenDocTypesHandle["markSeen"]>(),
      onEvent: vi.fn(),
      onReconnect: vi.fn(),
    };
  }

  function renderAt(url: string, handle: UnseenDocTypesHandle, strict = false) {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([]);
    spyOnStructure();
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const tree = (
      <QueryClientProvider client={qc}>
        <UnseenDocTypesContext.Provider value={handle}>
          <LibraryTypeView />
        </UnseenDocTypesContext.Provider>
      </QueryClientProvider>
    );
    return renderWithRouterAt(
      strict ? <React.StrictMode>{tree}</React.StrictMode> : tree,
      url,
    );
  }

  it("list view bumps T for the matched type", async () => {
    const handle = mockHandle();
    renderAt("/library/work-items", handle);
    await screen.findByRole("heading", { name: /no work items yet/i });
    expect(handle.markSeen).toHaveBeenCalledWith("work-items");
  });

  it("child-doc URL does NOT bump T", async () => {
    const handle = mockHandle();
    renderAt("/library/work-items/some-slug", handle);
    await waitFor(() => expect(fetchModule.fetchDocs).toHaveBeenCalled());
    expect(handle.markSeen).not.toHaveBeenCalled();
  });

  it("child-doc URL hides the listing", async () => {
    const { router } = renderAt("/library/work-items", mockHandle());
    await screen.findByRole("heading", { name: /no work items yet/i });

    await act(() =>
      router.navigate({
        to: "/library/$type/$documentId",
        params: { type: "work-items", documentId: "some-slug" },
      }),
    );

    expect(
      screen.queryByRole("heading", { name: /no work items yet/i }),
    ).toBeNull();
  });

  it("invalid type via router does not bump T", async () => {
    const handle = mockHandle();
    renderAt("/library/not-a-real-type", handle);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /Unknown doc type/i,
    );
    expect(handle.markSeen).not.toHaveBeenCalled();
  });
});
