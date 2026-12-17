import type { QueryClient } from "@tanstack/react-query";
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../../api/fetch";
import { createQueryClient } from "../../../api/query-client";
import { queryKeys } from "../../../api/query-keys";
import type { SetPageDocument, SetResponse } from "../../../api/types";
import { declareSet } from "../../../test/doc-types";
import { PAGED_NOTES_SET } from "../../../test/notes-set";
import {
  bodyPathOf,
  cacheSet,
  invalidateSet,
  openMemberTitled,
  presentedSet,
  renderAppAt,
  type ServedTopicSets,
  serveTopicSets,
  setNavigation,
  stubAppChrome,
  TOPIC_PAGE,
} from "../../../test/set-page";
import { stubScrollBox } from "../../../test/stub-scroll-box";

const SET_URL = "/library/notes/x";

let served: ServedTopicSets;

beforeEach(() => {
  stubAppChrome();
  declareSet("notes", PAGED_NOTES_SET);
  served = serveTopicSets(["x", "y"]);
});

function setWithout(setId: string, path: string): SetResponse {
  const set = presentedSet(setId, TOPIC_PAGE);
  return {
    ...set,
    members: set.members.filter((member) => member.setRelativePath !== path),
  };
}

function deleteMember(setId: string, path: string) {
  served.bodies[bodyPathOf(setId, path)] = 404;
  served.sets[setId] = setWithout(setId, path);
}

async function announceChange(
  client: QueryClient,
  setId: string,
  path: string,
) {
  await act(() =>
    Promise.all([
      client.invalidateQueries({ queryKey: queryKeys.set("notes", setId) }),
      client.invalidateQueries({
        queryKey: queryKeys.docContent(bodyPathOf(setId, path)),
      }),
    ]),
  );
}

const OUTLINE_PATH = bodyPathOf("x", "outline.md");

const ROUNDS = [
  "## Round 1",
  "- [x] How do agents plan? — profiles: web, openalex",
  "## Round 2",
  "- [ ] How do agents plan? — profiles: web",
];

const OUTLINE = [
  "---",
  "title: Outline",
  "---",
  "Research rounds for this set.",
  ...ROUNDS,
  "",
].join("\n");

const OUTLINE_WITH_A_PARAGRAPH_ABOVE_THE_ROUNDS = [
  "---",
  "title: Outline",
  "---",
  "Research rounds for this set.",
  "",
  "A paragraph written above the rounds.",
  ...ROUNDS,
  "",
].join("\n");

function outlineViewAt(etag: string, roundsFrom: number): SetPageDocument {
  return {
    ...TOPIC_PAGE,
    members: TOPIC_PAGE.members.map((member) =>
      member.path === "outline.md"
        ? {
            ...member,
            body: {
              ...member.body,
              etag,
              replacements: member.body.replacements.map((replacement) => ({
                ...replacement,
                firstLine: roundsFrom,
                lastLine: roundsFrom + ROUNDS.length - 1,
              })),
            },
          }
        : member,
    ),
  };
}

function documentPaneIn(container: HTMLElement): HTMLElement {
  const pane = container.querySelector<HTMLElement>("[data-document-pane]");
  if (pane === null) throw new Error("no document pane");
  return pane;
}

function removedState() {
  return screen.findByRole("status", { name: "Document removed" });
}

function watchFor(text: string, container: HTMLElement) {
  let seen = false;
  const observer = new MutationObserver(() => {
    if (container.textContent?.includes(text)) seen = true;
  });
  observer.observe(container, {
    subtree: true,
    childList: true,
    characterData: true,
  });
  return {
    wasSeen: () => {
      observer.disconnect();
      return seen || (container.textContent?.includes(text) ?? false);
    },
  };
}

describe("SetPage live change", () => {
  it("shows the removed state, naming the member's project path, when the open member is deleted", async () => {
    const { queryClient, router } = renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");

    deleteMember("x", "brief.md");
    await announceChange(queryClient, "x", "brief.md");

    const removed = await removedState();
    expect(removed).toHaveTextContent(
      "meta/notes/x/brief.md was deleted from disk while you were reading it.",
    );
    expect(
      within(removed).getByRole("link", { name: "‹ Back to Rich topic" }),
    ).toHaveAttribute("href", SET_URL);
    expect(router.state.location.pathname).toBe(`${SET_URL}/brief.md`);
    expect(
      (await setNavigation()).querySelectorAll("[data-open]"),
    ).toHaveLength(0);
  });

  it("shows the removed state rather than a new default when the open default is deleted, and opens the new default from its way back", async () => {
    const user = userEvent.setup();
    const { queryClient, router } = renderAppAt(SET_URL);
    await screen.findByText("The body of x/synthesis.md.");

    deleteMember("x", "synthesis.md");
    served.pages.x = { ...TOPIC_PAGE, defaultMember: "brief.md" };
    await announceChange(queryClient, "x", "synthesis.md");

    const removed = await removedState();
    expect(screen.queryByText("The body of x/brief.md.")).toBeNull();
    expect(router.state.location.pathname).toBe(SET_URL);

    await user.click(
      within(removed).getByRole("link", { name: "‹ Back to Rich topic" }),
    );

    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
    expect(screen.queryByRole("status", { name: "Document removed" })).toBe(
      null,
    );
  });

  it("shows no member, never the removed state, at a member a cached set lists but was deleted while away", async () => {
    const client = createQueryClient({ retry: false });
    cacheSet(client);
    deleteMember("x", "brief.md");
    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });

    const { container } = renderAppAt(`${SET_URL}/brief.md`, client);
    const removed = watchFor("Document removed", container);

    expect(
      await screen.findByRole("status", { name: "No document at this path" }),
    ).toBeInTheDocument();
    expect(removed.wasSeen()).toBe(false);
    expect(screen.queryByText("Document deleted")).toBeNull();
  });

  it("keeps the open member on screen, never loading, while the set and view refetch after another member's edit", async () => {
    const { queryClient, container } = renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");
    const loading = watchFor("Loading…", container);

    await announceChange(queryClient, "x", "outline.md");
    await waitFor(() =>
      expect(fetchModule.fetchSetView).toHaveBeenCalledTimes(2),
    );
    await waitFor(() => expect(queryClient.isFetching()).toBe(0));

    expect(screen.getByText("The body of x/brief.md.")).toBeInTheDocument();
    expect(loading.wasSeen()).toBe(false);
  });

  it("shows another set's brief with no removed state after one set's open brief was deleted", async () => {
    const { queryClient, router } = renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");
    deleteMember("x", "brief.md");
    await announceChange(queryClient, "x", "brief.md");
    await removedState();

    act(() => router.history.push("/library/notes/y/brief.md"));

    expect(
      await screen.findByText("The body of y/brief.md."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("status", { name: "Document removed" })).toBe(
      null,
    );
  });

  it("opens the refetched default, never the removed state, arriving at a cached view invalidated after its default was deleted", async () => {
    const client = createQueryClient({ retry: false });
    cacheSet(client);
    deleteMember("x", "synthesis.md");
    served.pages.x = { ...TOPIC_PAGE, defaultMember: "brief.md" };
    await client.invalidateQueries({ queryKey: queryKeys.set("notes", "x") });

    const { container } = renderAppAt(SET_URL, client);
    const removed = watchFor("Document removed", container);

    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
    expect(removed.wasSeen()).toBe(false);
  });

  it("opens the default a repaired set-level error names", async () => {
    const broken: SetPageDocument = {
      ...TOPIC_PAGE,
      defaultMember: null,
      banner: {
        tone: "error",
        title: "This set cannot be read",
        body: [{ kind: "plain", text: "The manifest is malformed." }],
        link: null,
      },
    };
    served.pages.x = broken;
    const { queryClient } = renderAppAt(SET_URL);
    await screen.findByRole("alert", { name: "This set cannot be read" });

    served.pages.x = TOPIC_PAGE;
    await invalidateSet(queryClient);

    expect(await openMemberTitled("synthesis.md")).toBeInTheDocument();
  });

  it("shows the document not-found state, never the removed state, when the whole set is deleted while a member is open", async () => {
    const { queryClient, container } = renderAppAt(`${SET_URL}/brief.md`);
    await screen.findByText("The body of x/brief.md.");
    const removed = watchFor("Document removed", container);
    vi.mocked(fetchModule.fetchDocs).mockReturnValue(new Promise(() => {}));
    served.sets.x = 404;
    served.bodies[bodyPathOf("x", "brief.md")] = 404;

    act(() => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.docs("notes") });
      void queryClient.invalidateQueries({
        queryKey: queryKeys.docContent(bodyPathOf("x", "brief.md")),
      });
      void queryClient.invalidateQueries({
        queryKey: queryKeys.set("notes", "x"),
      });
    });

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Document not found",
      }),
    ).toBeInTheDocument();
    expect(removed.wasSeen()).toBe(false);
  });

  it("keeps the heading being read at its offset when an outline edited during the view's refetch swaps in", async () => {
    served.pages.x = outlineViewAt("outline-1", 5);
    served.bodies[OUTLINE_PATH] = { content: OUTLINE, etag: '"outline-1"' };
    const { queryClient, container } = renderAppAt(`${SET_URL}/outline.md`);
    await screen.findByRole("region", { name: "Round 2" });
    const pane = documentPaneIn(container);
    stubScrollBox(pane, { height: 200, rowHeight: 20, rowGap: 20 });
    const roundTwo = () => screen.getByRole("heading", { name: "Round 2" });
    const offsetOfRoundTwo = () =>
      roundTwo().getBoundingClientRect().top - pane.getBoundingClientRect().top;
    act(() => {
      pane.scrollTop += offsetOfRoundTwo() - 12;
      pane.dispatchEvent(new Event("scroll"));
    });

    let answerTheView: (page: SetPageDocument) => void = () => {};
    vi.mocked(fetchModule.fetchSetView).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          answerTheView = resolve;
        }),
    );
    served.bodies[OUTLINE_PATH] = {
      content: OUTLINE_WITH_A_PARAGRAPH_ABOVE_THE_ROUNDS,
      etag: '"outline-2"',
    };
    act(() => {
      void queryClient.invalidateQueries({
        queryKey: queryKeys.set("notes", "x"),
      });
      void queryClient.invalidateQueries({
        queryKey: queryKeys.docContent(OUTLINE_PATH),
      });
    });
    await waitFor(() =>
      expect(
        queryClient.getQueryData(queryKeys.docContent(OUTLINE_PATH)),
      ).toEqual(expect.objectContaining({ etag: '"outline-2"' })),
    );
    expect(
      screen.queryByText("A paragraph written above the rounds."),
    ).toBeNull();

    await act(async () => answerTheView(outlineViewAt("outline-2", 7)));

    expect(
      await screen.findByText("A paragraph written above the rounds."),
    ).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Round 2" })).toBeInTheDocument();
    expect(offsetOfRoundTwo()).toBe(12);
  });
});
