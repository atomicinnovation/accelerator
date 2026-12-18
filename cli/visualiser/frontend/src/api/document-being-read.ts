import type { DocumentInSet, IndexEntry, SetResponse } from "./types";

export interface DocumentBeingRead {
  path: string | null;
  relPath: string;
  title: string;
  frontmatter: Record<string, unknown>;
  frontmatterState: IndexEntry["frontmatterState"];
  etag: string;
  size: number | null;
  isSetMember: boolean;
}

export function libraryEntryBeingRead(entry: IndexEntry): DocumentBeingRead {
  return {
    path: entry.path,
    relPath: entry.relPath,
    title: entry.title,
    frontmatter: entry.frontmatter,
    frontmatterState: entry.frontmatterState,
    etag: entry.etag,
    size: entry.size,
    isSetMember: false,
  };
}

export function setMemberBeingRead(
  set: SetResponse,
  root: IndexEntry,
  member: DocumentInSet,
): DocumentBeingRead {
  return {
    path: besideTheRoot(root, member.setRelativePath),
    relPath: `${set.set.directory}/${member.setRelativePath}`,
    title: member.title,
    frontmatter: member.frontmatter,
    frontmatterState: member.frontmatterState,
    etag: member.etag,
    size: null,
    isSetMember: true,
  };
}

function besideTheRoot(
  root: IndexEntry,
  memberSetRelativePath: string,
): string | null {
  const rootSetRelativePath = root.setRelativePath;
  if (!rootSetRelativePath || !root.path.endsWith(`/${rootSetRelativePath}`)) {
    return null;
  }
  const setDirectory = root.path.slice(0, -rootSetRelativePath.length);
  return `${setDirectory}${memberSetRelativePath}`;
}
