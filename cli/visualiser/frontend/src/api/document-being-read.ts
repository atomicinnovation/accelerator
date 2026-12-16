import type { IndexEntry } from "./types";

export interface DocumentBeingRead {
  path: string | null;
  relPath: string;
  title: string;
  frontmatter: Record<string, unknown>;
  frontmatterState: IndexEntry["frontmatterState"];
  etag: string;
  size: number | null;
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
  };
}
