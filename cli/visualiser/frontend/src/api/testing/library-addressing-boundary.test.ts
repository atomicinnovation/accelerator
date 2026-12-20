import { describe, expect, it } from "vitest";
import {
  libraryAddressingViolations,
  SET_DOC_TYPE_NAMES,
  SET_PAGE_WORDING,
} from "./library-addressing-boundary";
import contract from "./server-contract.json";

const ADDRESS_MODULE = "../api/library-document-address.ts";
const OTHER_MODULE = "../components/Thing/Thing.tsx";

function violationsOf(path: string, source: string): string[] {
  return libraryAddressingViolations({ [path]: source });
}

describe("libraryAddressingViolations", () => {
  it.each([
    ["a route-template target", 'const to = "/library/$type/$documentId";'],
    [
      "an interpolated document target",
      // biome-ignore lint/suspicious/noTemplateCurlyInString: the source under test is itself a template literal
      "const href = `/library/${type}/${documentId}`;",
    ],
    ["a stem helper", "function filenameStemOf(p: string) { return p; }"],
    [
      "the legacy stem helper",
      "export function fileSlugFromRelPath(p: string) { return p; }",
    ],
    [
      "a slug compared with a route param",
      "entries.find((e) => e.slug === params.name);",
    ],
    [
      "a route param compared with a slug",
      "entries.find((e) => params.name === e.slug);",
    ],
    ["a URL-segment comparison", "entries.find((e) => e.id === documentId);"],
    [
      "a reversed URL-segment comparison",
      "entries.find((e) => documentId === e.id);",
    ],
  ])("reports %s outside the address module", (_, source) => {
    const violations = violationsOf(OTHER_MODULE, source);
    expect(violations).toHaveLength(1);
    expect(violations[0]).toContain(OTHER_MODULE);
  });

  it("allows other modules to compare slugs that are not route params", () => {
    expect(
      violationsOf(
        OTHER_MODULE,
        "clusters.find((c) => c.slug === entry.slug);",
      ),
    ).toEqual([]);
  });

  it("allows the address module to assemble targets and resolve segments", () => {
    expect(
      violationsOf(
        ADDRESS_MODULE,
        [
          'const to = "/library/$type/$documentId";',
          "function filenameStemOf(p: string) { return p; }",
          "entries.find((e) => e.slug === documentId);",
        ].join("\n"),
      ),
    ).toEqual([]);
  });

  it.each([
    "TopicResearch",
    "DesignInventories",
    "topic-research",
    "design-inventories",
  ])("reports the address module naming %s", (name) => {
    const violations = violationsOf(ADDRESS_MODULE, `const t = "${name}";`);
    expect(violations).toHaveLength(1);
    expect(violations[0]).toContain(name);
  });

  it("bans every doc type the server declares a set for", () => {
    const setTypeKeys = contract.types.types
      .filter((type) => type.set !== null)
      .map((type) => type.key);

    expect(setTypeKeys).not.toHaveLength(0);
    expect(SET_DOC_TYPE_NAMES).toEqual(expect.arrayContaining(setTypeKeys));
  });

  it("allows a type path built from one interpolated segment", () => {
    expect(
      // biome-ignore lint/suspicious/noTemplateCurlyInString: the source under test is itself a template literal
      violationsOf(OTHER_MODULE, "const to = `/library/${dt.id}/`;"),
    ).toEqual([]);
  });

  it("allows other modules to name set and inventory doc types", () => {
    expect(violationsOf(OTHER_MODULE, 'const t = "topic-research";')).toEqual(
      [],
    );
  });

  it.each([
    "/router.ts",
    "/LibraryDocView.tsx",
    "/LibraryDocLayout.tsx",
    "/LibraryLinkTo.tsx",
  ])("flags a set doc type named in any set-agnostic module (%s)", (filename) => {
    const path = `../somewhere${filename}`;
    for (const name of SET_DOC_TYPE_NAMES) {
      const violations = violationsOf(path, `const t = "${name}";`);
      expect(violations).toEqual([`${path} names the ${name} doc type`]);
    }
  });

  it("still allows the address module its route literals", () => {
    expect(
      violationsOf(
        "../api/library-document-address.ts",
        'const to = "/library/$type/$documentId/$";',
      ),
    ).toEqual([]);
  });

  it("treats a set-page module as set-agnostic without listing it by name", () => {
    expect(
      violationsOf(
        "../routes/library/set-page/Anything.tsx",
        'const t = "topic-research";',
      ),
    ).toEqual([
      "../routes/library/set-page/Anything.tsx names the topic-research doc type",
    ]);
  });

  it("treats an api module as set-agnostic without listing it by name", () => {
    expect(
      violationsOf("/src/api/use-anything.ts", 'const t = "topic-research";'),
    ).toEqual(["/src/api/use-anything.ts names the topic-research doc type"]);
  });

  it.each([
    "/src/api/types.ts",
    "/src/api/result-variant.ts",
  ])("lets the set-aware api module %s name set doc types", (path) => {
    expect(violationsOf(path, 'const t = "topic-research";')).toEqual([]);
  });
});

describe("set page wording in set-agnostic modules", () => {
  const SET_PAGE_MODULE = "../routes/library/set-page/SetHeader.tsx";

  it("derives the ban list from the contract's ramps and topic pages", () => {
    expect(SET_PAGE_WORDING.map((word) => word.text)).toEqual(
      expect.arrayContaining([
        "briefed",
        "outlined",
        "researching",
        "synthesised",
        "complete",
        "Unmatched findings",
      ]),
    );
  });

  it("reports a set-page module quoting a ramp status", () => {
    expect(violationsOf(SET_PAGE_MODULE, 'const s = "researching";')).toEqual([
      `${SET_PAGE_MODULE} writes the status 'researching' from the contract's declared statusRamp; set page text must come from the served document`,
    ]);
  });

  it.each([
    ["quoted", "const t = 'Unmatched findings';"],
    ["as JSX text", "<h2>Unmatched findings</h2>"],
    ["as JSX text with whitespace", "<h2>\n  Unmatched findings\n</h2>"],
    ["in a template literal", "const t = `Unmatched findings`;"],
  ])("reports a set-page module writing a topic page label %s", (_, source) => {
    expect(violationsOf(SET_PAGE_MODULE, source)).toEqual([
      `${SET_PAGE_MODULE} writes the label 'Unmatched findings' from the contract's untrustedTopicPage; set page text must come from the served document`,
    ]);
  });

  it("derives the ban list from the sources a topic page serves", () => {
    expect(SET_PAGE_WORDING.map((word) => word.text)).toEqual(
      expect.arrayContaining([
        "Sources",
        "No sources found.",
        "1 line in this section could not be read",
        "unrecognised tier",
        "tier-1",
        "authoritative primary",
        "retracted",
        "withdrawn",
        "also tier-2",
        "opens in a new tab",
      ]),
    );
  });

  it("derives the ban list from the checklist a topic page serves", () => {
    expect(SET_PAGE_WORDING.map((word) => word.text)).toEqual(
      expect.arrayContaining([
        "Round 1",
        "2 rounds · 2 outline items · 1 of 2 pairs researched",
      ]),
    );
  });

  it("reports a set-page module writing the sources empty state", () => {
    expect(violationsOf(SET_PAGE_MODULE, "<p>No sources found.</p>")).toEqual([
      `${SET_PAGE_MODULE} writes the label 'No sources found.' from the contract's topicPage; set page text must come from the served document`,
    ]);
  });

  it("allows a set-page module to dispatch on a source tier's kind", () => {
    expect(
      violationsOf(
        SET_PAGE_MODULE,
        'if (tier.kind === "tiered") {} else if (tier.kind === "rejected") {}',
      ),
    ).toEqual([]);
  });

  it("allows a set-page module that writes neither", () => {
    expect(
      violationsOf(
        SET_PAGE_MODULE,
        "<h2>{section.title}</h2>; const s = page.header.title;",
      ),
    ).toEqual([]);
  });

  it("allows a label as part of a longer string", () => {
    expect(
      violationsOf(SET_PAGE_MODULE, 'const t = "Unmatched findings here";'),
    ).toEqual([]);
  });

  it("lets the shared status lexicon colour a ramp status every type shares", () => {
    expect(
      violationsOf("../api/status-variant.ts", 'const GREEN = ["complete"];'),
    ).toEqual([]);
  });

  it("still reports the shared status lexicon writing another ramp status", () => {
    expect(
      violationsOf("../api/status-variant.ts", 'const s = "researching";'),
    ).toHaveLength(1);
  });

  it("does not let any other set-agnostic module write a shared ramp status", () => {
    expect(violationsOf(SET_PAGE_MODULE, 'const s = "complete";')).toHaveLength(
      1,
    );
  });

  it("allows other modules to write the labels", () => {
    expect(
      violationsOf("../components/Thing/Thing.tsx", 'const s = "researching";'),
    ).toEqual([]);
  });
});
