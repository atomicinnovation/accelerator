import { useQuery } from "@tanstack/react-query";
import {
  type DocumentBeingRead,
  libraryEntryBeingRead,
} from "./document-being-read";
import { fetchDocs } from "./fetch";
import {
  documentsClaiming,
  resolveLibraryDocument,
} from "./library-document-address";
import { queryKeys } from "./query-keys";
import type { DocTypeSet, IndexEntry } from "./types";
import type { LibraryAddress } from "./use-library-address";
import { useSetDeclarations } from "./use-set-declarations";

export type LibraryDocumentLookup =
  | { status: "resolving" }
  | { status: "missing" }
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

export function useLibraryDocument(
  address: LibraryAddress | undefined,
): LibraryDocumentLookup {
  return combineLookup(useListedDocumentStep(address));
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
      address.documentId,
      setDeclaration,
    ),
    holders: documentsClaiming(listing.data, address.documentId),
  };
}

function combineLookup(listed: ListedDocumentStep): LibraryDocumentLookup {
  switch (listed.status) {
    case "resolving":
    case "unreadable":
      return listed;
    case "listed":
      if (listed.entry) {
        return {
          status: "found",
          document: libraryEntryBeingRead(listed.entry),
        };
      }
      return listed.holders.length > 1
        ? { status: "shared", holders: listed.holders }
        : { status: "missing" };
  }
}
