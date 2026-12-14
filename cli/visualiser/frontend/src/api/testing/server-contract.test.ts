import { describe, expect, it } from "vitest";
import type {
  AssetInSet,
  Checklist,
  ChecklistBlock,
  ChecklistGroup,
  ChecklistItem,
  CodeSpan,
  Details,
  DocType,
  DocTypeSet,
  DocumentInSet,
  EmptyState,
  Link,
  LinkSpan,
  Mark,
  MemberBody,
  MemberPresentation,
  Notice,
  PageEntry,
  PageGroup,
  PageHeader,
  PageSection,
  PageText,
  PlainSpan,
  Replacement,
  SetPageDocument,
  SetResponse,
  SetSummary,
  Token,
  ViewLink,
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
const emptyStateKeys: Record<keyof EmptyState, true> = {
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
const tokenKeys: Record<keyof Token, true> = { style: true, text: true };
const detailsKeys: Record<keyof Details, true> = { heading: true, items: true };
const memberPresentationKeys: Record<keyof MemberPresentation, true> = {
  path: true,
  title: true,
  marks: true,
  notes: true,
  body: true,
};
const memberBodyKeys: Record<keyof MemberBody, true> = {
  replacements: true,
  unreadable: true,
};
const replacementKeys: Record<keyof Replacement, true> = {
  firstLine: true,
  lastLine: true,
  block: true,
};
const checklistBlockKeys: Record<keyof ChecklistBlock, true> = {
  checklist: true,
};
const checklistKeys: Record<keyof Checklist, true> = {
  summary: true,
  groups: true,
};
const checklistGroupKeys: Record<keyof ChecklistGroup, true> = {
  heading: true,
  items: true,
};
const checklistItemKeys: Record<keyof ChecklistItem, true> = {
  checked: true,
  tag: true,
  text: true,
  meta: true,
  chips: true,
};
const markKeys: Record<keyof Mark, true> = {
  tone: true,
  pip: true,
  text: true,
  detail: true,
  href: true,
};
const noticeKeys: Record<keyof Notice, true> = {
  tone: true,
  title: true,
  body: true,
  link: true,
};
const linkKeys: Record<keyof Link, true> = { href: true, text: true };
const plainSpanKeys: Record<keyof PlainSpan, true> = { plain: true };
const codeSpanKeys: Record<keyof CodeSpan, true> = { code: true };
const linkSpanKeys: Record<keyof LinkSpan, true> = { link: true };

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
  emptyStates: EmptyState[];
  groups: PageGroup[];
  entries: PageEntry[];
  tokens: Token[];
  details: Details[];
  members: MemberPresentation[];
  bodies: MemberBody[];
  replacements: Replacement[];
  checklistBlocks: ChecklistBlock[];
  checklists: Checklist[];
  checklistGroups: ChecklistGroup[];
  checklistItems: ChecklistItem[];
  marks: Mark[];
  notices: Notice[];
  links: Link[];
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
    checklists: [],
    checklistGroups: [],
    checklistItems: [],
    marks: [],
    notices: [],
    links: [],
    texts: [],
  };
  const text = (value: PageText | null) => {
    if (value) found.texts.push(value);
  };
  const notice = (value: Notice | null) => {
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
        const block = replacement.block as ChecklistBlock;
        found.checklistBlocks.push(block);
        found.checklists.push(block.checklist);
        text(block.checklist.summary);
        for (const group of block.checklist.groups) {
          found.checklistGroups.push(group);
          for (const item of group.items) {
            found.checklistItems.push(item);
            text(item.text);
            item.meta.forEach(text);
            found.marks.push(...item.chips);
          }
        }
      }
    }
  }
  return found;
};

const spansOf = (texts: PageText[], kind: string) =>
  texts.flat().filter((span) => kind in span);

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
    it("serves checklists", () => {
      expect(keySets(found.checklists)).toEqual([keysOf(checklistKeys)]);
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
});
