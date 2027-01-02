import { describe, expect, it } from "vitest";
import { documentInSet, notesSet } from "../test/notes-set";
import type { CacheStanding } from "./cache-standing";
import {
  type CachedRead,
  isFailedReadOfOpenSet,
  listsMember,
  type OpenDocument,
  type OpenPath,
  openDocumentOf,
  openPathOf,
} from "./open-document";
import { queryKeys } from "./query-keys";
import contract from "./testing/server-contract.json";
import type { SetPageDocument, SetResponse } from "./types";
import type { LatchedDefault, SetKey } from "./use-default-member-latch";
import type { MemberPresence } from "./use-member-presence";
import type { SetPageLookup } from "./use-set-page";

const SET: SetResponse = notesSet("x", [
  documentInSet("brief.md"),
  documentInSet("findings/a.md"),
  { kind: "asset", setRelativePath: "figures/a.png", size: 1, mtimeMs: 0 },
]);
const PAGE = contract.topicPage as SetPageDocument;
const NO_DEFAULT: SetPageDocument = { ...PAGE, defaultMember: null };

function presented(
  overrides: Partial<Extract<SetPageLookup, { status: "presented" }>> = {},
): SetPageLookup {
  return {
    status: "presented",
    set: SET,
    page: PAGE,
    memberPath: null,
    setStanding: "current",
    pageStanding: "current",
    ...overrides,
  };
}

function listing(
  overrides: Partial<Extract<SetPageLookup, { status: "listing" }>> = {},
): SetPageLookup {
  return {
    status: "listing",
    set: SET,
    memberPath: null,
    setStanding: "current",
    ...overrides,
  };
}

const PENDING: LatchedDefault = { latched: "pending" };
const latchedTo = (path: string): LatchedDefault => ({
  latched: "member",
  set: { type: "notes", setId: "x" },
  path,
});

describe("listsMember", () => {
  it.each(["index.md", "brief.md", "findings/a.md"])("lists %s", (path) => {
    expect(listsMember(SET, path)).toBe(true);
  });

  it("lists a set's manifest root", () => {
    const set = {
      ...SET,
      root: documentInSet("manifest.md"),
    };
    expect(listsMember(set, "manifest.md")).toBe(true);
  });

  it.each(["figures/a.png", "unrecognised.md"])("does not list %s", (path) => {
    expect(listsMember(SET, path)).toBe(false);
  });
});

describe("openPathOf", () => {
  it("opens the member path over the default", () => {
    expect(
      openPathOf(presented({ memberPath: "brief.md" }), latchedTo("x.md")),
    ).toEqual({ open: "path", path: "brief.md" });
  });

  it("opens the root on the set URL of a set with no view", () => {
    expect(openPathOf(listing(), PENDING)).toEqual({
      open: "path",
      path: "index.md",
    });
  });

  it("opens the member path of a set with no view", () => {
    expect(openPathOf(listing({ memberPath: "brief.md" }), PENDING)).toEqual({
      open: "path",
      path: "brief.md",
    });
  });

  it.each<CacheStanding>([
    "current",
    "awaiting",
    "failed",
  ])("opens a latched default whatever the page standing (%s)", (pageStanding) => {
    expect(
      openPathOf(presented({ pageStanding }), latchedTo("synthesis.md")),
    ).toEqual({ open: "path", path: "synthesis.md" });
  });

  it("opens nothing when the latch reads none", () => {
    expect(openPathOf(presented(), { latched: "none" })).toEqual({
      open: "none",
    });
  });

  it.each<CacheStanding>([
    "current",
    "awaiting",
    "failed",
  ])("opens nothing, with nothing latched, while the cached page names no default (%s)", (pageStanding) => {
    expect(
      openPathOf(presented({ page: NO_DEFAULT, pageStanding }), PENDING),
    ).toEqual({ open: "none" });
  });

  it("is pending while the default is unlatched", () => {
    expect(
      openPathOf(presented({ pageStanding: "awaiting" }), PENDING),
    ).toEqual({ open: "pending" });
  });

  it("is unreadable while the default is unlatched and the page failed", () => {
    expect(openPathOf(presented({ pageStanding: "failed" }), PENDING)).toEqual({
      open: "unreadable",
    });
  });

  it("is pending while the set resolves", () => {
    expect(openPathOf({ status: "resolving" }, PENDING)).toEqual({
      open: "pending",
    });
  });
});

describe("openDocumentOf", () => {
  const atPath = (path: string): OpenPath => ({ open: "path", path });

  it("shows loading for a pending path", () => {
    expect(openDocumentOf(presented(), { open: "pending" }, "unseen")).toEqual({
      shows: "loading",
    });
  });

  it("shows unreadable for an unreadable path", () => {
    expect(
      openDocumentOf(presented(), { open: "unreadable" }, "unseen"),
    ).toEqual({ shows: "unreadable" });
  });

  it("shows nothing for no open path", () => {
    expect(openDocumentOf(presented(), { open: "none" }, "unseen")).toEqual({
      shows: "nothing",
    });
  });

  it.each<[MemberPresence, OpenDocument]>([
    ["removed", { shows: "removed", path: "brief.md" }],
    ["absent", { shows: "no-member-at", path: "brief.md" }],
    ["present", { shows: "member", path: "brief.md" }],
  ])("shows a %s path as %o, whatever the cached set lists", (presence, shown) => {
    expect(
      openDocumentOf(
        presented({ set: notesSet("x", []) }),
        atPath("brief.md"),
        presence,
      ),
    ).toEqual(shown);
  });

  it.each<CacheStanding>([
    "current",
    "awaiting",
    "failed",
  ])("shows an unseen path the cached set lists as a member, whatever the set standing (%s)", (setStanding) => {
    expect(
      openDocumentOf(presented({ setStanding }), atPath("brief.md"), "unseen"),
    ).toEqual({ shows: "member", path: "brief.md" });
  });

  it("shows loading for an unseen path the cached set does not list", () => {
    expect(
      openDocumentOf(presented(), atPath("findings/new.md"), "unseen"),
    ).toEqual({ shows: "loading" });
  });

  it("shows an unseen root as a member", () => {
    expect(openDocumentOf(listing(), atPath("index.md"), "unseen")).toEqual({
      shows: "member",
      path: "index.md",
    });
  });

  it("shows an unseen manifest root as a member", () => {
    const set = { ...SET, root: documentInSet("manifest.md") };
    expect(
      openDocumentOf(presented({ set }), atPath("manifest.md"), "unseen"),
    ).toEqual({ shows: "member", path: "manifest.md" });
  });
});

describe("isFailedReadOfOpenSet", () => {
  const OPEN_SET: SetKey = { type: "notes", setId: "x-settled" };
  const OPEN_MEMBER = "meta/notes/x/brief.md";
  const VIEW = { name: "page", href: "/api/sets/notes/x-settled/page" };

  function read(
    queryKey: readonly unknown[],
    status: CachedRead["state"]["status"] = "error",
  ): CachedRead {
    return { queryKey, state: { status } };
  }

  it.each<[string, boolean, CachedRead]>([
    [
      "the open set's failed read",
      true,
      read(queryKeys.set("notes", "x-settled")),
    ],
    [
      "the open set's failed view",
      true,
      read(queryKeys.setView("notes", "x-settled", VIEW)),
    ],
    [
      "the open member's failed body",
      true,
      read(queryKeys.docContent(OPEN_MEMBER)),
    ],
    [
      "the open set's successful read",
      false,
      read(queryKeys.set("notes", "x-settled"), "success"),
    ],
    [
      "the failed read of the set the URL names, when its id settled elsewhere",
      false,
      read(queryKeys.set("notes", "x")),
    ],
    ["another set's failed read", false, read(queryKeys.set("notes", "y"))],
    [
      "a sibling member's failed body",
      false,
      read(queryKeys.docContent("meta/notes/x/findings/a.md")),
    ],
  ])("retries %s: %s", (_, retried, query) => {
    expect(isFailedReadOfOpenSet(query, OPEN_SET, OPEN_MEMBER)).toBe(retried);
  });

  it("retries no set read while the open set is not known", () => {
    expect(
      isFailedReadOfOpenSet(read(queryKeys.set("notes", "x")), null, null),
    ).toBe(false);
  });
});
