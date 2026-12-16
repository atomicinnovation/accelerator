import { useQuery } from "@tanstack/react-query";
import {
  type DocumentBeingRead,
  libraryEntryBeingRead,
  setMemberBeingRead,
} from "./document-being-read";
import { fetchDocs, fetchSet, isGoneFromServer } from "./fetch";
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

export type MissingDocument =
  | { names: "page" }
  | { names: "document"; documentId: string }
  | { names: "path"; path: string }
  | { names: "member"; memberPath: string; set: IndexEntry };

export type LibraryDocumentLookup =
  | { status: "resolving" }
  | { status: "missing"; missing: MissingDocument }
  | { status: "shared"; holders: IndexEntry[] }
  | { status: "unreadable"; error: unknown }
  | {
      status: "found";
      document: DocumentBeingRead;
      missingOnceGone: MissingDocument;
    };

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
  | { status: "read"; set: SetResponse; root: IndexEntry };

interface SetToRead {
  type: DocTypeKey;
  setId: string;
  root: IndexEntry;
}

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
  };
}

export function setToRead(
  address: LibraryAddress | undefined,
  listed: ListedDocumentStep,
): SetToRead | undefined {
  if (address?.names !== "set-member" || listed.status !== "listed") {
    return undefined;
  }
  const root = listed.entry;
  if (listed.setDeclaration === null || !root?.setId) return undefined;
  return { type: address.type, setId: root.setId, root };
}

function useSetMemberStep(set: SetToRead | undefined): SetMemberStep {
  const query = useQuery({
    queryKey: set
      ? queryKeys.set(set.type, set.setId)
      : queryKeys.disabled("set"),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: set !== undefined`
    queryFn: () => fetchSet(set!.type, set!.setId),
    enabled: set !== undefined,
  });
  if (set === undefined) return { status: "not-addressed" };
  if (query.data !== undefined) {
    return { status: "read", set: query.data, root: set.root };
  }
  if (query.isError) {
    return isGoneFromServer(query.error)
      ? { status: "vanished" }
      : { status: "unreadable", error: query.error };
  }
  return { status: "resolving" };
}

function combineLookup(
  address: LibraryAddress | undefined,
  listed: ListedDocumentStep,
  member: SetMemberStep,
): LibraryDocumentLookup {
  if (listed.status !== "listed") return listed;
  if (address === undefined) return missing({ names: "page" });
  const { entry, holders } = listed;
  if (address.names === "listed-document") {
    const documentNamed: MissingDocument = {
      names: "document",
      documentId: address.documentId,
    };
    if (entry) return found(libraryEntryBeingRead(entry), documentNamed);
    return holders.length > 1
      ? { status: "shared", holders }
      : missing(documentNamed);
  }
  const setNamed: MissingDocument = {
    names: "document",
    documentId: address.setId,
  };
  if (entry === undefined) return missing(setNamed);
  switch (member.status) {
    case "not-addressed":
      return missing({
        names: "path",
        path: `${address.setId}/${address.memberPath}`,
      });
    case "resolving":
      return { status: "resolving" };
    case "unreadable":
      return member;
    case "vanished":
      return missing(setNamed);
    case "read":
      return memberOfReadSet(member.set, member.root, address.memberPath);
  }
}

function memberOfReadSet(
  set: SetResponse,
  root: IndexEntry,
  memberPath: string,
): LibraryDocumentLookup {
  const memberNamed: MissingDocument = {
    names: "member",
    memberPath,
    set: root,
  };
  const named = resolveSetMemberAddress(set, memberPath);
  switch (named?.names) {
    case "root":
      return found(libraryEntryBeingRead(root), memberNamed);
    case "document":
      return found(setMemberBeingRead(set, root, named.member), memberNamed);
    case undefined:
      return missing(memberNamed);
  }
}

function found(
  document: DocumentBeingRead,
  missingOnceGone: MissingDocument,
): LibraryDocumentLookup {
  return { status: "found", document, missingOnceGone };
}

function missing(document: MissingDocument): LibraryDocumentLookup {
  return { status: "missing", missing: document };
}
