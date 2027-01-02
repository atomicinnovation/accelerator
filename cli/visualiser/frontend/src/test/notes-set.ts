import { makeIndexEntry } from "../api/test-fixtures";
import type {
  AssetInSet,
  DocTypeSet,
  DocumentInSet,
  IndexEntry,
  SetMember,
  SetResponse,
} from "../api/types";

export const NOTES_SET: DocTypeSet = {
  root: "index.md",
  documentSlots: ["a/b/c/*.md"],
  assetSlots: ["a/*.png"],
  presentation: "entry-point",
  statusRamp: null,
};

export function notesRoot(
  setId: string,
  overrides: Partial<IndexEntry> = {},
): IndexEntry {
  return makeIndexEntry({
    type: "notes",
    path: `/p/meta/notes/${setId}/index.md`,
    relPath: `meta/notes/${setId}/index.md`,
    documentId: setId,
    slug: null,
    title: `Set ${setId}`,
    setId,
    setRelativePath: "index.md",
    ...overrides,
  });
}

export function documentInSet(
  setRelativePath: string,
  overrides: Partial<DocumentInSet> = {},
): DocumentInSet {
  return {
    kind: "document",
    setRelativePath,
    title: setRelativePath,
    frontmatter: {},
    frontmatterState: "parsed",
    mtimeMs: 0,
    etag: `sha256-${setRelativePath}`,
    ...overrides,
  };
}

export function assetInSet(setRelativePath: string): AssetInSet {
  return { kind: "asset", setRelativePath, size: 1, mtimeMs: 0 };
}

export function notesSet(setId: string, members: SetMember[]): SetResponse {
  return {
    set: {
      type: "notes",
      id: setId,
      directory: `meta/notes/${setId}`,
      presentation: "entry-point",
      views: [],
    },
    root: documentInSet("index.md", { title: `Set ${setId}` }),
    members,
  };
}

export const PAGED_NOTES_SET: DocTypeSet = {
  ...NOTES_SET,
  presentation: "set-page",
};

export function pageViewHref(setId: string): string {
  return `/api/sets/notes/${encodeURIComponent(setId)}/views/page`;
}

export function pagedNotesSet(
  setId: string,
  members: SetMember[],
): SetResponse {
  const set = notesSet(setId, members);
  return {
    ...set,
    set: {
      ...set.set,
      presentation: "set-page",
      views: [{ name: "page", href: pageViewHref(setId) }],
    },
  };
}

export function plainNotesSet(
  setId: string,
  members: SetMember[],
): SetResponse {
  const set = notesSet(setId, members);
  return { ...set, set: { ...set.set, presentation: "set-page" } };
}
