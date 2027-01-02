import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { render, renderHook, screen, waitFor } from "@testing-library/react";
import type React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { LibraryDocLayout } from "../routes/library/LibraryDocLayout";
import {
  declareNoSets,
  declareSet,
  serveSetViews,
  TOPIC_RESEARCH_SET,
} from "../test/doc-types";
import {
  documentInSet,
  NOTES_SET,
  notesRoot,
  notesSet,
  PAGED_NOTES_SET,
  pageViewHref,
} from "../test/notes-set";
import { presentedSet, presentedSetRoot, TOPIC_PAGE } from "../test/set-page";
import * as fetchModule from "./fetch";
import {
  OpenSetMemberProvider,
  usePublishOpenSetMember,
} from "./open-set-member";
import { createQueryClient } from "./query-client";
import { queryKeys } from "./query-keys";
import type { IndexEntry, SetPageDocument } from "./types";
import { useActiveDocRelPath } from "./use-active-doc-relpath";

function entry(overrides: Partial<IndexEntry>): IndexEntry {
  return {
    type: "work-items",
    path: "meta/work/0007-foo.md",
    relPath: "meta/work/0007-foo.md",
    slug: "0007-foo",
    documentId: "0007-foo",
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
    etag: "e",
    bodyPreview: "",
    completeness: null,
    linkedCount: 0,
    clusterKey: null,
    setId: null,
    setRelativePath: null,
    ...overrides,
  };
}

interface SetPagePublishing {
  watchedMember: string | null;
}

function Publisher({ watchedMember }: SetPagePublishing) {
  usePublishOpenSetMember(watchedMember);
  return null;
}

function makeRouterWrapper(atUrl: string, publishing?: SetPagePublishing) {
  const root = createRootRoute({
    component: () => (
      <OpenSetMemberProvider>
        {publishing && <Publisher {...publishing} />}
        <Outlet />
      </OpenSetMemberProvider>
    ),
  });
  const Capture = ({
    captureRef,
  }: {
    captureRef: { current: string | undefined };
  }) => {
    captureRef.current = useActiveDocRelPath();
    return null;
  };
  const captureRef: { current: string | undefined } = { current: undefined };
  const indexRoute = createRoute({
    getParentRoute: () => root,
    path: "/",
    component: () => <Capture captureRef={captureRef} />,
  });
  const typeRoute = createRoute({
    getParentRoute: () => root,
    path: "/library/$type",
    component: () => <Capture captureRef={captureRef} />,
  });
  const docRoute = createRoute({
    getParentRoute: () => root,
    path: "/library/$type/$documentId",
    component: () => <Capture captureRef={captureRef} />,
  });
  const memberRoute = createRoute({
    getParentRoute: () => root,
    path: "/library/$type/$documentId/$",
    component: () => <Capture captureRef={captureRef} />,
  });
  const tree = root.addChildren([indexRoute, typeRoute, docRoute, memberRoute]);
  const router = createRouter({
    routeTree: tree,
    history: createMemoryHistory({ initialEntries: [atUrl] }),
  });
  return { router, captureRef };
}

function makeWrapper(
  qc: QueryClient,
  atUrl: string,
  publishing?: SetPagePublishing,
) {
  const { router, captureRef } = makeRouterWrapper(atUrl, publishing);
  function Wrapper({ children: _children }: { children?: React.ReactNode }) {
    return (
      <QueryClientProvider client={qc}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    );
  }
  return { Wrapper, captureRef };
}

function renderAt(atUrl: string, publishing?: SetPagePublishing) {
  const qc = new QueryClient();
  const { Wrapper, captureRef } = makeWrapper(qc, atUrl, publishing);
  const utils = renderHook(() => null, { wrapper: Wrapper as any });
  return { captureRef, utils, qc };
}

describe("useActiveDocRelPath", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    declareNoSets();
  });

  it("returns nothing for a set root's filename", async () => {
    declareSet("topic-research", TOPIC_RESEARCH_SET);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      entry({
        type: "topic-research",
        relPath: "meta/research/topics/x/manifest.md",
        documentId: "x",
        slug: null,
        setId: "x",
        setRelativePath: "manifest.md",
      }),
    ]);
    const { captureRef, qc } = renderAt("/library/topic-research/manifest");
    await waitFor(() => {
      expect(qc.getQueryState(queryKeys.types())?.status).toBe("success");
      expect(qc.getQueryState(queryKeys.docs("topic-research"))?.status).toBe(
        "success",
      );
    });
    expect(captureRef.current).toBeUndefined();
  });

  it("returns a member's project-relative path at its URL", async () => {
    declareSet("notes", NOTES_SET);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      notesSet("x", [documentInSet("a/b/c/doc.md")]),
    );
    const { captureRef } = renderAt("/library/notes/x/a/b/c/doc.md");
    await waitFor(() =>
      expect(captureRef.current).toBe("meta/notes/x/a/b/c/doc.md"),
    );
  });

  it("returns the root's path at the set's URL", async () => {
    declareSet("notes", NOTES_SET);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    const { captureRef } = renderAt("/library/notes/x");
    await waitFor(() =>
      expect(captureRef.current).toBe("meta/notes/x/index.md"),
    );
  });

  it("returns entry.relPath when slug matches", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      entry({ slug: "0007-foo", relPath: "meta/work/0007-foo.md" }),
    ]);
    const { captureRef } = renderAt("/library/work-items/0007-foo");
    await waitFor(() =>
      expect(captureRef.current).toBe("meta/work/0007-foo.md"),
    );
  });

  it("matches by filename stem when the slug differs", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      entry({ slug: "something-else", relPath: "meta/work/0007-foo.md" }),
    ]);
    const { captureRef } = renderAt("/library/work-items/0007-foo");
    await waitFor(() =>
      expect(captureRef.current).toBe("meta/work/0007-foo.md"),
    );
  });

  it.each([
    ["id", "0007"],
    ["slug", "foo"],
    ["filename stem", "0007-foo"],
  ])("resolves a document addressed by its %s", async (_, documentId) => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      entry({
        documentId: "0007",
        slug: "foo",
        relPath: "meta/work/0007-foo.md",
      }),
    ]);
    const { captureRef } = renderAt(`/library/work-items/${documentId}`);
    await waitFor(() =>
      expect(captureRef.current).toBe("meta/work/0007-foo.md"),
    );
  });

  it("returns undefined off a doc route", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([]);
    const { captureRef } = renderAt("/");
    // Give effects a tick.
    await waitFor(() => {
      // No assertion failure expected — value remains undefined
      expect(captureRef.current).toBeUndefined();
    });
  });

  it("returns undefined when docs list unloaded or unmatched", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      entry({ slug: "other", relPath: "meta/work/other.md" }),
    ]);
    const { captureRef } = renderAt("/library/work-items/0007-foo");
    await waitFor(() => {
      // After settling, no match → undefined
      expect(captureRef.current).toBeUndefined();
    });
  });

  it("returns undefined for an invalid type (query disabled)", async () => {
    const spy = vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([]);
    const { captureRef } = renderAt("/library/not-a-real-type/abc");
    await waitFor(() => {
      expect(captureRef.current).toBeUndefined();
    });
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("useActiveDocRelPath while a set page is mounted", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    declareSet("notes", PAGED_NOTES_SET);
  });

  it("is the member the set page watches, reading no set on its behalf", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    const set = vi.spyOn(fetchModule, "fetchSet");
    const { captureRef, qc } = renderAt("/library/notes/x/brief.md", {
      watchedMember: "meta/notes/x/brief.md",
    });

    await waitFor(() =>
      expect(qc.getQueryState(queryKeys.docs("notes"))?.status).toBe("success"),
    );
    expect(captureRef.current).toBe("meta/notes/x/brief.md");
    expect(set).not.toHaveBeenCalled();
  });

  it("is nothing while the set page watches no member", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    const { captureRef } = renderAt("/library/notes/x", {
      watchedMember: null,
    });

    await waitFor(() => expect(captureRef.current).toBeUndefined());
  });
});

describe("useActiveDocRelPath beside the set page", () => {
  function renderBesideSetPage(atUrl: string) {
    const captured: { current: string | undefined } = { current: undefined };
    const Capture = () => {
      captured.current = useActiveDocRelPath();
      return null;
    };
    const Page = () => (
      <>
        <LibraryDocLayout />
        <Capture />
      </>
    );
    const root = createRootRoute({
      component: () => (
        <OpenSetMemberProvider>
          <Outlet />
        </OpenSetMemberProvider>
      ),
    });
    const docRoute = createRoute({
      getParentRoute: () => root,
      path: "/library/$type/$documentId",
      component: Page,
    });
    const memberRoute = createRoute({
      getParentRoute: () => root,
      path: "/library/$type/$documentId/$",
      component: Page,
    });
    const router = createRouter({
      routeTree: root.addChildren([docRoute, memberRoute]),
      history: createMemoryHistory({ initialEntries: [atUrl] }),
    });
    const client = createQueryClient({ retry: false });
    render(
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    return { captured, client, router };
  }

  function servePage(page: SetPageDocument) {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
      presentedSetRoot("x"),
    ]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      presentedSet("x", page),
    );
    serveSetViews({ [pageViewHref("x")]: page });
    vi.spyOn(fetchModule, "fetchDocContent").mockResolvedValue({
      content: "Body.",
      etag: '"e"',
    });
  }

  beforeEach(() => {
    vi.restoreAllMocks();
    declareSet("notes", PAGED_NOTES_SET);
    servePage(TOPIC_PAGE);
  });

  it("is the default member's project path on the set URL", async () => {
    const { captured } = renderBesideSetPage("/library/notes/x");

    await waitFor(() =>
      expect(captured.current).toBe("meta/notes/x/synthesis.md"),
    );
  });

  it("is a member URL's member", async () => {
    const { captured } = renderBesideSetPage("/library/notes/x/brief.md");

    await waitFor(() => expect(captured.current).toBe("meta/notes/x/brief.md"));
  });

  it("is nothing when the view names no default", async () => {
    servePage({ ...TOPIC_PAGE, defaultMember: null });
    const { captured, client } = renderBesideSetPage("/library/notes/x");

    await waitFor(() => expect(client.isFetching()).toBe(0));
    await screen.findByRole("navigation", { name: "Set navigation" });
    expect(captured.current).toBeUndefined();
  });

  it("is nothing at a path that names no member", async () => {
    const { captured } = renderBesideSetPage("/library/notes/x/nowhere.md");

    await screen.findByText("No document at this path");
    expect(captured.current).toBeUndefined();
  });

  it("is still a member removed while it is being read", async () => {
    const { captured, client } = renderBesideSetPage(
      "/library/notes/x/brief.md",
    );
    await screen.findByText("Body.");
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue({
      ...presentedSet("x", TOPIC_PAGE),
      members: presentedSet("x", TOPIC_PAGE).members.filter(
        (member) => member.setRelativePath !== "brief.md",
      ),
    });

    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });

    await screen.findByRole("status", { name: "Document removed" });
    expect(captured.current).toBe("meta/notes/x/brief.md");
  });

  it("is still the member being shown after the view's default changes and the page remounts", async () => {
    const { captured, client, router } =
      renderBesideSetPage("/library/notes/x");
    await waitFor(() =>
      expect(captured.current).toBe("meta/notes/x/synthesis.md"),
    );
    servePage({ ...TOPIC_PAGE, defaultMember: "brief.md" });
    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });

    router.history.push("/library/notes/x/outline.md");
    await waitFor(() =>
      expect(captured.current).toBe("meta/notes/x/outline.md"),
    );
    router.history.push("/library/notes/x");

    await screen.findByRole("heading", { level: 1, name: "brief.md" });
    expect(captured.current).toBe("meta/notes/x/brief.md");
  });
});
