import { isSettled } from "./cache-standing";
import { resolveSetMemberAddress } from "./library-document-address";
import type { SetResponse } from "./types";
import type { LatchedDefault } from "./use-default-member-latch";
import type { SetPageLookup } from "./use-set-page";

export type OpenPath =
  | { open: "pending" }
  | { open: "path"; path: string }
  | { open: "none" }
  | { open: "unreadable" };

export type OpenDocument =
  | { shows: "loading" }
  | { shows: "member"; path: string }
  | { shows: "no-member-at"; path: string }
  | { shows: "unreadable" }
  | { shows: "nothing" };

export function listsMember(set: SetResponse, path: string): boolean {
  return resolveSetMemberAddress(set, path) !== undefined;
}

export function openPathOf(
  lookup: SetPageLookup,
  latchedDefault: LatchedDefault,
): OpenPath {
  switch (lookup.status) {
    case "resolving":
    case "unreadable":
    case "missing":
      return { open: "pending" };
    case "listing":
      return {
        open: "path",
        path: lookup.memberPath ?? lookup.set.root.setRelativePath,
      };
    case "presented":
      if (lookup.memberPath !== null) {
        return { open: "path", path: lookup.memberPath };
      }
      return defaultPathOf(lookup, latchedDefault);
  }
}

function defaultPathOf(
  lookup: Extract<SetPageLookup, { status: "presented" }>,
  latchedDefault: LatchedDefault,
): OpenPath {
  switch (latchedDefault.latched) {
    case "member":
      return { open: "path", path: latchedDefault.path };
    case "none":
      return { open: "none" };
    case "pending":
      if (lookup.page.defaultMember === null) return { open: "none" };
      return lookup.pageStanding === "failed"
        ? { open: "unreadable" }
        : { open: "pending" };
  }
}

export function openDocumentOf(
  lookup: SetPageLookup,
  openPath: OpenPath,
): OpenDocument {
  switch (openPath.open) {
    case "pending":
      return { shows: "loading" };
    case "unreadable":
      return { shows: "unreadable" };
    case "none":
      return { shows: "nothing" };
    case "path":
      return documentAt(lookup, openPath.path);
  }
}

function documentAt(lookup: SetPageLookup, path: string): OpenDocument {
  if (lookup.status !== "listing" && lookup.status !== "presented") {
    return { shows: "loading" };
  }
  if (listsMember(lookup.set, path)) return { shows: "member", path };
  return isSettled(lookup.setStanding)
    ? { shows: "no-member-at", path }
    : { shows: "loading" };
}
