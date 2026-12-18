import { describe, expect, it } from "vitest";
import {
  libraryEntryBeingRead,
  setMemberBeingRead,
} from "./document-being-read";
import { makeIndexEntry } from "./test-fixtures";
import type { DocumentInSet, IndexEntry, SetResponse } from "./types";

describe("libraryEntryBeingRead", () => {
  it("a library entry is read as itself, with its size and absolute path", () => {
    const entry = makeIndexEntry({
      path: "/p/meta/plans/foo.md",
      relPath: "meta/plans/foo.md",
      title: "Foo Plan",
      frontmatter: { status: "draft" },
      frontmatterState: "parsed",
      etag: "sha256-a",
      size: 100,
    });

    expect(libraryEntryBeingRead(entry)).toEqual({
      path: "/p/meta/plans/foo.md",
      relPath: "meta/plans/foo.md",
      title: "Foo Plan",
      frontmatter: { status: "draft" },
      frontmatterState: "parsed",
      etag: "sha256-a",
      size: 100,
      isSetMember: false,
    });
  });
});

describe("setMemberBeingRead", () => {
  const member: DocumentInSet = {
    kind: "document",
    setRelativePath: "a/b/c/doc.md",
    title: "Doc",
    frontmatter: { status: "draft" },
    frontmatterState: "parsed",
    mtimeMs: 0,
    etag: "sha256-member",
  };
  const set: SetResponse = {
    set: {
      type: "notes",
      id: "x",
      directory: "meta/x",
      presentation: "entry-point",
      views: [],
    },
    root: { ...member, setRelativePath: "manifest.md", etag: "sha256-root" },
    members: [member],
  };

  function rootAt(overrides: Partial<IndexEntry>): IndexEntry {
    return makeIndexEntry({
      type: "notes",
      path: "/p/meta/x/manifest.md",
      relPath: "meta/x/manifest.md",
      documentId: "x",
      setId: "x",
      setRelativePath: "manifest.md",
      ...overrides,
    });
  }

  it("a member is read inside its set's directory with its own set-relative path", () => {
    expect(setMemberBeingRead(set, rootAt({}), member).relPath).toBe(
      "meta/x/a/b/c/doc.md",
    );
  });

  it("a member's absolute path sits beside its root's", () => {
    expect(setMemberBeingRead(set, rootAt({}), member).path).toBe(
      "/p/meta/x/a/b/c/doc.md",
    );
  });

  it("a member's title, frontmatter, state and etag are its own, and it has no size", () => {
    expect(setMemberBeingRead(set, rootAt({}), member)).toMatchObject({
      title: "Doc",
      frontmatter: { status: "draft" },
      frontmatterState: "parsed",
      etag: "sha256-member",
      size: null,
      isSetMember: true,
    });
  });

  it("a member has no absolute path when the root's path does not end with its set-relative path, or the root has no set-relative path", () => {
    const elsewhere = rootAt({ path: "/p/elsewhere.md" });
    const unplaced = rootAt({ setRelativePath: null });

    expect(setMemberBeingRead(set, elsewhere, member).path).toBeNull();
    expect(setMemberBeingRead(set, unplaced, member).path).toBeNull();
  });

  it("a member has no absolute path when the root's filename only ends with its set-relative path", () => {
    const lookalike = rootAt({ path: "/p/meta/x/not-manifest.md" });

    expect(setMemberBeingRead(set, lookalike, member).path).toBeNull();
  });
});
