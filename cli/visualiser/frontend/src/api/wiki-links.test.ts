import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { makeIndexEntry } from "./test-fixtures";
import {
  buildBareIdPattern,
  buildWikiLinkIndex,
  buildWikiLinkPattern,
  resolveWikiLink,
  splitByBareIds,
  wikiLinkOf,
} from "./wiki-links";

const keyed = String.raw`[A-Za-z][A-Za-z0-9]*-\d+|\d+`;

/** Reset the regex's `lastIndex` between matches so global-flag state
 *  doesn't leak across tests. Tests should always create matches via
 *  `[...source.matchAll(regex)]` (which is iterator-based and
 *  state-safe), or call `.exec` once per assertion. */
function matches(s: string): Array<{ prefix: string; n: string }> {
  const out: Array<{ prefix: string; n: string }> = [];
  for (const m of s.matchAll(buildWikiLinkPattern())) {
    const { prefix, id } = wikiLinkOf(m);
    out.push({ prefix, n: id });
  }
  return out;
}

describe("buildWikiLinkPattern", () => {
  // ── Step 3.1 ─────────────────────────────────────────────────────────
  it("matches both ADR and WORK-ITEM forms", () => {
    const m = matches("see [[ADR-0017]] and [[WORK-ITEM-1]]");
    expect(m).toEqual([
      { prefix: "ADR", n: "0017" },
      { prefix: "WORK-ITEM", n: "1" },
    ]);
  });

  // ── Step 3.2 ─────────────────────────────────────────────────────────
  it("does not match bare numeric form", () => {
    expect(matches("[[0001]]")).toEqual([]);
  });

  // ── Step 3.3 ─────────────────────────────────────────────────────────
  it("does not match unknown prefix", () => {
    expect(matches("[[EPIC-0001]]")).toEqual([]);
  });

  // ── Step 3.4 ─────────────────────────────────────────────────────────
  it("does not match uppercase-mismatched form", () => {
    expect(matches("[[adr-0001]]")).toEqual([]);
    expect(matches("[[Adr-0001]]")).toEqual([]);
  });

  // ── Step 3.4b ────────────────────────────────────────────────────────
  // buildWikiLinkPattern uses `\d+` (no upper limit), so long digit
  // runs DO match. The old WIKI_LINK_PATTERN had a {1,6} cap to guard
  // Number.MAX_SAFE_INTEGER — with string-based IDs that concern is gone.
  it("matches digit-runs longer than six (no upper limit)", () => {
    expect(matches("[[ADR-9999999]]")).toEqual([
      { prefix: "ADR", n: "9999999" },
    ]);
  });

  // ── Step 3.4c ────────────────────────────────────────────────────────
  it("boundary cases", () => {
    expect(matches("[[ADR-0001]].")).toEqual([{ prefix: "ADR", n: "0001" }]);
    expect(matches("prefix[[ADR-0001]]suffix")).toEqual([
      { prefix: "ADR", n: "0001" },
    ]);
    expect(matches("[[ADR-]]")).toEqual([]);
    expect(matches("[[ADR-0001a]]")).toEqual([]);
  });

  // ── Keyed-token tests ─────────────────────────────────────────────────
  it("matches key-prefixed work-item ids under a keyed token", () => {
    const pattern = buildWikiLinkPattern(keyed);
    const text = "See [[WORK-ITEM-PROJ-0042]] for context";
    const ms = [...text.matchAll(pattern)];
    expect(ms).toHaveLength(1);
    expect(wikiLinkOf(ms[0]).id).toBe("PROJ-0042");
  });

  it("matches a bare number under a keyed token", () => {
    const pattern = buildWikiLinkPattern(keyed);
    const text = "See [[WORK-ITEM-0007]] for legacy context";
    const ms = [...text.matchAll(pattern)];
    expect(ms).toHaveLength(1);
    expect(wikiLinkOf(ms[0]).id).toBe("0007");
  });

  it("matches bare-number work-item ids before a token is served", () => {
    const pattern = buildWikiLinkPattern();
    const text = "See [[WORK-ITEM-0042]] and [[ADR-0023]]";
    const ms = [...text.matchAll(pattern)];
    expect(ms).toHaveLength(2);
  });

  it("does not match a hyphenated key", () => {
    const pattern = buildWikiLinkPattern(keyed);
    const text = "See [[WORK-ITEM-ACME-CORE-0042]]";
    const ms = [...text.matchAll(pattern)];
    expect(ms).toHaveLength(0);
  });
});

describe("buildWikiLinkIndex", () => {
  // ── Step 3.5 ─────────────────────────────────────────────────────────
  it("indexes ADRs by adr_id when present", () => {
    const adr = makeIndexEntry({
      type: "decisions",
      relPath: "meta/decisions/ADR-0017-foo.md",
      frontmatter: { adr_id: "ADR-0017" },
    });
    const idx = buildWikiLinkIndex([adr], []);
    expect(idx.adrById.get(17)).toBe(adr);
  });

  // ── Step 3.6 ─────────────────────────────────────────────────────────
  it("falls back to filename prefix for ADRs missing adr_id", () => {
    const adr = makeIndexEntry({
      type: "decisions",
      relPath: "meta/decisions/ADR-0042-foo.md",
      frontmatter: {},
    });
    const idx = buildWikiLinkIndex([adr], []);
    expect(idx.adrById.get(42)).toBe(adr);
  });

  // ── Step 3.7 ─────────────────────────────────────────────────────────
  it("prefers adr_id over filename when both are present and disagree", () => {
    const adr = makeIndexEntry({
      type: "decisions",
      relPath: "meta/decisions/ADR-0042-foo.md",
      frontmatter: { adr_id: "ADR-0099" },
    });
    const idx = buildWikiLinkIndex([adr], []);
    expect(idx.adrById.get(99)).toBe(adr);
    expect(idx.adrById.get(42)).toBeUndefined();
  });

  // ── Step 3.7b ────────────────────────────────────────────────────────
  it("picks earliest-relPath on duplicate IDs", () => {
    const earlier = makeIndexEntry({
      type: "decisions",
      relPath: "meta/decisions/ADR-0017-aaa.md",
      frontmatter: { adr_id: "ADR-0017" },
    });
    const later = makeIndexEntry({
      type: "decisions",
      relPath: "meta/decisions/ADR-0017-zzz.md",
      frontmatter: { adr_id: "ADR-0017" },
    });
    // Insert in non-lexical order to verify the tie-break is independent of input order.
    const idx = buildWikiLinkIndex([later, earlier], []);
    expect(idx.adrById.get(17)).toBe(earlier);
  });

  // ── Step 3.7c ────────────────────────────────────────────────────────
  it("defensively filters by entry type", () => {
    // A plan mistakenly passed as a work item must not appear in workItemById,
    // even if it has a workItemId set.
    const planMaskedAsWorkItem = makeIndexEntry({
      type: "plans",
      relPath: "meta/plans/2026-04-18-foo.md",
      workItemId: "2026",
    });
    const idx = buildWikiLinkIndex([], [planMaskedAsWorkItem]);
    expect(idx.workItemById.get("2026")).toBeUndefined();
  });

  // ── Step 3.8 ─────────────────────────────────────────────────────────
  it("indexes work items by workItemId (string key)", () => {
    const workItem = makeIndexEntry({
      type: "work-items",
      relPath: "meta/work/0001-foo.md",
      workItemId: "0001",
    });
    const idx = buildWikiLinkIndex([], [workItem]);
    expect(idx.workItemById.get("0001")).toBe(workItem);
  });

  it("indexes project-prefixed work items by full string ID", () => {
    const workItem = makeIndexEntry({
      type: "work-items",
      relPath: "meta/work/PROJ-0042-foo.md",
      workItemId: "PROJ-0042",
      title: "Proj",
    });
    const idx = buildWikiLinkIndex([], [workItem]);
    expect(resolveWikiLink("WORK-ITEM", "PROJ-0042", idx)?.title).toBe("Proj");
  });
});

describe("resolving a work item in any case", () => {
  it("resolves a link spelled in another case to the item", () => {
    const item = makeIndexEntry({
      type: "work-items",
      relPath: "meta/work/PP_0042-foo.md",
      workItemId: "PP_0042",
      title: "Foo",
    });
    const idx = buildWikiLinkIndex([], [item]);
    expect(resolveWikiLink("WORK-ITEM", "pp_0042", idx)?.title).toBe("Foo");
  });
});

describe("resolveWikiLink", () => {
  const adr = makeIndexEntry({
    type: "decisions",
    relPath: "meta/decisions/ADR-0017-foo.md",
    documentId: "ADR-0017",
    title: "Configuration extension points",
    frontmatter: { adr_id: "ADR-0017" },
  });
  const workItem = makeIndexEntry({
    type: "work-items",
    relPath: "meta/work/0001-foo.md",
    documentId: "0001",
    title: "Three-layer review system architecture",
    workItemId: "0001",
  });
  const idx = buildWikiLinkIndex([adr], [workItem]);

  // ── Step 3.9 ─────────────────────────────────────────────────────────
  it("returns null for unknown ADR id", () => {
    expect(resolveWikiLink("ADR", "9999", idx)).toBeNull();
  });

  // ── Step 3.10 ────────────────────────────────────────────────────────
  it("returns href and title for known ADR", () => {
    expect(resolveWikiLink("ADR", "17", idx)).toEqual({
      href: "/library/decisions/ADR-0017",
      title: "Configuration extension points",
    });
  });

  // ── Step 3.11 ────────────────────────────────────────────────────────
  it("returns href and title for known work item", () => {
    expect(resolveWikiLink("WORK-ITEM", "0001", idx)).toEqual({
      href: "/library/work-items/0001",
      title: "Three-layer review system architecture",
    });
  });

  // ── Step 3.12 ────────────────────────────────────────────────────────
  it("returns null for unknown work item", () => {
    expect(resolveWikiLink("WORK-ITEM", "9999", idx)).toBeNull();
  });

  // ── Step 3.13 ────────────────────────────────────────────────────────
  it("ADR id string is parsed to integer for lookup (leading zeros transparent)", () => {
    // resolveWikiLink takes a raw string from the regex capture group.
    // ADR lookups parse the string to int internally, so '0017' and '17'
    // both hit the same entry keyed on 17.
    expect(resolveWikiLink("ADR", "0017", idx)?.href).toBe(
      "/library/decisions/ADR-0017",
    );
    expect(resolveWikiLink("ADR", "17", idx)?.href).toBe(
      "/library/decisions/ADR-0017",
    );
  });

  it("resolves a project-prefixed work item via full string id", () => {
    const projItem = makeIndexEntry({
      type: "work-items",
      relPath: "meta/work/PROJ-0042-foo.md",
      documentId: "PROJ-0042",
      title: "Foo work item",
      workItemId: "PROJ-0042",
    });
    const projIdx = buildWikiLinkIndex([], [projItem]);
    expect(resolveWikiLink("WORK-ITEM", "PROJ-0042", projIdx)).toEqual({
      href: "/library/work-items/PROJ-0042",
      title: "Foo work item",
    });
  });

  it("links a work item by its id", () => {
    const item = makeIndexEntry({
      type: "work-items",
      relPath: "meta/work/0042-bar.md",
      documentId: "0042",
      workItemId: "0042",
    });
    expect(
      resolveWikiLink("WORK-ITEM", "0042", buildWikiLinkIndex([], [item]))
        ?.href,
    ).toBe("/library/work-items/0042");
  });

  it("links a decision by its id", () => {
    const decision = makeIndexEntry({
      type: "decisions",
      relPath: "meta/decisions/ADR-0067-baz.md",
      documentId: "ADR-0067",
      frontmatter: { adr_id: "ADR-0067" },
    });
    expect(
      resolveWikiLink("ADR", "0067", buildWikiLinkIndex([decision], []))?.href,
    ).toBe("/library/decisions/ADR-0067");
  });

  it("links a decision with no id by its filename stem", () => {
    const decision = makeIndexEntry({
      type: "decisions",
      relPath: "meta/decisions/ADR-0068-qux.md",
      documentId: null,
      frontmatter: { adr_id: "ADR-0068" },
    });
    expect(
      resolveWikiLink("ADR", "0068", buildWikiLinkIndex([decision], []))?.href,
    ).toBe("/library/decisions/ADR-0068-qux");
  });
});

describe("buildBareIdPattern", () => {
  it("matches bare ADR and WORK-ITEM tokens before a token is served", () => {
    const re = buildBareIdPattern();
    expect("ADR-0001".match(re)).not.toBeNull();
    expect("WORK-ITEM-0042".match(re)).not.toBeNull();
  });

  it("captures the inner token even when wrapped in brackets", () => {
    const re = buildBareIdPattern();
    const matches = [..."[[WORK-ITEM-0042]]".matchAll(re)];
    expect(matches.length).toBe(1);
    expect(wikiLinkOf(matches[0])).toEqual({
      prefix: "WORK-ITEM",
      id: "0042",
    });
  });

  it("matches key-prefixed forms under a keyed token", () => {
    const re = buildBareIdPattern(keyed);
    expect("WORK-ITEM-PROJ-0042".match(re)).not.toBeNull();
    expect("WORK-ITEM-0042".match(re)).not.toBeNull();
  });

  it("does not match non-token text", () => {
    const re = buildBareIdPattern();
    expect("see issue 0042 for context".match(re)).toBeNull();
    expect("WORKBOOK-0042".match(re)).toBeNull();
  });

  describe("word-boundary collision cases", () => {
    it("matches ADR-NNNN embedded inside a longer hyphen-joined token", () => {
      const re = buildBareIdPattern();
      const matches = [..."MY-ADR-0017".matchAll(re)];
      expect(matches.length).toBe(1);
      expect(matches[0][0]).toBe("ADR-0017");
    });

    it("matches WORK-ITEM-NNNN even when followed by an extra hyphenated suffix", () => {
      const re = buildBareIdPattern();
      const matches = [..."WORK-ITEM-0042-suffix".matchAll(re)];
      expect(matches.length).toBe(1);
      expect(matches[0][0]).toBe("WORK-ITEM-0042");
    });

    it("matches a token inside a path-shaped string", () => {
      const re = buildBareIdPattern();
      const matches = [..."notes/WORK-ITEM-0042.md".matchAll(re)];
      expect(matches.length).toBe(1);
      expect(matches[0][0]).toBe("WORK-ITEM-0042");
    });

    it("does not match a token immediately followed by a word character", () => {
      const re = buildBareIdPattern();
      expect("WORK-ITEM-0042a".match(re)).toBeNull();
    });
  });
});

describe("splitByBareIds", () => {
  it("returns a single text segment when no matches are present", () => {
    const segs = splitByBareIds("plain value", buildBareIdPattern());
    expect(segs).toEqual([{ kind: "text", text: "plain value" }]);
  });

  it("returns a single match segment when the whole string is one token", () => {
    const segs = splitByBareIds("WORK-ITEM-0042", buildBareIdPattern());
    expect(segs).toEqual([
      {
        kind: "match",
        text: "WORK-ITEM-0042",
        prefix: "WORK-ITEM",
        id: "0042",
      },
    ]);
  });

  it("interleaves text and matches in source order", () => {
    const segs = splitByBareIds(
      "see WORK-ITEM-0041 for context",
      buildBareIdPattern(),
    );
    expect(segs).toEqual([
      { kind: "text", text: "see " },
      {
        kind: "match",
        text: "WORK-ITEM-0041",
        prefix: "WORK-ITEM",
        id: "0041",
      },
      { kind: "text", text: " for context" },
    ]);
  });

  it("handles consecutive matches with no separator text", () => {
    const segs = splitByBareIds(
      "WORK-ITEM-0001 WORK-ITEM-0002",
      buildBareIdPattern(),
    );
    expect(segs.filter((s) => s.kind === "match").length).toBe(2);
  });

  it("returns one empty text segment for empty input", () => {
    const segs = splitByBareIds("", buildBareIdPattern());
    expect(segs).toEqual([{ kind: "text", text: "" }]);
  });

  it("captures project-prefixed IDs when the pattern includes them", () => {
    const segs = splitByBareIds(
      "WORK-ITEM-PROJ-0099",
      buildBareIdPattern(keyed),
    );
    expect(segs).toEqual([
      {
        kind: "match",
        text: "WORK-ITEM-PROJ-0099",
        prefix: "WORK-ITEM",
        id: "PROJ-0099",
      },
    ]);
  });
});

interface ServedIdToken {
  pattern: string;
  trackerKeys: string;
  idToken: string;
  matching: string[];
  nonMatching: string[];
}

const servedTokens: ServedIdToken[] = JSON.parse(
  readFileSync(
    resolve(__dirname, "../../../server/tests/fixtures/id-tokens.json"),
    "utf8",
  ),
);

function servedToken(pattern: string, trackerKeys = "any"): string {
  const served = servedTokens.find(
    (token) => token.pattern === pattern && token.trackerKeys === trackerKeys,
  );
  if (!served) throw new Error(`no served token for ${pattern}`);
  return served.idToken;
}

describe.each(
  servedTokens,
)("the token the server serves for $pattern ($trackerKeys tracker keys)", ({
  idToken,
  matching,
  nonMatching,
}) => {
  it.each(matching)("links %s", (id) => {
    const found = [
      ...`see [[WORK-ITEM-${id}]]`.matchAll(buildWikiLinkPattern(idToken)),
    ];
    expect(found.map((m) => wikiLinkOf(m).id)).toEqual([id]);
  });

  it.each(matching)("finds %s bare", (id) => {
    const found = [...`WORK-ITEM-${id}`.matchAll(buildBareIdPattern(idToken))];
    expect(found.map((m) => wikiLinkOf(m).id)).toEqual([id]);
  });

  it.each(nonMatching)("does not link %s", (id) => {
    const found = [
      ...`[[WORK-ITEM-${id}]]`.matchAll(buildWikiLinkPattern(idToken)),
    ];
    expect(found).toEqual([]);
  });
});

describe("the server's ID token", () => {
  const underscored = servedToken("{key}_{number:04d}");

  it("links an ID in the configured pattern's own shape", () => {
    const re = buildWikiLinkPattern(underscored);
    const found = [..."see [[WORK-ITEM-PP_0042]]".matchAll(re)];
    expect(found.map((m) => wikiLinkOf(m).id)).toEqual(["PP_0042"]);
  });

  it("finds a bare ID in the configured pattern's own shape", () => {
    const re = buildBareIdPattern(underscored);
    const found = [..."WORK-ITEM-PP_0042".matchAll(re)];
    expect(found.map((m) => wikiLinkOf(m).id)).toEqual(["PP_0042"]);
  });

  it("links a tracker key", () => {
    const re = buildWikiLinkPattern(servedToken("{tracker}", "jira"));
    const found = [..."[[WORK-ITEM-MY_PROJ-7]]".matchAll(re)];
    expect(found.map((m) => wikiLinkOf(m).id)).toEqual(["MY_PROJ-7"]);
  });

  const trackerToken = servedToken("{tracker}", "jira");

  it("links an ADR beside tracker keys", () => {
    const re = buildWikiLinkPattern(trackerToken);
    const found = [..."see [[ADR-0017]]".matchAll(re)];
    expect(found.map(wikiLinkOf)).toEqual([{ prefix: "ADR", id: "0017" }]);
  });

  it("finds a bare ADR beside tracker keys", () => {
    const segs = splitByBareIds("ADR-0017", buildBareIdPattern(trackerToken));
    expect(segs).toEqual([
      { kind: "match", text: "ADR-0017", prefix: "ADR", id: "0017" },
    ]);
  });
});
