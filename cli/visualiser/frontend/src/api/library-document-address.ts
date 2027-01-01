import { interpolatePath } from "@tanstack/react-router";
import type { DocTypeKey, IndexEntry } from "./types";

export type LibraryDocument = Pick<IndexEntry, "type" | "documentId">;

export interface LibraryLink {
  to: "/library/$type/$documentId";
  params: { type: DocTypeKey; documentId: string };
}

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

export function libraryLink(document: LibraryDocument): LibraryLink {
  return {
    to: "/library/$type/$documentId",
    params: { type: document.type, documentId: document.documentId },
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
): IndexEntry | undefined {
  return (
    entries.find((e) => e.documentId === documentId) ??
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
