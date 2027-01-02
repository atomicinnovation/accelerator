import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import type React from "react";
import { describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../api/fetch";
import { queryKeys } from "../../api/query-keys";
import type { LatestPreview, LibraryStructureResponse } from "../../api/types";
import {
  declareSets,
  TEST_RAMP,
  TOPIC_RESEARCH_SET,
  withTestRamp,
} from "../../test/doc-types";
import { MemoryRouter } from "../../test/router-helpers";
import { LibraryOverviewHub } from "./LibraryOverviewHub";

const baseStructure: LibraryStructureResponse = {
  phases: [
    {
      id: "define",
      label: "Define",
      docTypes: [
        {
          id: "decisions",
          label: "Decisions",
          count: 3,
          filteredCount: 3,
          latest: {
            title: "Foo ADR",
            slug: "foo",
            modifiedAt: 1_700_000_000_000,
            status: null,
          },
          filterFacets: [],
        },
      ],
    },
    {
      id: "discover",
      label: "Discover",
      docTypes: [
        {
          id: "codebase-research",
          label: "Codebase research",
          count: 0,
          filteredCount: 0,
          latest: null,
          filterFacets: [],
        },
      ],
    },
    {
      id: "operate",
      label: "Operate",
      docTypes: [
        {
          id: "root-cause-analyses",
          label: "Root cause analyses",
          count: 2,
          filteredCount: 2,
          latest: {
            title: "Bash prefix defeats allowed-tools",
            slug: "bash-prefix",
            modifiedAt: 1_700_050_000_000,
            status: null,
          },
          filterFacets: [],
        },
      ],
    },
  ],
  templates: {
    id: "templates",
    label: "Templates",
    count: 4,
    filteredCount: 4,
    latest: {
      title: "adr",
      slug: null,
      modifiedAt: 1_700_100_000_000,
      status: null,
    },
    filterFacets: [],
  },
};

function makeWrapper(qc?: QueryClient) {
  const client =
    qc ?? new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={client}>
        <MemoryRouter>{children}</MemoryRouter>
      </QueryClientProvider>
    );
  };
}

describe("LibraryOverviewHub", () => {
  it("renders the eyebrow, title and subtitle", async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
      baseStructure,
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    expect(await screen.findByText("LIBRARY")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "All artifacts in meta/" }),
    ).toBeInTheDocument();
  });

  it("renders phase groupings driven by the server response", async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
      baseStructure,
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    expect(await screen.findByText("DEFINE")).toBeInTheDocument();
    expect(screen.getByText("DISCOVER")).toBeInTheDocument();
  });

  it("does NOT render a META/Templates section on the hub", async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
      baseStructure,
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    await screen.findByText("DEFINE");
    expect(screen.queryByText("META")).toBeNull();
    expect(screen.queryByText("Templates")).toBeNull();
  });

  it("renders a non-zero card as a link", async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
      baseStructure,
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    await screen.findByText("Decisions");
    const link = screen.getByRole("link", { name: /decisions/i });
    expect(link).toHaveAttribute("href", "/library/decisions");
  });

  it("renders the Operate RCA card linking to the RCA listing", async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
      baseStructure,
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    expect(await screen.findByText("OPERATE")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: /root cause analyses/i });
    expect(link).toHaveAttribute("href", "/library/root-cause-analyses");
  });

  it("renders a zero-count Operate RCA card identically to other empty cards", async () => {
    const emptyRca: LibraryStructureResponse = {
      ...baseStructure,
      phases: baseStructure.phases.map((p) =>
        p.id === "operate"
          ? {
              ...p,
              docTypes: [
                {
                  id: "root-cause-analyses",
                  label: "Root cause analyses",
                  count: 0,
                  filteredCount: 0,
                  latest: null,
                  filterFacets: [],
                },
              ],
            }
          : p,
      ),
    };
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(emptyRca);
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    // Zero-count cards stay clickable (deep-link to the empty list view) and
    // carry the "(no documents yet)" accessible name + "no docs yet" subtitle,
    // exactly like the zero-count Research card above.
    const link = await screen.findByRole("link", {
      name: /root cause analyses \(no documents yet\)/i,
    });
    expect(link).toHaveAttribute("href", "/library/root-cause-analyses");
  });

  it('renders a zero-count card as a link with "no docs yet" subtitle', async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
      baseStructure,
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    await screen.findByText("Codebase research");
    // Empty cards remain clickable (navigating to the list-view empty state)
    // but get a pinstripe pattern + altered hover via the `cardEmpty` class.
    const link = screen.getByRole("link", {
      name: /codebase research \(no documents yet\)/i,
    });
    expect(link).toHaveAttribute("href", "/library/codebase-research");
    expect(screen.getByText("no docs yet")).toBeInTheDocument();
  });

  it("renders the latest preview line for non-empty cards", async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
      baseStructure,
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    expect(await screen.findByText(/Foo ADR/)).toBeInTheDocument();
  });

  it("renders a loading placeholder while fetching", async () => {
    vi.spyOn(fetchModule, "fetchLibraryStructure").mockReturnValue(
      new Promise(() => {}),
    );
    render(<LibraryOverviewHub />, { wrapper: makeWrapper() });
    expect(await screen.findByText(/loading/i)).toBeInTheDocument();
  });

  it("reads from the canonical libraryStructure cache key (no selection arg)", async () => {
    // Pre-warm cache with the exact key the hub should subscribe to. The hub
    // must NOT introduce a selection-scoped key here — that would break the
    // dedup with RootLayout. We assert the rendered output matches the cache
    // entry, which only works if the hub subscribed to the same key.
    const fetchSpy = vi
      .spyOn(fetchModule, "fetchLibraryStructure")
      .mockImplementation(() => new Promise(() => {}));
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false, staleTime: Infinity } },
    });
    qc.setQueryData(queryKeys.libraryStructure(), baseStructure);
    render(<LibraryOverviewHub />, { wrapper: makeWrapper(qc) });
    await waitFor(() => screen.getByText("DEFINE"));
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  describe("status on a card", () => {
    const structureWithLatest = (
      topicResearch: Partial<LatestPreview>,
      decisions: Partial<LatestPreview> = {},
    ): LibraryStructureResponse => {
      const latest = (title: string, preview: Partial<LatestPreview>) => ({
        title,
        slug: null,
        modifiedAt: 1,
        status: null,
        ...preview,
      });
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
                latest: latest("Caching", topicResearch),
                filterFacets: [],
              },
              {
                id: "decisions",
                label: "Decisions",
                count: 1,
                filteredCount: 1,
                latest: latest("Foo ADR", decisions),
                filterFacets: [],
              },
            ],
          },
        ],
        templates: null,
      };
    };

    const cardOf = (label: string) => screen.getByRole("link", { name: label });

    it("shows a ramp type's latest status as its stage chip in sentence case", async () => {
      declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });
      vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
        structureWithLatest({ status: TEST_RAMP[1] }),
      );

      render(<LibraryOverviewHub />, { wrapper: makeWrapper() });

      const chip = await within(
        await screen.findByRole("link", { name: "Topic research" }),
      ).findByTestId("status-badge");
      expect(chip).toHaveAttribute("data-variant", "lifecycle-stage-2");
      expect(chip).toHaveTextContent("Inked");
    });

    it("shows no chip on a card whose type declares no ramp", async () => {
      declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });
      vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
        structureWithLatest({ status: TEST_RAMP[1] }, { status: "accepted" }),
      );

      render(<LibraryOverviewHub />, { wrapper: makeWrapper() });

      await within(
        await screen.findByRole("link", { name: "Topic research" }),
      ).findByTestId("status-badge");
      expect(
        within(cardOf("Decisions")).queryByTestId("status-badge"),
      ).toBeNull();
    });

    it("shows no chip when a ramp type's latest document has no status", async () => {
      declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });
      vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
        structureWithLatest({ status: null }),
      );

      render(<LibraryOverviewHub />, { wrapper: makeWrapper() });

      await screen.findByRole("link", { name: "Topic research" });
      await waitFor(() => expect(fetchModule.fetchTypes).toHaveBeenCalled());
      expect(screen.queryByTestId("status-badge")).toBeNull();
    });

    it("shows no chip while the ramp is pending", async () => {
      vi.spyOn(fetchModule, "fetchTypes").mockReturnValue(
        new Promise(() => {}),
      );
      vi.spyOn(fetchModule, "fetchLibraryStructure").mockResolvedValue(
        structureWithLatest({ status: TEST_RAMP[1] }),
      );

      render(<LibraryOverviewHub />, { wrapper: makeWrapper() });

      await screen.findByRole("link", { name: "Topic research" });
      expect(screen.queryByTestId("status-badge")).toBeNull();
    });
  });
});
