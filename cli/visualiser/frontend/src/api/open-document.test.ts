import { describe, expect, it } from "vitest";
import { documentInSet, notesSet } from "../test/notes-set";
import type { CacheStanding } from "./cache-standing";
import {
  listsMember,
  type OpenPath,
  openDocumentOf,
  openPathOf,
} from "./open-document";
import contract from "./testing/server-contract.json";
import type { SetPageDocument, SetResponse } from "./types";
import type { LatchedDefault } from "./use-default-member-latch";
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
    expect(openDocumentOf(presented(), { open: "pending" })).toEqual({
      shows: "loading",
    });
  });

  it("shows unreadable for an unreadable path", () => {
    expect(openDocumentOf(presented(), { open: "unreadable" })).toEqual({
      shows: "unreadable",
    });
  });

  it("shows nothing for no open path", () => {
    expect(openDocumentOf(presented(), { open: "none" })).toEqual({
      shows: "nothing",
    });
  });

  it.each<CacheStanding>([
    "current",
    "awaiting",
    "failed",
  ])("shows a path the cached set lists as a member, whatever the set standing (%s)", (setStanding) => {
    expect(
      openDocumentOf(presented({ setStanding }), atPath("brief.md")),
    ).toEqual({ shows: "member", path: "brief.md" });
  });

  it("shows the root as a member", () => {
    expect(openDocumentOf(listing(), atPath("index.md"))).toEqual({
      shows: "member",
      path: "index.md",
    });
  });

  it("shows loading for an unlisted path while the set standing is awaiting", () => {
    expect(
      openDocumentOf(
        presented({ setStanding: "awaiting" }),
        atPath("findings/new.md"),
      ),
    ).toEqual({ shows: "loading" });
  });

  it.each<CacheStanding>([
    "current",
    "failed",
  ])("shows no member at an unlisted path once the set standing is %s", (setStanding) => {
    expect(
      openDocumentOf(presented({ setStanding }), atPath("findings/new.md")),
    ).toEqual({ shows: "no-member-at", path: "findings/new.md" });
  });
});
