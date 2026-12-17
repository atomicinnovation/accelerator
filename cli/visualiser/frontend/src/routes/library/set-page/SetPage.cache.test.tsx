import type { QueryClient } from "@tanstack/react-query";
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../../api/fetch";
import { createQueryClient } from "../../../api/query-client";
import { queryKeys } from "../../../api/query-keys";
import type { SetPageDocument, SetResponse } from "../../../api/types";
import { declareSet } from "../../../test/doc-types";
import { PAGED_NOTES_SET, pageViewHref } from "../../../test/notes-set";
import {
  bodyPathOf,
  presentedSet,
  presentedSetRoot,
  renderAppAt,
  stubAppChrome,
  TOPIC_PAGE,
} from "../../../test/set-page";

const SET_URL = "/library/notes/x";

interface Served {
  pages: Record<string, SetPageDocument | number>;
  sets: Record<string, SetResponse | number>;
  bodies: Record<string, string | number>;
}

let served: Served;

function failure(status: number, what: string) {
  return Promise.reject(
    new fetchModule.FetchError(status, `${what}: ${status}`),
  );
}

function serve(setIds: string[]) {
  served = {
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
      return typeof body === "number" || body === undefined
        ? failure(body ?? 404, relPath)
        : { content: body, etag: `"e-${relPath}"` };
    },
  );
}

function openMemberTitled(title: string) {
  return screen.findByRole("heading", { level: 1, name: title });
}

function setNavigation() {
  return screen.findByRole("navigation", { name: "Set navigation" });
}

async function invalidateSet(client: QueryClient, setId = "x") {
  await act(() =>
    client.invalidateQueries({ queryKey: queryKeys.set("notes", setId) }),
  );
}

function cacheSet(client: QueryClient, setId = "x") {
  const set = presentedSet(setId, TOPIC_PAGE);
  client.setQueryData(queryKeys.docs("notes"), [presentedSetRoot(setId)]);
  client.setQueryData(queryKeys.set("notes", setId), set);
  client.setQueryData(
    queryKeys.setView("notes", setId, set.set.views[0]),
    TOPIC_PAGE,
  );
}

async function expectLoadError() {
  expect(
    await screen.findByRole("heading", {
      level: 1,
      name: "Something went wrong loading this document",
    }),
  ).toBeInTheDocument();
}

beforeEach(() => {
  stubAppChrome();
  declareSet("notes", PAGED_NOTES_SET);
  serve(["x", "y"]);
});

describe("SetPage failure", () => {
  it("shows the document not-found state for an unknown set id", async () => {
    renderAppAt("/library/notes/unknown");

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Document not found",
      }),
    ).toBeInTheDocument();
  });

  it.each([
    ["set", () => (served.sets.x = 500)],
    ["view", () => (served.pages.x = 500)],
  ])("shows the unreadable state, inside the shell, when the %s request fails", async (_, fail) => {
    fail();

    renderAppAt(SET_URL);

    await expectLoadError();
    expect(
      screen.getByRole("navigation", { name: "Site navigation" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "Set navigation" }),
    ).toBeNull();
  });

  it("keeps the navigation and the open default when a view refetch fails", async () => {
    const { queryClient } = renderAppAt(SET_URL);
    await openMemberTitled("synthesis.md");
    served.pages.x = 500;

    await invalidateSet(queryClient);

    await waitFor(() =>
      expect(fetchModule.fetchSetView).toHaveBeenCalledTimes(2),
    );
    expect(await openMemberTitled("synthesis.md")).toBeInTheDocument();
    expect(await setNavigation()).toBeInTheDocument();
  });

  it("shows the unreadable notice beside the cached navigation when an invalidated view fails on arrival, and retries from its way back", async () => {
    const client = createQueryClient({ retry: false });
    cacheSet(client);
    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });
    served.pages.x = 500;
    const user = userEvent.setup();

    renderAppAt(SET_URL, client);

    const notice = await screen.findByRole("alert", {
      name: "Something went wrong loading this document",
    });
    expect(notice).toHaveTextContent(
      "We couldn’t load this document right now.",
    );
    expect(await setNavigation()).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Loading…" })).toBeNull();

    served.pages.x = { ...TOPIC_PAGE, defaultMember: "brief.md" };
    await user.click(
      within(notice).getByRole("link", { name: "‹ Back to Rich topic" }),
    );

    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
  });

  it("shows loading, then the set, never not-found, while an invalidated listing lacking a new set refetches", async () => {
    const client = createQueryClient({ retry: false });
    client.setQueryData(queryKeys.docs("notes"), []);
    await client.invalidateQueries({ queryKey: queryKeys.docs("notes") });

    renderAppAt(SET_URL, client);

    expect(await openMemberTitled("synthesis.md")).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "Document not found" }),
    ).toBeNull();
  });

  it("shows the document not-found state when the set request answers 404 over a cached set", async () => {
    const { queryClient } = renderAppAt(`${SET_URL}/brief.md`);
    await openMemberTitled("brief.md");
    served.sets.x = 404;

    await invalidateSet(queryClient);

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Document not found",
      }),
    ).toBeInTheDocument();
  });

  it("shows the unreadable notice in the body area for a failed body, and requests it afresh when reopened", async () => {
    served.bodies[bodyPathOf("x", "brief.md")] = 500;
    const user = userEvent.setup();
    renderAppAt(`${SET_URL}/brief.md`);

    expect(
      await screen.findByRole("alert", {
        name: "Something went wrong loading this document",
      }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);

    served.bodies[bodyPathOf("x", "brief.md")] = "Brief, at last.";
    const navigation = await setNavigation();
    await user.click(within(navigation).getByRole("link", { name: /Outline/ }));
    await openMemberTitled("outline.md");
    await user.click(within(navigation).getByRole("link", { name: /Brief/ }));

    expect(await screen.findByText("Brief, at last.")).toBeInTheDocument();
  });

  it("keeps a cached body when its refetch fails", async () => {
    const { queryClient } = renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");
    served.bodies[bodyPathOf("x", "brief.md")] = 500;

    await act(() =>
      queryClient.invalidateQueries({
        queryKey: queryKeys.docContent(bodyPathOf("x", "brief.md")),
      }),
    );

    expect(screen.getByText("The body of x/brief.md.")).toBeInTheDocument();
  });
});

describe("SetPage default member", () => {
  it("keeps the open member when a re-requested view names another default", async () => {
    const { queryClient } = renderAppAt(SET_URL);
    await openMemberTitled("synthesis.md");
    served.pages.x = { ...TOPIC_PAGE, defaultMember: "brief.md" };

    await invalidateSet(queryClient);

    await waitFor(() =>
      expect(fetchModule.fetchSetView).toHaveBeenCalledTimes(2),
    );
    expect(await openMemberTitled("synthesis.md")).toBeInTheDocument();
  });

  it("opens the refetched default of an invalidated cached view, never not-found", async () => {
    const client = createQueryClient({ retry: false });
    cacheSet(client);
    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });
    served.pages.x = { ...TOPIC_PAGE, defaultMember: "brief.md" };
    served.sets.x = {
      ...presentedSet("x", TOPIC_PAGE),
      members: presentedSet("x", TOPIC_PAGE).members.filter(
        (member) => member.setRelativePath !== "synthesis.md",
      ),
    };

    renderAppAt(SET_URL, client);

    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
    expect(screen.queryByText("No document at this path")).toBeNull();
  });

  it("opens the new default when the header title is followed on the set URL", async () => {
    const user = userEvent.setup();
    const { queryClient } = renderAppAt(SET_URL);
    await openMemberTitled("synthesis.md");
    served.pages.x = { ...TOPIC_PAGE, defaultMember: "brief.md" };
    await invalidateSet(queryClient);
    await waitFor(() =>
      expect(fetchModule.fetchSetView).toHaveBeenCalledTimes(2),
    );

    await user.click(
      within(await setNavigation()).getByRole("link", { name: "Rich topic" }),
    );

    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
  });
});

describe("SetPage cache", () => {
  it("opens another member without requesting the set or its view again", async () => {
    const user = userEvent.setup();
    renderAppAt(SET_URL);
    await openMemberTitled("synthesis.md");

    await user.click(
      within(await setNavigation()).getByRole("link", { name: /Brief/ }),
    );

    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
    expect(fetchModule.fetchSet).toHaveBeenCalledTimes(1);
    expect(fetchModule.fetchSetView).toHaveBeenCalledTimes(1);
  });

  it("keeps the open member on screen while the set and view refetch", async () => {
    const { queryClient } = renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");
    const pending = new Promise<never>(() => {});
    vi.mocked(fetchModule.fetchSet).mockReturnValue(pending);
    vi.mocked(fetchModule.fetchSetView).mockReturnValue(pending);

    act(() => {
      void queryClient.invalidateQueries({
        queryKey: queryKeys.set("notes", "x"),
      });
    });
    await waitFor(() =>
      expect(fetchModule.fetchSetView).toHaveBeenCalledTimes(2),
    );

    expect(screen.getByText("The body of x/brief.md.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Loading…" })).toBeNull();
  });

  it("opens A's default after visiting set B, without unmounting", async () => {
    served.pages.y = { ...TOPIC_PAGE, defaultMember: "brief.md" };
    const { router } = renderAppAt(SET_URL);
    await openMemberTitled("synthesis.md");

    act(() => router.history.push("/library/notes/y"));
    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
    act(() => router.history.push(SET_URL));

    expect(await openMemberTitled("synthesis.md")).toBeInTheDocument();
  });

  it("puts the document pane back at the top, and never shows A's body under B, moving between sets' briefs", async () => {
    const { router, container } = renderAppAt("/library/notes/y/outline.md");
    await screen.findByText("The body of y/outline.md.");
    act(() => router.history.push(`${SET_URL}/brief.md`));
    await screen.findByText("The body of x/brief.md.");
    const pane = container.querySelector<HTMLElement>("[data-document-pane]");
    if (pane === null) throw new Error("no document pane");
    pane.scrollTop = 400;

    const bodiesSeen = new Set<string>();
    const observer = new MutationObserver(() => {
      const heading = screen.queryByRole("heading", { level: 1 });
      const article = screen.queryByRole("article");
      if (heading && article) {
        bodiesSeen.add(`${article.textContent}`);
      }
    });
    observer.observe(container, { subtree: true, childList: true });

    act(() => router.history.push("/library/notes/y/brief.md"));

    expect(
      await screen.findByText("The body of y/brief.md."),
    ).toBeInTheDocument();
    observer.disconnect();
    expect(pane.isConnected).toBe(true);
    expect(pane.scrollTop).toBe(0);
    expect(
      [...bodiesSeen].filter(
        (text) =>
          text.includes("y/brief.md") &&
          text.includes("The body of x/brief.md."),
      ),
    ).toEqual([]);
  });

  it("shows a cached body at once on revisiting, with no request", async () => {
    const user = userEvent.setup();
    renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");
    const navigation = await setNavigation();
    await user.click(within(navigation).getByRole("link", { name: /Outline/ }));
    await screen.findByText("The body of x/outline.md.");
    vi.mocked(fetchModule.fetchDocContent).mockClear();

    await user.click(within(navigation).getByRole("link", { name: /Brief/ }));

    expect(screen.getByText("The body of x/brief.md.")).toBeInTheDocument();
    expect(fetchModule.fetchDocContent).not.toHaveBeenCalled();
  });

  it("shows an invalidated cached body on revisiting, then the refetched one", async () => {
    const user = userEvent.setup();
    const { queryClient } = renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");
    const navigation = await setNavigation();
    await user.click(within(navigation).getByRole("link", { name: /Outline/ }));
    await screen.findByText("The body of x/outline.md.");
    let releaseEdit: (() => void) | undefined;
    vi.mocked(fetchModule.fetchDocContent).mockImplementation(
      () =>
        new Promise((resolve) => {
          releaseEdit = () =>
            resolve({ content: "The edited brief.", etag: '"edited"' });
        }),
    );
    await queryClient.invalidateQueries({
      queryKey: queryKeys.docContent(bodyPathOf("x", "brief.md")),
    });

    await user.click(within(navigation).getByRole("link", { name: /Brief/ }));

    expect(screen.getByText("The body of x/brief.md.")).toBeInTheDocument();
    await waitFor(() => expect(releaseEdit).toBeDefined());
    act(() => releaseEdit?.());
    expect(await screen.findByText("The edited brief.")).toBeInTheDocument();
  });
});
