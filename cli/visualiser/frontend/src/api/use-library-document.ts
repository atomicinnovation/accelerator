import {
  type DocumentBeingRead,
  libraryEntryBeingRead,
  setMemberBeingRead,
} from "./document-being-read";
import {
  type LibraryAddress,
  resolveSetMemberAddress,
} from "./library-document-address";
import {
  type ListedDocumentStep,
  type SetMemberStep,
  type SetToRead,
  useListedDocumentStep,
  useSetMemberStep,
} from "./library-document-steps";
import type { IndexEntry, SetResponse } from "./types";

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

export type LibraryDocumentLookupWhen =
  | LibraryDocumentLookup
  | { status: "not-looked-up" };

export function useLibraryDocument(
  address: LibraryAddress | undefined,
): LibraryDocumentLookup {
  const { listed, member } = useLookupSteps(address, true);
  return combineLookup(address, listed, member);
}

export function useLibraryDocumentWhen(
  address: LibraryAddress | undefined,
  lookUp: boolean,
): LibraryDocumentLookupWhen {
  const { listed, member } = useLookupSteps(address, lookUp);
  if (!lookUp) return { status: "not-looked-up" };
  return combineLookup(address, listed, member);
}

function useLookupSteps(address: LibraryAddress | undefined, lookUp: boolean) {
  const listed = useListedDocumentStep(lookUp ? address : undefined);
  const member = useSetMemberStep(
    lookUp ? setHoldingMember(address, listed) : undefined,
  );
  return { listed, member };
}

function setHoldingMember(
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
