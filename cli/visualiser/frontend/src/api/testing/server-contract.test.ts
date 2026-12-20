import { describe, expect, it } from "vitest";
import type { SearchResult } from "../fetch";
import type {
  AssetInSet,
  DocType,
  DocTypeSet,
  DocumentInSet,
  LatestPreview,
  PageChecklistBlock,
  PageChecklistGroup,
  PageChecklistItem,
  PageCodeSpan,
  PageDetails,
  PageEmptyState,
  PageEntry,
  PageGroup,
  PageHeader,
  PageLink,
  PageLinkSpan,
  PageMark,
  PageMemberBody,
  PageMemberPresentation,
  PageNotice,
  PagePlainSpan,
  PageRejectedTier,
  PageReplacement,
  PageSection,
  PageSourceEntry,
  PageSourceMetadataPair,
  PageSourcesBlock,
  PageText,
  PageTieredSource,
  PageToken,
  PageUnreadLines,
  SetPageDocument,
  SetResponse,
  SetSummary,
  ViewLink,
} from "../types";
import {
  PAGE_BLOCK_KINDS,
  PAGE_NOTICE_TONES,
  PAGE_PIPS,
  PAGE_REVEALS,
  PAGE_SOURCE_TIER_KINDS,
  PAGE_SPAN_KINDS,
  PAGE_TOKEN_STYLES,
  PAGE_TONES,
} from "../types";
import contract from "./server-contract.json";

const setResponseKeys: Record<keyof SetResponse, true> = {
  set: true,
  root: true,
  members: true,
};
const setSummaryKeys: Record<keyof SetSummary, true> = {
  type: true,
  id: true,
  directory: true,
  presentation: true,
  views: true,
};
const viewLinkKeys: Record<keyof ViewLink, true> = {
  name: true,
  href: true,
};
const documentKeys: Record<keyof DocumentInSet, true> = {
  kind: true,
  setRelativePath: true,
  title: true,
  frontmatter: true,
  frontmatterState: true,
  mtimeMs: true,
  etag: true,
};
const assetKeys: Record<keyof AssetInSet, true> = {
  kind: true,
  setRelativePath: true,
  size: true,
  mtimeMs: true,
};
const docTypeKeys: Record<keyof DocType, true> = {
  key: true,
  label: true,
  dirPath: true,
  inLifecycle: true,
  inKanban: true,
  virtual: true,
  count: true,
  set: true,
};
const docTypeSetKeys: Record<keyof DocTypeSet, true> = {
  root: true,
  documentSlots: true,
  assetSlots: true,
  presentation: true,
  statusRamp: true,
};

const latestPreviewKeys: Record<keyof LatestPreview, true> = {
  title: true,
  slug: true,
  modifiedAt: true,
  status: true,
};
const searchResultKeys: Record<keyof SearchResult, true> = {
  docType: true,
  title: true,
  slug: true,
  documentId: true,
  workItemId: true,
  relPath: true,
  mtimeMs: true,
  setId: true,
  setRelativePath: true,
  status: true,
};

const setPageDocumentKeys: Record<keyof SetPageDocument, true> = {
  header: true,
  banner: true,
  defaultMember: true,
  sections: true,
  members: true,
};
const pageHeaderKeys: Record<keyof PageHeader, true> = {
  title: true,
  marks: true,
  meta: true,
};
const sectionKeys: Record<keyof PageSection, true> = {
  title: true,
  count: true,
  note: true,
  empty: true,
  groups: true,
  entries: true,
};
const emptyStateKeys: Record<keyof PageEmptyState, true> = {
  title: true,
  body: true,
};
const groupKeys: Record<keyof PageGroup, true> = {
  tag: true,
  heading: true,
  subheading: true,
  empty: true,
  entries: true,
};
const entryKeys: Record<keyof PageEntry, true> = {
  href: true,
  label: true,
  path: true,
  tag: true,
  tokens: true,
  marks: true,
  notes: true,
  details: true,
  reveal: true,
  children: true,
};
const tokenKeys: Record<keyof PageToken, true> = { style: true, text: true };
const detailsKeys: Record<keyof PageDetails, true> = {
  heading: true,
  items: true,
};
const memberPresentationKeys: Record<keyof PageMemberPresentation, true> = {
  path: true,
  title: true,
  marks: true,
  notes: true,
  body: true,
};
const memberBodyKeys: Record<keyof PageMemberBody, true> = {
  replacements: true,
  unreadable: true,
  etag: true,
};
const replacementKeys: Record<keyof PageReplacement, true> = {
  firstLine: true,
  lastLine: true,
  block: true,
};
const checklistBlockKeys: Record<keyof PageChecklistBlock, true> = {
  kind: true,
  summary: true,
  groups: true,
};
const checklistGroupKeys: Record<keyof PageChecklistGroup, true> = {
  heading: true,
  items: true,
};
const checklistItemKeys: Record<keyof PageChecklistItem, true> = {
  checked: true,
  tag: true,
  text: true,
  meta: true,
  chips: true,
};
const sourcesBlockKeys: Record<keyof PageSourcesBlock, true> = {
  kind: true,
  heading: true,
  entries: true,
  emptyState: true,
  unread: true,
  linkOpensInNewTab: true,
};
const sourceEntryKeys: Record<keyof PageSourceEntry, true> = {
  title: true,
  url: true,
  tier: true,
  venue: true,
  metadata: true,
};
const tieredSourceKeys: Record<keyof PageTieredSource, true> = {
  kind: true,
  base: true,
  retracted: true,
  withdrawn: true,
  also: true,
};
const rejectedTierKeys: Record<keyof PageRejectedTier, true> = {
  kind: true,
  label: true,
  text: true,
};
const sourceMetadataPairKeys: Record<keyof PageSourceMetadataPair, true> = {
  key: true,
  value: true,
};
const unreadLinesKeys: Record<keyof PageUnreadLines, true> = {
  summary: true,
  lines: true,
};
const markKeys: Record<keyof PageMark, true> = {
  tone: true,
  pip: true,
  text: true,
  detail: true,
  href: true,
};
const noticeKeys: Record<keyof PageNotice, true> = {
  tone: true,
  title: true,
  body: true,
  link: true,
};
const linkKeys: Record<keyof PageLink, true> = { href: true, text: true };
const plainSpanKeys: Record<keyof PagePlainSpan, true> = {
  kind: true,
  text: true,
};
const codeSpanKeys: Record<keyof PageCodeSpan, true> = {
  kind: true,
  text: true,
};
const linkSpanKeys: Record<keyof PageLinkSpan, true> = {
  kind: true,
  href: true,
  text: true,
};

const keysOf = (value: object) => Object.keys(value).sort();

/** The distinct key sets among `elements`, so one assertion pins both that
 *  an element was served and the keys it was served with. */
const keySets = (elements: object[]) =>
  [...new Set(elements.map((element) => keysOf(element).join(",")))].map(
    (keys) => keys.split(","),
  );

interface Served {
  headers: PageHeader[];
  sections: PageSection[];
  emptyStates: PageEmptyState[];
  groups: PageGroup[];
  entries: PageEntry[];
  tokens: PageToken[];
  details: PageDetails[];
  members: PageMemberPresentation[];
  bodies: PageMemberBody[];
  replacements: PageReplacement[];
  checklistBlocks: PageChecklistBlock[];
  checklistGroups: PageChecklistGroup[];
  checklistItems: PageChecklistItem[];
  sourcesBlocks: PageSourcesBlock[];
  sourceEntries: PageSourceEntry[];
  tieredSources: PageTieredSource[];
  rejectedTiers: PageRejectedTier[];
  sourceMetadataPairs: PageSourceMetadataPair[];
  unreadLines: PageUnreadLines[];
  marks: PageMark[];
  notices: PageNotice[];
  links: PageLink[];
  texts: PageText[];
}

const served = (documents: SetPageDocument[]): Served => {
  const found: Served = {
    headers: [],
    sections: [],
    emptyStates: [],
    groups: [],
    entries: [],
    tokens: [],
    details: [],
    members: [],
    bodies: [],
    replacements: [],
    checklistBlocks: [],
    checklistGroups: [],
    checklistItems: [],
    sourcesBlocks: [],
    sourceEntries: [],
    tieredSources: [],
    rejectedTiers: [],
    sourceMetadataPairs: [],
    unreadLines: [],
    marks: [],
    notices: [],
    links: [],
    texts: [],
  };
  const text = (value: PageText | null) => {
    if (value) found.texts.push(value);
  };
  const notice = (value: PageNotice | null) => {
    if (!value) return;
    found.notices.push(value);
    text(value.body);
    if (value.link) found.links.push(value.link);
  };
  const entry = (value: PageEntry) => {
    found.entries.push(value);
    text(value.label);
    found.tokens.push(...value.tokens);
    found.marks.push(...value.marks);
    value.notes.forEach(text);
    if (value.details) {
      found.details.push(value.details);
      value.details.items.forEach(text);
    }
    value.children.forEach(entry);
  };
  const checklist = (block: PageChecklistBlock) => {
    found.checklistBlocks.push(block);
    text(block.summary);
    for (const group of block.groups) {
      found.checklistGroups.push(group);
      for (const item of group.items) {
        found.checklistItems.push(item);
        text(item.text);
        item.meta.forEach(text);
        found.marks.push(...item.chips);
      }
    }
  };
  const tier = (value: PageSourceEntry["tier"]) => {
    if (value.kind === "tiered") {
      const tiered = value as PageTieredSource;
      found.tieredSources.push(tiered);
      found.marks.push(tiered.base, ...tiered.also);
      if (tiered.retracted) found.marks.push(tiered.retracted);
      if (tiered.withdrawn) found.marks.push(tiered.withdrawn);
    } else {
      found.rejectedTiers.push(value as PageRejectedTier);
    }
  };
  const sources = (block: PageSourcesBlock) => {
    found.sourcesBlocks.push(block);
    for (const entry of block.entries) {
      found.sourceEntries.push(entry);
      tier(entry.tier);
      found.sourceMetadataPairs.push(...entry.metadata);
    }
    if (block.unread) found.unreadLines.push(block.unread);
  };
  for (const document of documents) {
    found.headers.push(document.header);
    found.marks.push(...document.header.marks);
    text(document.header.meta);
    notice(document.banner);
    for (const section of document.sections) {
      found.sections.push(section);
      text(section.note);
      if (section.empty) {
        found.emptyStates.push(section.empty);
        text(section.empty.body);
      }
      for (const group of section.groups ?? []) {
        found.groups.push(group);
        text(group.empty);
        group.entries.forEach(entry);
      }
      (section.entries ?? []).forEach(entry);
    }
    for (const member of document.members) {
      found.members.push(member);
      found.marks.push(...member.marks);
      member.notes.forEach(text);
      found.bodies.push(member.body);
      notice(member.body.unreadable);
      for (const replacement of member.body.replacements) {
        found.replacements.push(replacement);
        const block = replacement.block;
        if (block.kind === "sources") sources(block as PageSourcesBlock);
        else checklist(block as PageChecklistBlock);
      }
    }
  }
  return found;
};

const spansOf = (texts: PageText[], kind: string) =>
  texts.flat().filter((span) => span.kind === kind);

const distinct = (values: unknown[]) => [...new Set(values)].sort();

describe("the server contract fixture", () => {
  it("serves sets in the frontend's set types", () => {
    for (const set of [contract.documentSet, contract.assetSet]) {
      expect(keysOf(set)).toEqual(keysOf(setResponseKeys));
      expect(keysOf(set.set)).toEqual(keysOf(setSummaryKeys));
      expect(keysOf(set.root)).toEqual(keysOf(documentKeys));
      expect(set.root.kind).toBe("document");
    }
    expect(contract.documentSet.members.map(keysOf)).toEqual([
      keysOf(documentKeys),
    ]);
    expect(contract.assetSet.members.map(keysOf)).toEqual([keysOf(assetKeys)]);
    expect(contract.assetSet.members.map((member) => member.kind)).toEqual([
      "asset",
    ]);
  });

  it("links a set to its views", () => {
    expect(contract.documentSet.set.views.map(keysOf)).toEqual([
      keysOf(viewLinkKeys),
    ]);
    expect(contract.assetSet.set.views).toEqual([]);
  });

  describe("serves set views in the frontend's set page document types", () => {
    const documents = [
      contract.topicPage,
      contract.untrustedTopicPage,
      contract.everyElement,
    ] as unknown as SetPageDocument[];
    const found = served(documents);

    it("serves each document whole", () => {
      expect(keySets(documents)).toEqual([keysOf(setPageDocumentKeys)]);
    });
    it("serves headers", () => {
      expect(keySets(found.headers)).toEqual([keysOf(pageHeaderKeys)]);
    });
    it("serves sections", () => {
      expect(keySets(found.sections)).toEqual([keysOf(sectionKeys)]);
    });
    it("serves empty states", () => {
      expect(keySets(found.emptyStates)).toEqual([keysOf(emptyStateKeys)]);
    });
    it("serves groups", () => {
      expect(keySets(found.groups)).toEqual([keysOf(groupKeys)]);
    });
    it("serves entries", () => {
      expect(keySets(found.entries)).toEqual([keysOf(entryKeys)]);
    });
    it("serves tokens", () => {
      expect(keySets(found.tokens)).toEqual([keysOf(tokenKeys)]);
    });
    it("serves details", () => {
      expect(keySets(found.details)).toEqual([keysOf(detailsKeys)]);
    });
    it("serves member presentations", () => {
      expect(keySets(found.members)).toEqual([keysOf(memberPresentationKeys)]);
    });
    it("serves member bodies", () => {
      expect(keySets(found.bodies)).toEqual([keysOf(memberBodyKeys)]);
    });
    it("serves replacements", () => {
      expect(keySets(found.replacements)).toEqual([keysOf(replacementKeys)]);
    });
    it("serves checklist blocks", () => {
      expect(keySets(found.checklistBlocks)).toEqual([
        keysOf(checklistBlockKeys),
      ]);
    });
    it("serves checklist groups", () => {
      expect(keySets(found.checklistGroups)).toEqual([
        keysOf(checklistGroupKeys),
      ]);
    });
    it("serves checklist items", () => {
      expect(keySets(found.checklistItems)).toEqual([
        keysOf(checklistItemKeys),
      ]);
    });
    it("serves sources blocks", () => {
      expect(keySets(found.sourcesBlocks)).toEqual([keysOf(sourcesBlockKeys)]);
    });
    it("serves source entries", () => {
      expect(keySets(found.sourceEntries)).toEqual([keysOf(sourceEntryKeys)]);
    });
    it("serves tiered sources", () => {
      expect(keySets(found.tieredSources)).toEqual([keysOf(tieredSourceKeys)]);
    });
    it("serves rejected tiers", () => {
      expect(keySets(found.rejectedTiers)).toEqual([keysOf(rejectedTierKeys)]);
    });
    it("serves source metadata pairs", () => {
      expect(keySets(found.sourceMetadataPairs)).toEqual([
        keysOf(sourceMetadataPairKeys),
      ]);
    });
    it("serves unread lines", () => {
      expect(keySets(found.unreadLines)).toEqual([keysOf(unreadLinesKeys)]);
    });
    it("serves sources blocks with and without their empty state", () => {
      expect(
        distinct(found.sourcesBlocks.map((block) => block.emptyState === null)),
      ).toEqual([false, true]);
    });
    it("serves marks", () => {
      expect(keySets(found.marks)).toEqual([keysOf(markKeys)]);
    });
    it("serves notices", () => {
      expect(keySets(found.notices)).toEqual([keysOf(noticeKeys)]);
    });
    it("serves links", () => {
      expect(keySets(found.links)).toEqual([keysOf(linkKeys)]);
    });
    it("serves plain spans", () => {
      expect(keySets(spansOf(found.texts, "plain"))).toEqual([
        keysOf(plainSpanKeys),
      ]);
    });
    it("serves code spans", () => {
      expect(keySets(spansOf(found.texts, "code"))).toEqual([
        keysOf(codeSpanKeys),
      ]);
    });
    it("serves link spans", () => {
      expect(keySets(spansOf(found.texts, "link"))).toEqual([
        keysOf(linkSpanKeys),
      ]);
    });
    it("no untrusted source serves a link other than http or https", () => {
      const untrusted = served([
        contract.untrustedTopicPage as unknown as SetPageDocument,
      ]).sourceEntries;
      expect(untrusted.map((entry) => [entry.title, entry.url])).toEqual([
        ["x", null],
        ["y", null],
      ]);
      const urls = found.sourceEntries.flatMap((entry) =>
        entry.url === null ? [] : [entry.url],
      );
      expect(urls).not.toHaveLength(0);
      for (const url of urls) expect(url).toMatch(/^https?:\/\//);
    });
    it("serves every known value of each open enumeration, and no other", () => {
      const pips = found.marks.flatMap((mark) => (mark.pip ? [mark.pip] : []));
      expect(distinct(found.marks.map((mark) => mark.tone))).toEqual(
        distinct([...PAGE_TONES]),
      );
      expect(distinct(pips)).toEqual(distinct([...PAGE_PIPS]));
      expect(distinct(found.notices.map((notice) => notice.tone))).toEqual(
        distinct([...PAGE_NOTICE_TONES]),
      );
      expect(distinct(found.tokens.map((token) => token.style))).toEqual(
        distinct([...PAGE_TOKEN_STYLES]),
      );
      expect(distinct(found.entries.map((entry) => entry.reveal))).toEqual(
        distinct([...PAGE_REVEALS]),
      );
      expect(distinct(found.texts.flat().map((span) => span.kind))).toEqual(
        distinct([...PAGE_SPAN_KINDS]),
      );
      expect(
        distinct(
          found.replacements.map((replacement) => replacement.block.kind),
        ),
      ).toEqual(distinct([...PAGE_BLOCK_KINDS]));
      expect(
        distinct(found.sourceEntries.map((entry) => entry.tier.kind)),
      ).toEqual(distinct([...PAGE_SOURCE_TIER_KINDS]));
    });
  });

  it("serves doc types in the frontend's doc type types", () => {
    const types = contract.types.types;
    expect([...new Set(types.flatMap(keysOf))].sort()).toEqual(
      keysOf(docTypeKeys),
    );
    const sets = types.flatMap((type) => (type.set ? [type.set] : []));
    expect(sets.length).toBeGreaterThan(0);
    for (const set of sets) {
      expect(keysOf(set)).toEqual(keysOf(docTypeSetKeys));
    }
  });

  it("serves each doc type's latest document in the frontend's latest preview type", () => {
    const latests = contract.libraryStructure.phases.flatMap((phase) =>
      phase.docTypes.flatMap((docType) =>
        docType.latest ? [docType.latest] : [],
      ),
    );
    expect(keySets(latests)).toEqual([keysOf(latestPreviewKeys)]);
  });

  it("serves search rows in the frontend's search result type", () => {
    expect(keySets(contract.search.results)).toEqual([
      keysOf(searchResultKeys),
    ]);
  });
});
