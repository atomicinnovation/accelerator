import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { type CacheStanding, standingOf } from "./cache-standing";
import { fetchDocContent } from "./fetch";
import {
  type LibraryAddress,
  listedDocumentIdOf,
} from "./library-document-address";
import {
  type OpenDocument,
  type OpenPath,
  openDocumentOf,
  openPathOf,
} from "./open-document";
import { queryKeys } from "./query-keys";
import { useDefaultMemberLatch } from "./use-default-member-latch";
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
  const body = useMemberBodyQuery(openMember);
  const openDocument = openDocumentOf(lookup, openPath);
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
    watchedMember: openDocument.shows === "member" ? openMember : null,
    releaseDefault,
  };
}

function openMemberOf(
  lookup: SetPageLookup,
  openPath: OpenPath,
): string | null {
  if (openPath.open !== "path") return null;
  if (lookup.status !== "listing" && lookup.status !== "presented") return null;
  return `${lookup.set.set.directory}/${openPath.path}`;
}

function useMemberBodyQuery(openMember: string | null): MemberBodyReading {
  const query = useQuery({
    queryKey:
      openMember === null
        ? queryKeys.disabled("doc-content")
        : queryKeys.docContent(openMember),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: openMember !== null`
    queryFn: () => fetchDocContent(openMember!),
    enabled: openMember !== null,
  });
  return { fetched: query.data, standing: standingOf(query) };
}

function startsWith(key: readonly unknown[], prefix: readonly unknown[]) {
  return prefix.every((part, index) => key[index] === part);
}
