import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { type CacheStanding, isSettled, standingOf } from "./cache-standing";
import { fetchSetView, pageViewOf } from "./fetch";
import {
  type LibraryAddress,
  listedDocumentIdOf,
} from "./library-document-address";
import {
  type ListedDocumentStep,
  type SetMemberStep,
  type SetToRead,
  useListedDocumentStep,
  useSetMemberStep,
} from "./library-document-steps";
import { queryKeys } from "./query-keys";
import type { SetPageDocument, SetResponse } from "./types";
import type { SetKey } from "./use-default-member-latch";
import type { MissingDocument } from "./use-library-document";

export type SetPageLookup =
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | { status: "missing"; missing: MissingDocument }
  | {
      status: "listing";
      set: SetResponse;
      memberPath: string | null;
      setStanding: CacheStanding;
    }
  | {
      status: "presented";
      set: SetResponse;
      page: SetPageDocument;
      memberPath: string | null;
      setStanding: CacheStanding;
      pageStanding: CacheStanding;
    };

export type SetReadingLookup = Extract<
  SetPageLookup,
  { status: "listing" | "presented" }
>;

export function readsASet(lookup: SetPageLookup): lookup is SetReadingLookup {
  return lookup.status === "listing" || lookup.status === "presented";
}

type PageViewStep =
  | { status: "none" }
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | { status: "read"; page: SetPageDocument; standing: CacheStanding };

export interface SetPageReading {
  lookup: SetPageLookup;
  readsSet: SetKey | null;
}

export function useSetPage(address: LibraryAddress): SetPageReading {
  const listed = useListedDocumentStep(address);
  const toRead = setRootedAt(address, listed);
  const set = useSetMemberStep(toRead);
  const pageView = usePageViewStep(set);
  const readsSet = useSetKey(toRead);
  return { lookup: combineLookup(address, listed, set, pageView), readsSet };
}

function useSetKey(toRead: SetToRead | undefined): SetKey | null {
  const type = toRead?.type;
  const setId = toRead?.setId;
  return useMemo(() => (type && setId ? { type, setId } : null), [type, setId]);
}

function setRootedAt(
  address: LibraryAddress,
  listed: ListedDocumentStep,
): SetToRead | undefined {
  if (listed.status !== "listed") return undefined;
  const root = listed.entry;
  if (!root?.setId) return undefined;
  return { type: address.type, setId: root.setId, root };
}

function usePageViewStep(set: SetMemberStep): PageViewStep {
  const read = set.status === "read" ? set.set : undefined;
  const view = read && pageViewOf(read.set);
  const query = useQuery({
    queryKey:
      read && view
        ? queryKeys.setView(read.set.type, read.set.id, view)
        : queryKeys.disabled("set-view"),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: view !== undefined`
    queryFn: () => fetchSetView(view!),
    enabled: view !== undefined,
  });
  if (view === undefined) return { status: "none" };
  if (query.data !== undefined) {
    return { status: "read", page: query.data, standing: standingOf(query) };
  }
  if (query.isError) return { status: "unreadable", error: query.error };
  return { status: "resolving" };
}

function combineLookup(
  address: LibraryAddress,
  listed: ListedDocumentStep,
  set: SetMemberStep,
  pageView: PageViewStep,
): SetPageLookup {
  if (listed.status !== "listed") return listed;
  const setNamed: MissingDocument = {
    names: "document",
    documentId: listedDocumentIdOf(address),
  };
  if (!listed.entry?.setId) {
    return isSettled(listed.standing)
      ? { status: "missing", missing: setNamed }
      : { status: "resolving" };
  }
  switch (set.status) {
    case "not-addressed":
    case "resolving":
      return { status: "resolving" };
    case "vanished":
      return { status: "missing", missing: setNamed };
    case "unreadable":
      return set;
    case "read":
      return presentationOf(address, set, pageView);
  }
}

function presentationOf(
  address: LibraryAddress,
  set: Extract<SetMemberStep, { status: "read" }>,
  pageView: PageViewStep,
): SetPageLookup {
  const memberPath = address.names === "set-member" ? address.memberPath : null;
  switch (pageView.status) {
    case "none":
      return {
        status: "listing",
        set: set.set,
        memberPath,
        setStanding: set.standing,
      };
    case "resolving":
      return { status: "resolving" };
    case "unreadable":
      return pageView;
    case "read":
      return {
        status: "presented",
        set: set.set,
        page: pageView.page,
        memberPath,
        setStanding: set.standing,
        pageStanding: pageView.standing,
      };
  }
}
