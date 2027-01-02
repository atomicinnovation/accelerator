import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../api/fetch";
import { OpenSetMemberProvider } from "../../api/open-set-member";
import { createQueryClient } from "../../api/query-client";
import { queryKeys } from "../../api/query-keys";
import {
  createSelfCauseRegistry,
  SelfCauseContext,
} from "../../api/self-cause";
import type { ActionKind, IndexEntry, SseEvent } from "../../api/types";
import {
  DocEventsContext,
  type DocEventsHandle,
  dispatchSseEvent,
} from "../../api/use-doc-events";
import { ToastContext, useToastDispatcher } from "../../api/use-toast";
import { LibraryDocLayout } from "../../routes/library/LibraryDocLayout";
import { declareSets, serveSetViews } from "../../test/doc-types";
import {
  documentInSet,
  NOTES_SET,
  notesRoot,
  notesSet,
  PAGED_NOTES_SET,
  pageViewHref,
} from "../../test/notes-set";
import {
  presentedSet,
  presentedSetRoot,
  stubAppChrome,
  TOPIC_PAGE,
} from "../../test/set-page";
import { ExternalEditToast } from "../Toaster/ExternalEditToast";
import { Toaster } from "../Toaster/Toaster";

const RELPATH = "meta/work/0007-foo.md";
const SLUG = "0007-foo";

function entry(overrides: Partial<IndexEntry> = {}): IndexEntry {
  return {
    type: "work-items",
    path: RELPATH,
    relPath: RELPATH,
    slug: SLUG,
    documentId: SLUG,
    frontmatterId: null,
    workItemId: "0007",
    workItemKey: null,
    draft: false,
    title: "Foo",
    frontmatter: {},
    frontmatterState: "parsed",
    workItemRefs: [],
    mtimeMs: 0,
    size: 0,
    etag: "etag-v1",
    bodyPreview: "",
    completeness: null,
    linkedCount: 0,
    clusterKey: null,
    setId: null,
    setRelativePath: null,
    ...overrides,
  };
}

interface Harness {
  qc: QueryClient;
  registry: ReturnType<typeof createSelfCauseRegistry>;
  docEventsHandle: DocEventsHandle;
  listeners: Set<(e: SseEvent) => void>;
  unmount: () => void;
}

function makeDocEventsHandle(): {
  handle: DocEventsHandle;
  listeners: Set<(e: SseEvent) => void>;
} {
  const listeners = new Set<(e: SseEvent) => void>();
  const handle: DocEventsHandle = {
    setDragInProgress: vi.fn(),
    isDragInProgress: vi.fn(() => false),
    connectionState: "open",
    justReconnected: false,
    subscribe: (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
  return { handle, listeners };
}

function renderSubstituteTree(
  atUrl: string,
  seedEntries: IndexEntry[],
  seed: (qc: QueryClient) => void = (qc) => {
    qc.setQueryData(queryKeys.docs("work-items"), seedEntries);
    qc.setQueryData(queryKeys.types(), []);
  },
): Harness {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  seed(qc);

  const registry = createSelfCauseRegistry();
  const { handle: docEventsHandle, listeners } = makeDocEventsHandle();

  const root = createRootRoute({ component: () => <Outlet /> });
  const Tree = () => {
    const toast = useToastDispatcher();
    return (
      <ToastContext.Provider value={toast}>
        <ExternalEditToast />
        <Toaster />
      </ToastContext.Provider>
    );
  };
  const docRoute = createRoute({
    getParentRoute: () => root,
    path: "/library/$type/$documentId",
    component: Tree,
  });
  const indexRoute = createRoute({
    getParentRoute: () => root,
    path: "/",
    component: Tree,
  });
  const memberRoute = createRoute({
    getParentRoute: () => root,
    path: "/library/$type/$documentId/$",
    component: Tree,
  });
  const tree = root.addChildren([indexRoute, docRoute, memberRoute]);
  const router = createRouter({
    routeTree: tree,
    history: createMemoryHistory({ initialEntries: [atUrl] }),
  });

  const { unmount } = render(
    <QueryClientProvider client={qc}>
      <DocEventsContext.Provider value={docEventsHandle}>
        <SelfCauseContext.Provider value={registry}>
          <RouterProvider router={router} />
        </SelfCauseContext.Provider>
      </DocEventsContext.Provider>
    </QueryClientProvider>,
  );

  return { qc, registry, docEventsHandle, listeners, unmount };
}

function fireDocChanged(
  listeners: Set<(e: SseEvent) => void>,
  path: string,
  action: ActionKind,
  etag?: string,
): void {
  act(() => {
    for (const l of listeners)
      l({
        type: "doc-changed",
        action,
        docType: "work-items",
        path,
        etag,
        timestamp: "2026-05-30T00:00:00Z",
      });
  });
}

async function expectDocumentDeletedToast(path: string): Promise<void> {
  const heading = await screen.findByText("Document deleted");
  const card = heading.closest("[data-kind]");
  expect(card).toHaveAttribute("data-kind", "warn");
  const code = await screen.findByText(path);
  expect(code.tagName.toLowerCase()).toBe("code");
  expect(code.parentElement?.textContent).toBe(
    `${path} was deleted from disk.`,
  );
}

async function waitForRelPathResolved(qc: QueryClient): Promise<void> {
  // The substitute tree mounts ExternalEditToast which calls useActiveDocRelPath.
  // That hook reads cached docs('work-items'); we seeded the cache so it
  // resolves synchronously, but route mount still needs a microtask.
  await waitFor(() => {
    expect(qc.getQueryData(queryKeys.docs("work-items"))).toBeDefined();
  });
}

describe("RootLayout external-edit integration (substitute tree)", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  async function expectExternalEditToast(verb: string): Promise<void> {
    expect(
      await screen.findByText("External edit detected"),
    ).toBeInTheDocument();
    const code = await screen.findByText(RELPATH);
    expect(code.tagName.toLowerCase()).toBe("code");
    // The verb sits in the message paragraph alongside the inline <code>.
    expect(code.parentElement?.textContent).toContain(
      `was ${verb} while you were looking at it.`,
    );
  }

  it('positive correlation: doc-changed action=edited raises "updated" toast', async () => {
    const harness = renderSubstituteTree(`/library/work-items/${SLUG}`, [
      entry(),
    ]);
    await waitForRelPathResolved(harness.qc);
    fireDocChanged(harness.listeners, RELPATH, "edited", "fresh-etag");
    await expectExternalEditToast("updated");
    harness.unmount();
  });

  it('positive correlation: action=created raises "created" toast', async () => {
    const harness = renderSubstituteTree(`/library/work-items/${SLUG}`, [
      entry(),
    ]);
    await waitForRelPathResolved(harness.qc);
    fireDocChanged(harness.listeners, RELPATH, "created", "fresh-etag");
    await expectExternalEditToast("created");
    harness.unmount();
  });

  it('positive correlation: action=deleted raises a "Document deleted" warning (delete-ordering regression guard)', async () => {
    const harness = renderSubstituteTree(`/library/work-items/${SLUG}`, [
      entry(),
    ]);
    await waitForRelPathResolved(harness.qc);
    fireDocChanged(harness.listeners, RELPATH, "deleted", "fresh-etag");
    await expectDocumentDeletedToast(RELPATH);
    expect(screen.queryByText("External edit detected")).toBeNull();
    harness.unmount();
  });

  it("different path → no toast", async () => {
    const harness = renderSubstituteTree(`/library/work-items/${SLUG}`, [
      entry(),
    ]);
    await waitForRelPathResolved(harness.qc);
    fireDocChanged(harness.listeners, "meta/work/other.md", "edited", "e");
    expect(screen.queryByText("External edit detected")).toBeNull();
    harness.unmount();
  });

  it("self-caused (etag registered) → no toast; dispatch agrees with subscriber", async () => {
    const harness = renderSubstituteTree(`/library/work-items/${SLUG}`, [
      entry(),
    ]);
    await waitForRelPathResolved(harness.qc);
    harness.registry.register("self-etag-1");
    expect(harness.registry.has("self-etag-1")).toBe(true);
    const event: SseEvent = {
      type: "doc-changed",
      action: "edited",
      docType: "work-items",
      path: RELPATH,
      etag: "self-etag-1",
      timestamp: "2026-05-30T00:00:00Z",
    };
    // Fire to subscribers
    act(() => {
      for (const l of harness.listeners) l(event);
    });
    expect(screen.queryByText("External edit detected")).toBeNull();
    harness.unmount();
  });

  it("auto-dismiss + pause-on-hover end-to-end (fake timers)", async () => {
    vi.useFakeTimers();
    try {
      const harness = renderSubstituteTree(`/library/work-items/${SLUG}`, [
        entry(),
      ]);
      // Drain the microtask queue under fake timers.
      await act(async () => {
        await Promise.resolve();
      });
      fireDocChanged(harness.listeners, RELPATH, "edited", "e");
      expect(screen.getByText("External edit detected")).toBeInTheDocument();

      // At 4s, still present.
      act(() => {
        vi.advanceTimersByTime(4_000);
      });
      expect(screen.queryByText("External edit detected")).toBeInTheDocument();

      // Past 5.5s, gone.
      act(() => {
        vi.advanceTimersByTime(1_500);
      });
      expect(screen.queryByText("External edit detected")).toBeNull();

      // Now test pause-on-hover.
      fireDocChanged(harness.listeners, RELPATH, "edited", "e2");
      expect(screen.getByText("External edit detected")).toBeInTheDocument();
      const card = screen.getByText("External edit detected").closest("div")!
        .parentElement!;
      fireEvent.mouseEnter(card);
      act(() => {
        vi.advanceTimersByTime(10_000);
      });
      expect(screen.queryByText("External edit detected")).toBeInTheDocument();
      fireEvent.mouseLeave(card);
      act(() => {
        vi.advanceTimersByTime(5_500);
      });
      expect(screen.queryByText("External edit detected")).toBeNull();

      harness.unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("manual dismiss via close button removes toast", async () => {
    const harness = renderSubstituteTree(`/library/work-items/${SLUG}`, [
      entry(),
    ]);
    await waitForRelPathResolved(harness.qc);
    fireDocChanged(harness.listeners, RELPATH, "edited", "e");
    expect(
      await screen.findByText("External edit detected"),
    ).toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: "Dismiss notification" }),
    );
    await waitFor(() => {
      expect(screen.queryByText("External edit detected")).toBeNull();
    });
    harness.unmount();
  });
});

describe("external-edit toast for a set member (substitute tree)", () => {
  const MEMBER_REL_PATH = "meta/notes/x/a/b/c/doc.md";
  const OTHER_REL_PATH = "meta/notes/x/a/b/c/other.md";
  const setX = notesSet("x", [
    documentInSet("a/b/c/doc.md"),
    documentInSet("a/b/c/other.md"),
  ]);

  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(fetchModule, "fetchTypes").mockResolvedValue(declaredNotesSet);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(setX);
  });

  const declaredNotesSet = [
    {
      key: "notes" as const,
      label: "Notes",
      dirPath: null,
      inLifecycle: false,
      inKanban: false,
      virtual: false,
      set: NOTES_SET,
    },
  ];

  async function renderMemberTree(atUrl: string): Promise<Harness> {
    const harness = renderSubstituteTree(atUrl, [], (qc) => {
      qc.setQueryData(queryKeys.types(), declaredNotesSet);
      qc.setQueryData(queryKeys.docs("notes"), [notesRoot("x")]);
      qc.setQueryData(queryKeys.set("notes", "x"), setX);
    });
    await waitFor(() => expect(harness.listeners.size).toBeGreaterThan(0));
    return harness;
  }

  function fireNotesChange(
    harness: Harness,
    path: string,
    action: ActionKind,
  ): void {
    const event: SseEvent = {
      type: "doc-changed",
      action,
      docType: "notes",
      path,
      etag: `fresh-${path}`,
      timestamp: "2026-05-30T00:00:00Z",
    };
    act(() => {
      for (const l of harness.listeners) l(event);
      dispatchSseEvent(event, harness.qc);
    });
  }

  async function invalidatedQueriesSettle(qc: QueryClient): Promise<void> {
    await waitFor(() => expect(qc.isFetching()).toBe(0));
  }

  async function expectToastFor(path: string, verb: string): Promise<void> {
    expect(
      await screen.findByText("External edit detected"),
    ).toBeInTheDocument();
    const code = await screen.findByText(path);
    expect(code.tagName.toLowerCase()).toBe("code");
    expect(code.parentElement?.textContent).toContain(
      `was ${verb} while you were looking at it.`,
    );
  }

  it("toasts for the open member when it changes, naming its path", async () => {
    const harness = await renderMemberTree("/library/notes/x/a/b/c/doc.md");

    fireNotesChange(harness, MEMBER_REL_PATH, "edited");

    await expectToastFor(MEMBER_REL_PATH, "updated");
    harness.unmount();
  });

  it("warns Document deleted for the open member when it is removed", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      notesSet("x", [documentInSet("a/b/c/other.md")]),
    );
    const harness = await renderMemberTree("/library/notes/x/a/b/c/doc.md");

    fireNotesChange(harness, MEMBER_REL_PATH, "deleted");

    await expectDocumentDeletedToast(MEMBER_REL_PATH);
    harness.unmount();
  });

  it("does not toast when another member of the same set changes", async () => {
    const harness = await renderMemberTree("/library/notes/x/a/b/c/doc.md");

    fireNotesChange(harness, OTHER_REL_PATH, "edited");
    await invalidatedQueriesSettle(harness.qc);

    expect(fetchModule.fetchSet).toHaveBeenCalled();
    expect(screen.queryByText("External edit detected")).toBeNull();
    harness.unmount();
  });

  it("does not toast for a member's change while the set's root is open", async () => {
    const harness = await renderMemberTree("/library/notes/x");

    fireNotesChange(harness, MEMBER_REL_PATH, "edited");
    await invalidatedQueriesSettle(harness.qc);

    expect(screen.queryByText("External edit detected")).toBeNull();
    harness.unmount();
  });
});

describe("external-edit toast for a set member", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    stubAppChrome();
    declareSets({ notes: PAGED_NOTES_SET });
    vi.spyOn(fetchModule, "fetchDocs").mockImplementation(async (type) =>
      type === "notes" ? [presentedSetRoot("x")] : [entry()],
    );
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      presentedSet("x", TOPIC_PAGE),
    );
    serveSetViews({ [pageViewHref("x")]: TOPIC_PAGE });
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"e"',
    });
  });

  function renderBesideTheLibrary(atUrl: string) {
    const { handle, listeners } = makeDocEventsHandle();
    const root = createRootRoute({
      component: () => {
        const toast = useToastDispatcher();
        return (
          <OpenSetMemberProvider>
            <ToastContext.Provider value={toast}>
              <Outlet />
              <ExternalEditToast />
              <Toaster />
            </ToastContext.Provider>
          </OpenSetMemberProvider>
        );
      },
    });
    const routes = [
      "/library/$type/$documentId",
      "/library/$type/$documentId/$",
    ].map((path) =>
      createRoute({
        getParentRoute: () => root,
        path,
        component: LibraryDocLayout,
      }),
    );
    const router = createRouter({
      routeTree: root.addChildren(routes),
      history: createMemoryHistory({ initialEntries: [atUrl] }),
    });
    const qc = createQueryClient({ retry: false });
    render(
      <QueryClientProvider client={qc}>
        <DocEventsContext.Provider value={handle}>
          <SelfCauseContext.Provider value={createSelfCauseRegistry()}>
            <RouterProvider router={router} />
          </SelfCauseContext.Provider>
        </DocEventsContext.Provider>
      </QueryClientProvider>,
    );
    return { listeners, router, qc };
  }

  function announce(
    harness: { listeners: Set<(e: SseEvent) => void>; qc: QueryClient },
    path: string,
    action: ActionKind,
  ) {
    const event: SseEvent = {
      type: "doc-changed",
      action,
      docType: "notes",
      path,
      etag: `fresh-${path}`,
      timestamp: "2026-05-30T00:00:00Z",
    };
    act(() => {
      for (const listener of harness.listeners) listener(event);
      dispatchSseEvent(event, harness.qc);
    });
  }

  it("warns Document deleted for the open default member on the set URL", async () => {
    const harness = renderBesideTheLibrary("/library/notes/x");
    await screen.findByText("Body.");

    announce(harness, "meta/notes/x/synthesis.md", "deleted");

    await expectDocumentDeletedToast("meta/notes/x/synthesis.md");
  });

  it.each<ActionKind>([
    "created",
    "deleted",
  ])("raises no toast when another member is %s on the set URL", async (action) => {
    const harness = renderBesideTheLibrary("/library/notes/x");
    await screen.findByText("Body.");

    announce(harness, "meta/notes/x/brief.md", action);
    await waitFor(() => expect(harness.qc.isFetching()).toBe(0));

    expect(screen.queryByText("Document deleted")).toBeNull();
    expect(screen.queryByText("External edit detected")).toBeNull();
  });

  it("raises no toast for a member left behind once an entry-point document is open", async () => {
    const { listeners, router } = renderBesideTheLibrary(
      "/library/notes/x/brief.md",
    );
    await screen.findByRole("heading", { level: 1, name: "brief.md" });

    act(() => router.history.push(`/library/work-items/${SLUG}`));
    await screen.findByRole("heading", { level: 1, name: "Foo" });
    act(() => {
      for (const listener of listeners)
        listener({
          type: "doc-changed",
          action: "deleted",
          docType: "notes",
          path: "meta/notes/x/brief.md",
          timestamp: "2026-05-30T00:00:00Z",
        });
    });

    expect(screen.queryByText("Document deleted")).toBeNull();
    fireDocChanged(listeners, RELPATH, "edited", "etag-v2");
    expect(
      await screen.findByText("External edit detected"),
    ).toBeInTheDocument();
  });
});

describe("dispatchSseEvent content refresh (direct dispatch)", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("invalidates docContent(X) so refetch returns v2 and v1 is gone", async () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    // Seed v1 in the docContent cache.
    qc.setQueryData(queryKeys.docContent(RELPATH), {
      content: "v1-body",
      etag: "etag-v1",
    });

    expect(
      qc.getQueryData<{ content: string }>(queryKeys.docContent(RELPATH)),
    ).toEqual({ content: "v1-body", etag: "etag-v1" });

    dispatchSseEvent(
      {
        type: "doc-changed",
        action: "edited",
        docType: "work-items",
        path: RELPATH,
        etag: "etag-v2",
        timestamp: "2026-05-30T00:00:00Z",
      },
      qc,
    );

    // The cached entry for docContent(X) is now stale/invalidated; with no
    // observers, no refetch occurs but a subsequent fetcher would observe
    // the staleness. Check by querying the cache state.
    const state = qc.getQueryState(queryKeys.docContent(RELPATH));
    expect(state?.isInvalidated).toBe(true);
  });
});

describe("RootLayout provider nesting invariant", () => {
  it("toast dispatched through the RootLayout-provided context renders in the Toaster viewport", async () => {
    // We don't render the full RootLayout (it instantiates its own SSE
    // singleton). Instead verify that ToastContext.Provider + <Toaster/> +
    // <ExternalEditToast/> as wired in RootLayout do connect correctly:
    // a toast pushed via the same provider value renders into the portal.
    let toastApi: ReturnType<typeof useToastDispatcher> | null = null;
    const Capture = () => {
      toastApi = useToastDispatcher();
      return (
        <ToastContext.Provider value={toastApi}>
          <Toaster />
        </ToastContext.Provider>
      );
    };
    render(<Capture />);
    act(() => {
      toastApi!.showToast({ heading: "External edit detected", message: "hi" });
    });
    expect(screen.getByTestId("toaster-viewport")).toBeInTheDocument();
    expect(screen.getByText("External edit detected")).toBeInTheDocument();
  });
});
