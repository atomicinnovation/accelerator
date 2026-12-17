import { QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { render } from "@testing-library/react";
import { vi } from "vitest";
import * as fetchModule from "../api/fetch";
import { setMemberLink } from "../api/library-document-address";
import { createQueryClient } from "../api/query-client";
import contract from "../api/testing/server-contract.json";
import type { IndexEntry, SetPageDocument, SetResponse } from "../api/types";
import { routerOptions } from "../router";
import { SetMemberLinksProvider } from "../routes/library/set-page/set-member-links";
import { documentInSet, notesRoot, pagedNotesSet } from "./notes-set";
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

export function stubScrollBox(
  element: HTMLElement,
  box: { scrollHeight: number; clientHeight: number },
) {
  Object.defineProperty(element, "scrollHeight", {
    configurable: true,
    value: box.scrollHeight,
  });
  Object.defineProperty(element, "clientHeight", {
    configurable: true,
    value: box.clientHeight,
  });
}
