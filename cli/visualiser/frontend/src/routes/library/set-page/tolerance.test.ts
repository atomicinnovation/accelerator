import { describe, expect, it } from "vitest";
import type {
  PageEntry,
  PageGroup,
  PageSection,
  PageSourcesBlock,
} from "../../../api/types";
import {
  groupHoldsEntries,
  knownSourcesBlockOf,
  markLookOf,
  noticeToneOf,
  pipOf,
  revealOf,
  sectionContentOf,
  spansOf,
  tokenStyleOf,
} from "./tolerance";

describe("markLookOf", () => {
  it.each([
    "neutral",
    "quiet",
    "strong",
    "accent",
    "green",
    "amber",
    "red",
  ])("reads %s as its own look", (tone) => {
    expect(markLookOf(tone)).toEqual({ look: tone });
  });

  it.each([1, 2, 3, 4, 5])("reads stage-%i as that stage", (stage) => {
    expect(markLookOf(`stage-${stage}`)).toEqual({ look: "stage", stage });
  });

  it.each([
    ["an unknown tone", "violet"],
    ["a stage beyond the ramp", "stage-9"],
    ["a stage before the ramp", "stage-0"],
    ["a non-string", 3],
  ])("reads %s as neutral", (_, tone) => {
    expect(markLookOf(tone)).toEqual({ look: "neutral" });
  });
});

describe("noticeToneOf", () => {
  it.each(["neutral", "warn", "error"])("reads %s as itself", (tone) => {
    expect(noticeToneOf(tone)).toBe(tone);
  });

  it.each([["info"], [null]])("reads %s as neutral", (tone) => {
    expect(noticeToneOf(tone)).toBe("neutral");
  });
});

describe("pipOf", () => {
  it.each(["filled", "hollow", "faded"])("reads %s as itself", (pip) => {
    expect(pipOf(pip)).toBe(pip);
  });

  it.each([["striped"], [null]])("reads %s as no pip", (pip) => {
    expect(pipOf(pip)).toBeNull();
  });
});

describe("tokenStyleOf", () => {
  it.each(["emphasis", "muted", "mono"])("reads %s as itself", (style) => {
    expect(tokenStyleOf(style)).toBe(style);
  });

  it("reads an unknown style as plain", () => {
    expect(tokenStyleOf("shouting")).toBe("plain");
  });
});

describe("revealOf", () => {
  it.each(["while-open", "always"])("reads %s as itself", (reveal) => {
    expect(revealOf(reveal)).toBe(reveal);
  });

  it("reads an unknown reveal as always", () => {
    expect(revealOf("on-hover")).toBe("always");
  });
});

describe("spansOf", () => {
  it("keeps every known span", () => {
    expect(
      spansOf([
        { kind: "plain", text: "plain " },
        { kind: "code", text: "code" },
        { kind: "link", href: "a.md", text: "a link" },
      ]),
    ).toEqual([
      { kind: "plain", text: "plain " },
      { kind: "code", text: "code" },
      { kind: "link", href: "a.md", text: "a link" },
    ]);
  });

  it("reads a string span as plain text", () => {
    expect(spansOf(["bare"])).toEqual([{ kind: "plain", text: "bare" }]);
  });

  it("reads an unknown object span with string text as plain text", () => {
    expect(spansOf([{ kind: "shout", text: "loud" }])).toEqual([
      { kind: "plain", text: "loud" },
    ]);
  });

  it("reads a link span with no string href as plain text", () => {
    expect(spansOf([{ kind: "link", href: null, text: "nowhere" }])).toEqual([
      { kind: "plain", text: "nowhere" },
    ]);
  });

  it("drops a span with no string text", () => {
    expect(
      spansOf([{ kind: "shout", text: 3 }, { kind: "plain" }, 7, null]),
    ).toEqual([]);
  });

  it("reads text that is not a list as nothing", () => {
    expect(spansOf(null)).toEqual([]);
  });
});

const ENTRY: PageEntry = {
  href: "a.md",
  label: null,
  path: null,
  tag: null,
  tokens: [],
  marks: [],
  notes: [],
  details: null,
  reveal: "always",
  children: [],
};

const GROUP: PageGroup = {
  tag: null,
  heading: "Heading",
  subheading: null,
  empty: null,
  entries: [ENTRY],
};

function section(content: Partial<PageSection>): PageSection {
  return {
    title: "Section",
    count: null,
    note: null,
    empty: null,
    groups: null,
    entries: null,
    ...content,
  };
}

describe("sectionContentOf", () => {
  it("reads a section's groups", () => {
    expect(sectionContentOf(section({ groups: [GROUP] }))).toEqual({
      holds: "groups",
      groups: [GROUP],
    });
  });

  it("reads a section's entries", () => {
    expect(sectionContentOf(section({ entries: [ENTRY] }))).toEqual({
      holds: "entries",
      entries: [ENTRY],
    });
  });

  it.each([
    ["neither key", section({})],
    ["no groups", section({ groups: [] })],
    ["no entries", section({ entries: [] })],
    [
      "neither key present at all",
      { title: "Section", count: null, note: null, empty: null } as PageSection,
    ],
  ])("reads a section with %s as holding nothing", (_, sectionWithNothing) => {
    expect(sectionContentOf(sectionWithNothing)).toEqual({ holds: "nothing" });
  });
});

describe("groupHoldsEntries", () => {
  it("holds entries when it lists one", () => {
    expect(groupHoldsEntries(GROUP)).toBe(true);
  });

  it("holds none when its list is empty", () => {
    expect(groupHoldsEntries({ ...GROUP, entries: [] })).toBe(false);
  });
});

function sourcesBlockWithTiers(
  ...tiers: PageSourcesBlock["entries"][number]["tier"][]
): PageSourcesBlock {
  return {
    kind: "sources",
    heading: "Sources",
    entries: tiers.map((tier) => ({
      title: "A source",
      url: null,
      tier,
      venue: null,
      metadata: [],
    })),
    emptyState: null,
    unread: null,
    linkOpensInNewTab: "opens in a new tab",
  };
}

const TIERED = {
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
} as const;

const REJECTED = { kind: "rejected", label: "unrecognised tier", text: "x" };

describe("knownSourcesBlockOf", () => {
  it("knows a block whose every tier is tiered or rejected", () => {
    const block = sourcesBlockWithTiers(TIERED, REJECTED);

    expect(knownSourcesBlockOf(block)).toEqual(block);
  });

  it("knows a block with no entries", () => {
    const block = sourcesBlockWithTiers();

    expect(knownSourcesBlockOf(block)).toEqual(block);
  });

  it("does not know a block with any tier of an unknown kind", () => {
    const block = sourcesBlockWithTiers(REJECTED, { kind: "graded" });

    expect(knownSourcesBlockOf(block)).toBeNull();
  });
});
