import { interpolatePath } from "@tanstack/react-router";
import type {
  DocTypeKey,
  DocTypeSet,
  DocumentInSet,
  IndexEntry,
  SetResponse,
} from "./types";

export type LibraryAddress =
  | {
      names: "listed-document";
      type: DocTypeKey;
      documentId: string;
    }
  | {
      names: "set-member";
      type: DocTypeKey;
      setId: string;
      memberPath: string;
    };

export type LibraryDocument = Pick<IndexEntry, "type" | "documentId"> &
  Partial<Pick<IndexEntry, "setId" | "setRelativePath">>;

export type ListedDocumentLink = {
  to: "/library/$type/$documentId";
  params: { type: DocTypeKey; documentId: string };
};

export type SetMemberLink = {
  to: "/library/$type/$documentId/$";
  params: { type: DocTypeKey; documentId: string; _splat: string };
};

export type LibraryLink = ListedDocumentLink | SetMemberLink;

function filenameStemOf(relPath: string): string {
  return relPath.split("/").at(-1)?.replace(/\.md$/, "") ?? relPath;
}

/** What a server that predates document ids would have its documents called. */
export function legacyDocumentIdOf(relPath: string): string {
  return filenameStemOf(relPath);
}

export function displayedIdentifierOf(
  entry: Pick<IndexEntry, "workItemId" | "documentId">,
): string {
  return entry.workItemId || entry.documentId;
}

export function libraryLink(document: LibraryDocument): ListedDocumentLink;
export function libraryLink(
  document: LibraryDocument,
  setDeclaration: DocTypeSet | null,
): LibraryLink;
export function libraryLink(
  document: LibraryDocument,
  setDeclaration: DocTypeSet | null = null,
): LibraryLink {
  const placement = memberPlacementOf(document, setDeclaration);
  if (placement) {
    return setMemberLink(
      document.type,
      placement.setId,
      placement.setRelativePath,
    );
  }
  return {
    to: "/library/$type/$documentId",
    params: { type: document.type, documentId: document.documentId },
  };
}

function memberPlacementOf(
  document: LibraryDocument,
  setDeclaration: DocTypeSet | null,
): { setId: string; setRelativePath: string } | undefined {
  const { setId, setRelativePath } = document;
  if (!setDeclaration || !setId || !setRelativePath) return undefined;
  if (setRelativePath === setDeclaration.root) return undefined;
  return { setId, setRelativePath };
}

export function setLink(type: DocTypeKey, setId: string): ListedDocumentLink {
  return {
    to: "/library/$type/$documentId",
    params: { type, documentId: setId },
  };
}

export function setMemberLink(
  type: DocTypeKey,
  setId: string,
  setRelativePath: string,
): SetMemberLink {
  return {
    to: "/library/$type/$documentId/$",
    params: { type, documentId: setId, _splat: setRelativePath },
  };
}

export function libraryHref(link: LibraryLink): string {
  return interpolatePath({ path: link.to, params: link.params })
    .interpolatedPath;
}

export function descriptiveSlugOf(
  entry: Pick<IndexEntry, "slug" | "relPath">,
): string {
  return entry.slug ?? filenameStemOf(entry.relPath);
}

export function resolveLibraryDocument(
  entries: readonly IndexEntry[],
  documentId: string,
  setDeclaration: DocTypeSet | null,
): IndexEntry | undefined {
  const namedById = entries.find((e) => e.documentId === documentId);
  if (setDeclaration !== null) return namedById;
  return (
    namedById ??
    entries.find((e) => filenameStemOf(e.relPath) === documentId) ??
    entries.find((e) => e.slug === documentId)
  );
}

/** The documents whose own frontmatter gives `id`. Where several do, it is no
 *  document's address. */
export function documentsClaiming(
  entries: readonly IndexEntry[],
  id: string,
): IndexEntry[] {
  return entries.filter((e) => e.frontmatterId === id);
}

export type SetMemberAddress =
  | { names: "root" }
  | { names: "document"; member: DocumentInSet };

export function resolveSetMemberAddress(
  set: SetResponse,
  memberPath: string,
): SetMemberAddress | undefined {
  if (memberPath === set.root.setRelativePath) return { names: "root" };
  const member = set.members.find(
    (m): m is DocumentInSet =>
      m.kind === "document" && m.setRelativePath === memberPath,
  );
  return member ? { names: "document", member } : undefined;
}

export function memberPathOf(splat: string | undefined): string | undefined {
  return splat || undefined;
}

export function listedDocumentIdOf(address: LibraryAddress): string {
  return address.names === "listed-document"
    ? address.documentId
    : address.setId;
}
