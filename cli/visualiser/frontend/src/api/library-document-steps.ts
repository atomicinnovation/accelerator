import { useQuery } from "@tanstack/react-query";
import { type CacheStanding, standingOf } from "./cache-standing";
import { fetchDocs, fetchSet, isGoneFromServer } from "./fetch";
import {
  documentsClaiming,
  type LibraryAddress,
  listedDocumentIdOf,
  resolveLibraryDocument,
} from "./library-document-address";
import { queryKeys } from "./query-keys";
import type { DocTypeKey, DocTypeSet, IndexEntry, SetResponse } from "./types";
import { useSetDeclarations } from "./use-set-declarations";

export type ListedDocumentStep =
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | {
      status: "listed";
      setDeclaration: DocTypeSet | null;
      entry: IndexEntry | undefined;
      holders: IndexEntry[];
      standing: CacheStanding;
    };

export type SetMemberStep =
  | { status: "not-addressed" }
  | { status: "resolving" }
  | { status: "vanished" }
  | { status: "unreadable"; error: unknown }
  | {
      status: "read";
      set: SetResponse;
      root: IndexEntry;
      standing: CacheStanding;
    };

export interface SetToRead {
  type: DocTypeKey;
  setId: string;
  root: IndexEntry;
}

export function useListedDocumentStep(
  address: LibraryAddress | undefined,
): ListedDocumentStep {
  const declarations = useSetDeclarations();
  const listing = useQuery({
    queryKey: address
      ? queryKeys.docs(address.type)
      : queryKeys.disabled("docs"),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: address !== undefined`
    queryFn: () => fetchDocs(address!.type),
    enabled: address !== undefined,
  });
  if (address === undefined) {
    return {
      status: "listed",
      setDeclaration: null,
      entry: undefined,
      holders: [],
      standing: "current",
    };
  }
  if (listing.data === undefined && listing.isError) {
    return { status: "unreadable", error: listing.error };
  }
  if (declarations.status === "unreadable" && address.names === "set-member") {
    return { status: "unreadable", error: declarations.error };
  }
  if (listing.data === undefined || declarations.status === "pending") {
    return { status: "resolving" };
  }
  const setDeclaration =
    declarations.status === "known"
      ? declarations.setDeclarationOf(address.type)
      : null;
  return {
    status: "listed",
    setDeclaration,
    entry: resolveLibraryDocument(
      listing.data,
      listedDocumentIdOf(address),
      setDeclaration,
    ),
    holders: documentsClaiming(listing.data, listedDocumentIdOf(address)),
    standing: standingOf(listing),
  };
}

export function useSetMemberStep(set: SetToRead | undefined): SetMemberStep {
  const query = useQuery({
    queryKey: set
      ? queryKeys.set(set.type, set.setId)
      : queryKeys.disabled("set"),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: set !== undefined`
    queryFn: () => fetchSet(set!.type, set!.setId),
    enabled: set !== undefined,
  });
  if (set === undefined) return { status: "not-addressed" };
  if (query.isError && isGoneFromServer(query.error)) {
    return { status: "vanished" };
  }
  if (query.data !== undefined) {
    return {
      status: "read",
      set: query.data,
      root: set.root,
      standing: standingOf(query),
    };
  }
  if (query.isError) return { status: "unreadable", error: query.error };
  return { status: "resolving" };
}
