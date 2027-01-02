import { describe, expect, it } from "vitest";
import type {
  PageChecklistBlock,
  PageMemberBody,
  PageReplacement,
  PageSourcesBlock,
} from "../../../api/types";
import { composeMemberBody } from "./member-body";

const SOURCES: PageSourcesBlock = {
  kind: "sources",
  heading: "Sources",
  entries: [
    {
      title: "Planning survey",
      url: "https://a.example/",
      tier: {
        kind: "tiered",
        base: {
          tone: "accent",
          pip: "filled",
          text: "tier-1",
          detail: null,
          href: null,
        },
        retracted: null,
        withdrawn: null,
        also: [],
      },
      venue: null,
      metadata: [],
    },
  ],
  emptyState: null,
  unread: null,
  linkOpensInNewTab: "opens in a new tab",
};

const CHECKLIST: PageChecklistBlock = {
  kind: "checklist",
  summary: null,
  groups: [{ heading: "Round 1", items: [] }],
};

function numberedLines(count: number): string {
  return Array.from({ length: count }, (_, at) => `line ${at + 1}\n`).join("");
}

function replacing(
  firstLine: number,
  lastLine: number,
  block: PageReplacement["block"] = CHECKLIST,
): PageReplacement {
  return { firstLine, lastLine, block };
}

function bodyOf(
  replacements: PageReplacement[],
  etag: string | null = "abc",
): PageMemberBody {
  return { replacements, unreadable: null, etag };
}

function fetched(content: string, etag = '"abc"') {
  return { content, etag };
}

describe("composeMemberBody", () => {
  it("puts a checklist in place of the lines it replaces, between markdown", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(12)),
      bodyOf([replacing(5, 9)]),
    );

    expect(parts).toEqual([
      { kind: "markdown", text: "line 1\nline 2\nline 3\nline 4\n" },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "line 10\nline 11\nline 12\n" },
    ]);
  });

  it("puts each of several checklists in place, keeping the markdown between them", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(10)),
      bodyOf([replacing(3, 4), replacing(7, 8)]),
    );

    expect(parts).toEqual([
      { kind: "markdown", text: "line 1\nline 2\n" },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "line 5\nline 6\n" },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "line 9\nline 10\n" },
    ]);
  });

  it("puts adjacent checklists side by side with no markdown between", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(6)),
      bodyOf([replacing(2, 3), replacing(4, 5)]),
    );

    expect(parts).toEqual([
      { kind: "markdown", text: "line 1\n" },
      { kind: "checklist", block: CHECKLIST },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "line 6\n" },
    ]);
  });

  it("carries the body's link reference definitions into every markdown part", () => {
    const content =
      "See [the paper][p].\n- [ ] one\n- [ ] two\nAfter.\n[p]: https://example.com\n";

    const parts = composeMemberBody(
      fetched(content),
      bodyOf([replacing(2, 3)]),
    );

    expect(parts).toEqual([
      {
        kind: "markdown",
        text: "See [the paper][p].\n\n[p]: https://example.com\n",
      },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "After.\n[p]: https://example.com\n" },
    ]);
  });

  it("sets a carried definition apart from a last line with no line ending", () => {
    const content = "[p]: https://example.com\n- [ ] one\nSee [the paper][p].";

    const parts = composeMemberBody(
      fetched(content),
      bodyOf([replacing(2, 2)]),
    );

    expect(parts[2]).toEqual({
      kind: "markdown",
      text: "See [the paper][p].\n\n[p]: https://example.com\n",
    });
  });

  it("does not copy a footnote's definition, which would render twice", () => {
    const content = "A claim.[^1]\n- [ ] one\n[^1]: A source.\n";

    const parts = composeMemberBody(
      fetched(content),
      bodyOf([replacing(2, 2)]),
    );

    expect(parts[0]).toEqual({ kind: "markdown", text: "A claim.[^1]\n" });
  });

  it("drops a replacement whose last line the body no longer holds", () => {
    const content = numberedLines(8);

    expect(
      composeMemberBody(fetched(content), bodyOf([replacing(5, 9)])),
    ).toEqual([{ kind: "markdown", text: content }]);
  });

  it("keeps a replacement ending on the body's last line", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(9)),
      bodyOf([replacing(5, 9)]),
    );

    expect(parts.map((part) => part.kind)).toEqual(["markdown", "checklist"]);
  });

  it("shows a body whose etag differs as plain markdown with its frontmatter stripped", () => {
    const content = "---\ntitle: Outline\n---\nline 4\nline 5\n";

    expect(
      composeMemberBody(fetched(content, '"other"'), bodyOf([replacing(4, 5)])),
    ).toEqual([{ kind: "markdown", text: "line 4\nline 5\n" }]);
  });

  it("applies the replacements when the quoted fetched etag is the body's etag", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(3), '"abc"'),
      bodyOf([replacing(2, 2)], "abc"),
    );

    expect(parts).toContainEqual({ kind: "checklist", block: CHECKLIST });
  });

  it("applies the replacements when the view read no body", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(3)),
      bodyOf([replacing(2, 2)], null),
    );

    expect(parts).toContainEqual({ kind: "checklist", block: CHECKLIST });
  });

  it("counts lines ending in CRLF as the server does", () => {
    const parts = composeMemberBody(
      fetched("line 1\r\nline 2\r\nline 3\r\nline 4\r\n"),
      bodyOf([replacing(2, 3)]),
    );

    expect(parts).toEqual([
      { kind: "markdown", text: "line 1\r\n" },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "line 4\r\n" },
    ]);
  });

  it("counts a last line with no line ending", () => {
    const parts = composeMemberBody(
      fetched("line 1\nline 2\nline 3"),
      bodyOf([replacing(3, 3)]),
    );

    expect(parts.map((part) => part.kind)).toEqual(["markdown", "checklist"]);
  });

  it("keeps the lines of a replacement whose block it does not know", () => {
    const content = numberedLines(4);

    expect(
      composeMemberBody(
        fetched(content),
        bodyOf([replacing(2, 3, { kind: "timeline", rows: [] })]),
      ),
    ).toEqual([{ kind: "markdown", text: content }]);
  });

  it("strips the frontmatter from the leading part only", () => {
    const content =
      "---\ntitle: Outline\n---\nintro\nreplaced\n---\nnot: frontmatter\n---\n";

    expect(
      composeMemberBody(fetched(content), bodyOf([replacing(5, 5)])),
    ).toEqual([
      { kind: "markdown", text: "intro\n" },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "---\nnot: frontmatter\n---\n" },
    ]);
  });

  it("puts a sources block in place of the lines it replaces, between markdown", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(6)),
      bodyOf([replacing(3, 4, SOURCES)]),
    );

    expect(parts).toEqual([
      { kind: "markdown", text: "line 1\nline 2\n" },
      { kind: "sources", block: SOURCES },
      { kind: "markdown", text: "line 5\nline 6\n" },
    ]);
  });

  it("puts a checklist and a sources block on one body in order", () => {
    const parts = composeMemberBody(
      fetched(numberedLines(7)),
      bodyOf([replacing(2, 3), replacing(5, 6, SOURCES)]),
    );

    expect(parts).toEqual([
      { kind: "markdown", text: "line 1\n" },
      { kind: "checklist", block: CHECKLIST },
      { kind: "markdown", text: "line 4\n" },
      { kind: "sources", block: SOURCES },
      { kind: "markdown", text: "line 7\n" },
    ]);
  });

  it("ends a CRLF body with a sources block running to its last line", () => {
    const parts = composeMemberBody(
      fetched("intro\r\n## Sources\r\n- [T](https://a.example/)"),
      bodyOf([replacing(2, 3, SOURCES)]),
    );

    expect(parts).toEqual([
      { kind: "markdown", text: "intro\r\n" },
      { kind: "sources", block: SOURCES },
    ]);
  });

  it("keeps the lines of a sources block holding a tier of unknown kind", () => {
    const content = numberedLines(4);
    const [known] = SOURCES.entries;
    const unknownTier = {
      ...SOURCES,
      entries: [known, { ...known, tier: { kind: "graded" } }],
    } as PageSourcesBlock;

    expect(
      composeMemberBody(
        fetched(content),
        bodyOf([replacing(2, 3, unknownTier)]),
      ),
    ).toEqual([{ kind: "markdown", text: content }]);
  });

  it("applies neither a checklist nor a sources block under a stale etag", () => {
    const content = numberedLines(6);

    expect(
      composeMemberBody(
        fetched(content, '"other"'),
        bodyOf([replacing(2, 3), replacing(5, 6, SOURCES)]),
      ),
    ).toEqual([{ kind: "markdown", text: content }]);
  });
});
