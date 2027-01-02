import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../api/fetch";
import type { ConnectionState } from "../../api/reconnecting-event-source";
import type { ActivityEvent, SseEvent } from "../../api/types";
import type { DocEventsHandle } from "../../api/use-doc-events";
import * as docEventsModule from "../../api/use-doc-events";
import { renderWithRouterAt } from "../../test/router-helpers";
import { ActivityFeed } from "./ActivityFeed";
import styles from "./ActivityFeed.module.css";

vi.mock("../../api/use-doc-events", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("../../api/use-doc-events")>();
  return {
    ...actual,
    useDocEventsContext: vi.fn(),
  };
});
vi.mock("../../api/fetch", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/fetch")>();
  return {
    ...actual,
    fetchActivity: vi.fn(),
    fetchDocs: vi.fn(),
  };
});

interface MountResult {
  getListener: () => ((e: SseEvent) => void) | undefined;
  queryClient: QueryClient;
}

function mockHandle(overrides: Partial<DocEventsHandle> = {}): DocEventsHandle {
  return {
    setDragInProgress: vi.fn(),
    isDragInProgress: vi.fn(() => false),
    connectionState: "open",
    justReconnected: false,
    subscribe: () => () => {},
    ...overrides,
  };
}

function mountWith({
  initial,
  connectionState = "open" as const,
}: {
  initial: ActivityEvent[] | Promise<ActivityEvent[]>;
  connectionState?: ConnectionState;
}): MountResult {
  let captured: ((e: SseEvent) => void) | undefined;
  vi.mocked(fetchModule.fetchActivity).mockReturnValue(
    initial instanceof Promise ? initial : Promise.resolve(initial),
  );
  vi.mocked(docEventsModule.useDocEventsContext).mockReturnValue(
    mockHandle({
      connectionState,
      subscribe: (listener) => {
        captured = listener;
        return () => {};
      },
    }),
  );
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  renderWithRouterAt(
    <QueryClientProvider client={queryClient}>
      <ActivityFeed />
    </QueryClientProvider>,
  );
  return { getListener: () => captured, queryClient };
}

function makeEvent(overrides: Partial<ActivityEvent> = {}): ActivityEvent {
  return {
    action: "edited",
    docType: "plans",
    path: "meta/plans/foo.md",
    timestamp: "2026-05-13T12:00:00Z",
    documentId: "foo",
    ...overrides,
  };
}

function makeSseEvent(
  overrides: Partial<Extract<SseEvent, { type: "doc-changed" }>> = {},
): SseEvent {
  return {
    type: "doc-changed",
    action: "edited",
    docType: "plans",
    path: "meta/plans/foo.md",
    etag: "sha256-abc",
    timestamp: "2026-05-13T12:00:00Z",
    ...overrides,
  };
}

describe("ActivityFeed", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("refetches the feed once on a doc-changed event and shows the server's rows", async () => {
    const old = makeEvent({
      path: "meta/plans/old.md",
      timestamp: "2026-05-13T10:00:00Z",
    });
    const created = makeEvent({
      action: "created",
      path: "meta/plans/new.md",
      timestamp: "2026-05-13T11:00:00Z",
    });
    const { getListener } = mountWith({ initial: [old] });
    await screen.findByText(/old\.md/);
    vi.mocked(fetchModule.fetchActivity).mockResolvedValue([created, old]);

    act(() => {
      getListener()!(
        makeSseEvent({ action: "created", path: "meta/plans/new.md" }),
      );
    });

    await screen.findByText(/new\.md/);
    expect(fetchModule.fetchActivity).toHaveBeenCalledTimes(2);
    const items = screen.getAllByRole("listitem");
    expect(items[0].textContent).toMatch(/created/);
    expect(items[0].textContent).toMatch(/new\.md/);
    expect(items[1].textContent).toMatch(/old\.md/);
  });

  it("shows a change that lands while the feed is first loading", async () => {
    const { getListener } = mountWith({
      initial: new Promise<ActivityEvent[]>(() => {}),
    });
    await waitFor(() => expect(getListener()).toBeDefined());
    vi.mocked(fetchModule.fetchActivity).mockResolvedValue([
      makeEvent({ path: "meta/plans/new.md" }),
    ]);

    act(() => {
      getListener()!(
        makeSseEvent({ action: "created", path: "meta/plans/new.md" }),
      );
    });

    expect(await screen.findByText(/new\.md/)).toBeInTheDocument();
  });

  it("refetches on an event this tab caused and shows the row the server recorded", async () => {
    const { getListener } = mountWith({ initial: [] });
    await screen.findByTestId("activity-empty");
    vi.mocked(fetchModule.fetchActivity).mockResolvedValue([
      makeEvent({ path: "meta/work/0001-mine.md" }),
    ]);

    act(() => {
      getListener()!(
        makeSseEvent({
          docType: "work-items",
          path: "meta/work/0001-mine.md",
          etag: "sha256-written-by-this-tab",
        }),
      );
    });

    await waitFor(() =>
      expect(fetchModule.fetchActivity).toHaveBeenCalledTimes(2),
    );
    await screen.findByText(/0001-mine\.md/);
  });

  it("does not refetch on events other than doc-changed", async () => {
    const old = makeEvent({ path: "meta/plans/old.md" });
    const { getListener } = mountWith({ initial: [old] });
    await screen.findByText(/old\.md/);

    act(() => {
      getListener()!({
        type: "doc-invalid",
        docType: "plans",
        path: "meta/plans/old.md",
      });
      getListener()!({
        type: "template-changed",
        template: "plan",
        timestamp: "2026-05-13T11:00:00Z",
      });
      getListener()!({ type: "resync" });
    });

    await act(async () => {});
    expect(fetchModule.fetchActivity).toHaveBeenCalledTimes(1);
  });
  it("shows one row for a set whose members changed, as the server rolls them up", async () => {
    const root = "meta/research/topics/s/manifest.md";
    const { getListener } = mountWith({ initial: [] });
    await screen.findByTestId("activity-empty");
    vi.mocked(fetchModule.fetchActivity).mockResolvedValue([
      makeEvent({ docType: "topic-research", path: root }),
    ]);

    act(() => {
      for (const member of ["brief.md", "outline.md", "findings/01-a.md"]) {
        getListener()!(
          makeSseEvent({
            docType: "topic-research",
            path: `meta/research/topics/s/${member}`,
          }),
        );
      }
    });

    await screen.findByText(/manifest\.md/);
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(screen.queryByText(/brief\.md/)).toBeNull();
  });
  it("shows LIVE badge when connectionState is open", async () => {
    mountWith({ initial: [makeEvent()] });
    await screen.findByText(/foo\.md/);
    expect(screen.getByTestId("activity-live-badge")).toHaveTextContent("LIVE");
  });

  it("hides LIVE badge when connectionState is closed", async () => {
    mountWith({ initial: [makeEvent()], connectionState: "closed" });
    await screen.findByText(/foo\.md/);
    expect(screen.queryByTestId("activity-live-badge")).toBeNull();
  });

  it("refreshes relative-times on each 60s tick", async () => {
    const NOW = new Date("2026-05-13T12:00:30Z").getTime();
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
    try {
      const ev = makeEvent({ timestamp: "2026-05-13T12:00:30Z" });
      mountWith({ initial: [ev] });
      // Flush React Query's microtasks under fake timers.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      expect(screen.getByText(/0s ago/)).toBeTruthy();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(60_000);
      });
      expect(screen.getByText(/1m ago/)).toBeTruthy();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(60_000);
      });
      expect(screen.getByText(/2m ago/)).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });

  it("fetches the initial history with limit=5", async () => {
    mountWith({ initial: [makeEvent()] });
    await screen.findByText(/foo\.md/);
    expect(fetchModule.fetchActivity).toHaveBeenCalledWith(5);
  });

  it("renders an empty state when history is empty", async () => {
    mountWith({ initial: [] });
    await screen.findByTestId("activity-empty");
    expect(screen.getByTestId("activity-empty")).toHaveTextContent(
      "No recent activity",
    );
    expect(screen.queryByRole("listitem")).toBeNull();
  });

  it("shows neither empty state nor rows while loading", () => {
    // Never-resolving fetch — render synchronously and assert the
    // intermediate state has no flashing empty placeholder.
    mountWith({ initial: new Promise<ActivityEvent[]>(() => {}) });
    expect(screen.queryByTestId("activity-empty")).toBeNull();
    expect(screen.queryByRole("listitem")).toBeNull();
  });
});

function rowItems(): HTMLElement[] {
  return screen.getAllByRole("listitem");
}

function rowHref(item: HTMLElement): string | null {
  return within(item).queryByRole("link")?.getAttribute("href") ?? null;
}

function rowHrefs(): Array<string | null> {
  return rowItems().map(rowHref);
}

const NEWER = "2026-05-13T11:00:00Z";
const OLDER = "2026-05-13T10:00:00Z";

describe("ActivityFeed row links", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("links each row by the document id it carries", async () => {
    mountWith({
      initial: [
        makeEvent({
          docType: "topic-research",
          path: "meta/research/topics/a/manifest.md",
          documentId: "a",
          timestamp: NEWER,
        }),
        makeEvent({
          docType: "topic-research",
          path: "meta/research/topics/b/manifest.md",
          documentId: "b",
          timestamp: OLDER,
        }),
      ],
    });

    await screen.findAllByRole("link");
    expect(rowHrefs()).toEqual([
      "/library/topic-research/a",
      "/library/topic-research/b",
    ]);
  });

  it("fetches no doc listing to link its rows", async () => {
    const { getListener } = mountWith({ initial: [makeEvent()] });
    await screen.findByRole("link");

    act(() => getListener()!(makeSseEvent()));

    await waitFor(() =>
      expect(fetchModule.fetchActivity).toHaveBeenCalledTimes(2),
    );
    expect(fetchModule.fetchDocs).not.toHaveBeenCalled();
  });

  it("renders the row of a document that is gone without a link affordance", async () => {
    mountWith({
      initial: [
        makeEvent({
          path: "meta/plans/gone.md",
          documentId: null,
          timestamp: NEWER,
        }),
        makeEvent({ path: "meta/plans/kept.md", timestamp: OLDER }),
      ],
    });
    await screen.findByText(/gone\.md/);

    const [unlinked, linked] = rowItems();
    expect(unlinked).toHaveTextContent(/Plans/);
    expect(unlinked).toHaveTextContent(/edited/);
    expect(unlinked).toHaveTextContent(/gone\.md/);
    expect(within(unlinked).queryByRole("link")).toBeNull();
    expect(unlinked.querySelector(`.${styles.row}`)).not.toBeNull();
    expect(unlinked.querySelector(`.${styles.linkedRow}`)).toBeNull();
    expect(linked.querySelector(`.${styles.linkedRow}`)).not.toBeNull();
  });
});
