import { useQuery } from "@tanstack/react-query";
import {
  type DocumentBeingRead,
  libraryEntryBeingRead,
  setMemberBeingRead,
} from "./document-being-read";
import { FetchError, fetchDocs, fetchSet } from "./fetch";
import {
  documentsClaiming,
  type LibraryAddress,
  listedDocumentIdOf,
  resolveLibraryDocument,
  resolveSetMemberAddress,
} from "./library-document-address";
import { queryKeys } from "./query-keys";
import type { DocTypeKey, DocTypeSet, IndexEntry, SetResponse } from "./types";
import { useSetDeclarations } from "./use-set-declarations";

export type LibraryDocumentLookup =
  | { status: "resolving" }
  | { status: "missing"; missing: LibraryAddress["names"] }
  | { status: "shared"; holders: IndexEntry[] }
  | { status: "unreadable"; error: unknown }
  | { status: "found"; document: DocumentBeingRead };

type ListedDocumentStep =
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | {
      status: "listed";
      setDeclaration: DocTypeSet | null;
      entry: IndexEntry | undefined;
      holders: IndexEntry[];
    };

type SetMemberStep =
  | { status: "not-addressed" }
  | { status: "resolving" }
  | { status: "vanished" }
  | { status: "unreadable"; error: unknown }
  | { status: "read"; set: SetResponse };

interface SetIdentity {
  type: DocTypeKey;
  setId: string;
}

const LISTED_DOCUMENT_MISSING: LibraryDocumentLookup = {
  status: "missing",
  missing: "listed-document",
};

const SET_MEMBER_MISSING: LibraryDocumentLookup = {
  status: "missing",
  missing: "set-member",
};

export function useLibraryDocument(
  address: LibraryAddress | undefined,
): LibraryDocumentLookup {
  const listed = useListedDocumentStep(address);
  const member = useSetMemberStep(setToRead(address, listed));
  return combineLookup(address, listed, member);
}

function useListedDocumentStep(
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
    };
  }
  if (listing.data === undefined && listing.isError) {
    return { status: "unreadable", error: listing.error };
  }
  if (declarations.status === "unreadable") {
    return { status: "unreadable", error: declarations.error };
  }
  if (listing.data === undefined || declarations.status === "pending") {
    return { status: "resolving" };
  }
  const setDeclaration = declarations.setDeclarationOf(address.type);
  return {
    status: "listed",
    setDeclaration,
    entry: resolveLibraryDocument(
      listing.data,
      listedDocumentIdOf(address),
      setDeclaration,
    ),
    holders: documentsClaiming(listing.data, listedDocumentIdOf(address)),
  };
}

export function setToRead(
  address: LibraryAddress | undefined,
  listed: ListedDocumentStep,
): SetIdentity | undefined {
  if (address?.names !== "set-member" || listed.status !== "listed") {
    return undefined;
  }
  const setId = listed.entry?.setId;
  if (listed.setDeclaration === null || !setId) return undefined;
  return { type: address.type, setId };
}

function useSetMemberStep(set: SetIdentity | undefined): SetMemberStep {
  const query = useQuery({
    queryKey: set
      ? queryKeys.set(set.type, set.setId)
      : queryKeys.disabled("set"),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: set !== undefined`
    queryFn: () => fetchSet(set!.type, set!.setId),
    enabled: set !== undefined,
  });
  if (set === undefined) return { status: "not-addressed" };
  if (query.data !== undefined) return { status: "read", set: query.data };
  if (query.isError) {
    return isVanished(query.error)
      ? { status: "vanished" }
      : { status: "unreadable", error: query.error };
  }
  return { status: "resolving" };
}

function isVanished(error: unknown): boolean {
  return error instanceof FetchError && error.status === 404;
}

function combineLookup(
  address: LibraryAddress | undefined,
  listed: ListedDocumentStep,
  member: SetMemberStep,
): LibraryDocumentLookup {
  if (listed.status !== "listed") return listed;
  const { entry, setDeclaration, holders } = listed;
  if (address?.names !== "set-member") {
    if (entry) {
      return { status: "found", document: libraryEntryBeingRead(entry) };
    }
    return holders.length > 1
      ? { status: "shared", holders }
      : LISTED_DOCUMENT_MISSING;
  }
  if (setDeclaration === null || !entry?.setId) return LISTED_DOCUMENT_MISSING;
  switch (member.status) {
    case "not-addressed":
    case "resolving":
      return { status: "resolving" };
    case "unreadable":
      return member;
    case "vanished":
      return LISTED_DOCUMENT_MISSING;
    case "read":
      return memberOfReadSet(member.set, entry, address.memberPath);
  }
}

function memberOfReadSet(
  set: SetResponse,
  root: IndexEntry,
  memberPath: string,
): LibraryDocumentLookup {
  const named = resolveSetMemberAddress(set, memberPath);
  switch (named?.names) {
    case "root":
      return { status: "found", document: libraryEntryBeingRead(root) };
    case "document":
      return {
        status: "found",
        document: setMemberBeingRead(set, root, named.member),
      };
    case undefined:
      return SET_MEMBER_MISSING;
  }
}
