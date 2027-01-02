import { type QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { act, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import * as fetchModule from "../api/fetch";
import { setMemberLink } from "../api/library-document-address";
import { createQueryClient } from "../api/query-client";
import { queryKeys } from "../api/query-keys";
import contract from "../api/testing/server-contract.json";
import type { IndexEntry, SetPageDocument, SetResponse } from "../api/types";
import type { FetchedBody } from "../api/use-open-document";
import { routerOptions } from "../router";
import { SetMemberLinksProvider } from "../routes/library/set-page/set-member-links";
import {
  documentInSet,
  notesRoot,
  pagedNotesSet,
  pageViewHref,
} from "./notes-set";
import { renderWithRouterAt } from "./router-helpers";

export const TEST_SET = { type: "notes", id: "week" } as const;

export function memberHref(path: string): string {
  return `/library/${TEST_SET.type}/${TEST_SET.id}/${path}`;
}

export function renderInSet(ui: React.ReactNode, atUrl = "/") {
  return renderWithRouterAt(
    <SetMemberLinksProvider
      linkToMember={(path) => setMemberLink(TEST_SET.type, TEST_SET.id, path)}
    >
      {ui}
    </SetMemberLinksProvider>,
    atUrl,
  );
}

export const TOPIC_PAGE = contract.topicPage as SetPageDocument;
export const UNTRUSTED_TOPIC_PAGE =
  contract.untrustedTopicPage as SetPageDocument;

export function presentedSetRoot(setId: string): IndexEntry {
  return notesRoot(setId, {
    path: `/p/meta/notes/${setId}/manifest.md`,
    relPath: `meta/notes/${setId}/manifest.md`,
    setRelativePath: "manifest.md",
  });
}

export function presentedSet(
  setId: string,
  page: SetPageDocument,
  overrides: Partial<SetResponse> = {},
): SetResponse {
  const set = pagedNotesSet(
    setId,
    page.members
      .filter((member) => member.path !== "manifest.md")
      .map((member) => documentInSet(member.path, { title: member.path })),
  );
  return {
    ...set,
    root: documentInSet("manifest.md", { title: `Set ${setId}` }),
    ...overrides,
  };
}

export function bodyPathOf(setId: string, path: string): string {
  return `meta/notes/${setId}/${path}`;
}

export function renderAppAt(
  url: string,
  queryClient = createQueryClient({ retry: false }),
) {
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

export function stubAppChrome() {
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
}

export function serveBodies(bodies: Record<string, string>) {
  return vi
    .spyOn(fetchModule, "fetchDocContent")
    .mockImplementation((relPath) =>
      relPath in bodies
        ? Promise.resolve({ content: bodies[relPath], etag: `"e-${relPath}"` })
        : Promise.reject(
            new fetchModule.FetchError(404, `GET /api/docs/${relPath}: 404`),
          ),
    );
}

export interface ServedTopicSets {
  pages: Record<string, SetPageDocument | number>;
  sets: Record<string, SetResponse | number>;
  bodies: Record<string, string | FetchedBody | number>;
}

function failure(status: number, what: string) {
  return Promise.reject(
    new fetchModule.FetchError(status, `${what}: ${status}`),
  );
}

export function serveTopicSets(setIds: string[]): ServedTopicSets {
  const served: ServedTopicSets = {
    pages: Object.fromEntries(setIds.map((id) => [id, TOPIC_PAGE])),
    sets: Object.fromEntries(
      setIds.map((id) => [id, presentedSet(id, TOPIC_PAGE)]),
    ),
    bodies: Object.fromEntries(
      setIds.flatMap((id) =>
        TOPIC_PAGE.members.map((member) => [
          bodyPathOf(id, member.path),
          `The body of ${id}/${member.path}.`,
        ]),
      ),
    ),
  };
  vi.spyOn(fetchModule, "fetchDocs").mockImplementation(async () =>
    Object.keys(served.sets).map(presentedSetRoot),
  );
  vi.spyOn(fetchModule, "fetchSet").mockImplementation(async (_, setId) => {
    const set = served.sets[setId];
    return typeof set === "number" || set === undefined
      ? failure(set ?? 404, setId)
      : set;
  });
  vi.spyOn(fetchModule, "fetchSetView").mockImplementation(async (view) => {
    const id = Object.keys(served.pages).find(
      (setId) => pageViewHref(setId) === view.href,
    );
    const page = id === undefined ? 404 : served.pages[id];
    return typeof page === "number" ? failure(page, view.href) : page;
  });
  vi.spyOn(fetchModule, "fetchDocContent").mockImplementation(
    async (relPath) => {
      const body = served.bodies[relPath];
      if (typeof body === "number" || body === undefined) {
        return failure(body ?? 404, relPath);
      }
      return typeof body === "string"
        ? { content: body, etag: `"e-${relPath}"` }
        : body;
    },
  );
  return served;
}

export function openMemberTitled(title: string) {
  return screen.findByRole("heading", { level: 1, name: title });
}

export function setNavigation() {
  return screen.findByRole("navigation", { name: "Set navigation" });
}

export async function invalidateSet(client: QueryClient, setId = "x") {
  await act(() =>
    client.invalidateQueries({ queryKey: queryKeys.set("notes", setId) }),
  );
}

export function cacheSet(client: QueryClient, setId = "x") {
  const set = presentedSet(setId, TOPIC_PAGE);
  client.setQueryData(queryKeys.docs("notes"), [presentedSetRoot(setId)]);
  client.setQueryData(queryKeys.set("notes", setId), set);
  client.setQueryData(
    queryKeys.setView("notes", setId, set.set.views[0]),
    TOPIC_PAGE,
  );
}
