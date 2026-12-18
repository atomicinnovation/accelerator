import type { Query } from "@tanstack/react-query";
import { resolveSetMemberAddress } from "./library-document-address";
import { queryKeys } from "./query-keys";
import type { SetResponse } from "./types";
import type { LatchedDefault, SetKey } from "./use-default-member-latch";
import type { MemberPresence } from "./use-member-presence";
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
  | { shows: "removed"; path: string }
  | { shows: "unreadable" }
  | { shows: "nothing" };

export interface CachedRead {
  queryKey: Query["queryKey"];
  state: Pick<Query["state"], "status">;
}

export function isFailedReadOfOpenSet(
  query: CachedRead,
  openSet: SetKey | null,
  openMember: string | null,
): boolean {
  if (query.state.status !== "error") return false;
  const readsOpenSet =
    openSet !== null &&
    startsWith(query.queryKey, queryKeys.set(openSet.type, openSet.setId));
  const readsOpenMember =
    openMember !== null &&
    startsWith(query.queryKey, queryKeys.docContent(openMember));
  return readsOpenSet || readsOpenMember;
}

function startsWith(key: readonly unknown[], prefix: readonly unknown[]) {
  return prefix.every((part, index) => key[index] === part);
}

export function listsMember(set: SetResponse, path: string): boolean {
  return resolveSetMemberAddress(set, path) !== undefined;
}

export function projectPathOf(set: SetResponse, path: string): string {
  return `${set.set.directory}/${path}`;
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
  presence: MemberPresence,
): OpenDocument {
  switch (openPath.open) {
    case "pending":
      return { shows: "loading" };
    case "unreadable":
      return { shows: "unreadable" };
    case "none":
      return { shows: "nothing" };
    case "path":
      return documentAt(lookup, openPath.path, presence);
  }
}

function documentAt(
  lookup: SetPageLookup,
  path: string,
  presence: MemberPresence,
): OpenDocument {
  switch (presence) {
    case "removed":
      return { shows: "removed", path };
    case "absent":
      return { shows: "no-member-at", path };
    case "present":
      return { shows: "member", path };
    case "unseen":
      return isListedInCache(lookup, path)
        ? { shows: "member", path }
        : { shows: "loading" };
  }
}

function isListedInCache(lookup: SetPageLookup, path: string): boolean {
  return (
    (lookup.status === "listing" || lookup.status === "presented") &&
    listsMember(lookup.set, path)
  );
}
