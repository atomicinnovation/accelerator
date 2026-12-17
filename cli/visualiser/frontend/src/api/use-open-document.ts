import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { type CacheStanding, standingOf } from "./cache-standing";
import { fetchDocContent, isGoneFromServer } from "./fetch";
import {
  type LibraryAddress,
  listedDocumentIdOf,
} from "./library-document-address";
import {
  listsMember,
  type OpenDocument,
  type OpenPath,
  openDocumentOf,
  openPathOf,
  projectPathOf,
} from "./open-document";
import { queryKeys } from "./query-keys";
import { useDefaultMemberLatch } from "./use-default-member-latch";
import {
  type MemberSighting,
  sightingOf,
  useMemberPresence,
} from "./use-member-presence";
import { type SetPageLookup, useSetPage } from "./use-set-page";

export interface FetchedBody {
  content: string;
  etag: string;
}

export interface MemberBodyReading {
  fetched: FetchedBody | undefined;
  standing: CacheStanding;
}

export interface OpenDocumentReading {
  lookup: SetPageLookup;
  openDocument: OpenDocument;
  openMember: string | null;
  body: MemberBodyReading;
  watchedMember: string | null;
  releaseDefault: () => void;
}

export function useOpenDocument(address: LibraryAddress): OpenDocumentReading {
  const queryClient = useQueryClient();
  const lookup = useSetPage(address);
  const latch = useDefaultMemberLatch(lookup);
  const openPath = openPathOf(lookup, latch.latchedDefault);
  const openMember = openMemberOf(lookup, openPath);
  const { body, goneFromServer } = useMemberBodyQuery(openMember);
  const presence = useMemberPresence(
    openMember,
    sightingOfOpenPath(lookup, openPath, body.standing, goneFromServer),
  );
  const openDocument = openDocumentOf(lookup, openPath, presence);
  const { release } = latch;
  const releaseDefault = useCallback(() => {
    release();
    void queryClient.invalidateQueries({
      predicate: (query) =>
        query.state.status === "error" &&
        (startsWith(
          query.queryKey,
          queryKeys.set(address.type, listedDocumentIdOf(address)),
        ) ||
          (openMember !== null &&
            startsWith(query.queryKey, queryKeys.docContent(openMember)))),
    });
  }, [release, queryClient, address, openMember]);
  return {
    lookup,
    openDocument,
    openMember,
    body,
    watchedMember: isWatched(openDocument) ? openMember : null,
    releaseDefault,
  };
}

function openMemberOf(
  lookup: SetPageLookup,
  openPath: OpenPath,
): string | null {
  if (openPath.open !== "path") return null;
  if (lookup.status !== "listing" && lookup.status !== "presented") return null;
  return projectPathOf(lookup.set, openPath.path);
}

function sightingOfOpenPath(
  lookup: SetPageLookup,
  openPath: OpenPath,
  bodyStanding: CacheStanding,
  bodyGoneFromServer: boolean,
): MemberSighting {
  if (openPath.open !== "path") return "unsettled";
  if (lookup.status !== "listing" && lookup.status !== "presented") {
    return "unsettled";
  }
  return sightingOf({
    setStanding: lookup.setStanding,
    listedInSet: listsMember(lookup.set, openPath.path),
    bodyStanding,
    bodyGoneFromServer,
  });
}

function isWatched(openDocument: OpenDocument): boolean {
  return openDocument.shows === "member" || openDocument.shows === "removed";
}

interface MemberBodyQuery {
  body: MemberBodyReading;
  goneFromServer: boolean;
}

function useMemberBodyQuery(openMember: string | null): MemberBodyQuery {
  const query = useQuery({
    queryKey:
      openMember === null
        ? queryKeys.disabled("doc-content")
        : queryKeys.docContent(openMember),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: openMember !== null`
    queryFn: () => fetchDocContent(openMember!),
    enabled: openMember !== null,
  });
  return {
    body: { fetched: query.data, standing: standingOf(query) },
    goneFromServer: query.isError && isGoneFromServer(query.error),
  };
}

function startsWith(key: readonly unknown[], prefix: readonly unknown[]) {
  return prefix.every((part, index) => key[index] === part);
}
