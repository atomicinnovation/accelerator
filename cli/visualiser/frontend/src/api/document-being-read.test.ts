import { describe, expect, it } from "vitest";
import { libraryEntryBeingRead } from "./document-being-read";
import { makeIndexEntry } from "./test-fixtures";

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
    });
  });
});
