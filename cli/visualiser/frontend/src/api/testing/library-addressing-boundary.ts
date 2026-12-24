import type {
  PAGE_BLOCK_KINDS,
  PageBlock,
  PageChecklistBlock,
  PageEntry,
  PageMark,
  PageRejectedTier,
  PageSourcesBlock,
  PageSourceTier,
  PageText,
  PageTieredSource,
  SetPageDocument,
} from "../types";
import contract from "./server-contract.json";

const ADDRESS_MODULE_FILENAME = "/library-document-address.ts";

interface BoundaryRule {
  breach: string;
  isBrokenBy: (source: string) => boolean;
}

function containsAny(...needles: string[]): (source: string) => boolean {
  return (source) => needles.some((needle) => source.includes(needle));
}

const RULES_FOR_EVERY_OTHER_MODULE: BoundaryRule[] = [
  {
    breach: "assembles a /library/<type>/<document> target",
    isBrokenBy: (source) =>
      source.includes("/library/$type/$") ||
      /`\/library\/\$\{[^}]*\}\/\$\{/.test(source),
  },
  {
    breach: "defines a filename-stem helper",
    isBrokenBy: (source) =>
      /\b(?:function|const|let|var)\s+(?:filenameStemOf|fileSlugFromRelPath)\b/.test(
        source,
      ),
  },
  {
    breach: "compares a URL segment against an entry",
    isBrokenBy: (source) =>
      containsAny("=== documentId", "documentId ===")(source) ||
      /\.slug\s*===\s*params\.|\bparams\.\w+\s*===\s*\w+\.slug\b/.test(source),
  },
];

const SET_DOC_TYPE_KEYS = contract.types.types
  .filter((type) => type.set !== null)
  .map((type) => type.key);

function pascalCaseOf(docTypeKey: string): string {
  return docTypeKey
    .split("-")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join("");
}

export const SET_DOC_TYPE_NAMES = SET_DOC_TYPE_KEYS.flatMap((key) => [
  pascalCaseOf(key),
  key,
]);

export const SET_AGNOSTIC_MODULE_FILENAMES = [
  "/router.ts",
  "/LibraryDocView.tsx",
  "/LibraryDocLayout.tsx",
  "/LibraryLinkTo.tsx",
];

const SET_AGNOSTIC_DIRECTORIES = ["/api/", "/routes/library/set-page/"];

const SET_AWARE_API_MODULE_FILENAMES = [
  "/api/types.ts",
  "/api/result-variant.ts",
];

const RULES_AGAINST_NAMING_A_SET_DOC_TYPE: BoundaryRule[] =
  SET_DOC_TYPE_NAMES.map((name) => ({
    breach: `names the ${name} doc type`,
    isBrokenBy: containsAny(name),
  }));

const TOPIC_PAGES = ["topicPage", "untrustedTopicPage"] as const;

interface SetPageWord {
  text: string;
  source: "statusRamp" | (typeof TOPIC_PAGES)[number];
}

const DECLARED_RAMP_STATUSES: SetPageWord[] = contract.types.types.flatMap(
  (type) =>
    (type.set?.statusRamp ?? []).map((status) => ({
      text: status,
      source: "statusRamp" as const,
    })),
);

function marksOf(marks: PageMark[]): string[] {
  return marks.map((mark) => mark.text);
}

function entryLabelsOf(entry: PageEntry): string[] {
  const noteTitle = entry.href === null ? plainTextOf(entry.label) : [];
  return [
    ...noteTitle,
    ...marksOf(entry.marks),
    ...entry.children.flatMap(entryLabelsOf),
  ];
}

function sourceTierLabelsOf(tier: PageSourceTier): string[] {
  if (tier.kind !== "tiered") return [(tier as PageRejectedTier).label];
  const tiered = tier as PageTieredSource;
  return [tiered.base, tiered.retracted, tiered.withdrawn, ...tiered.also]
    .filter((mark): mark is PageMark => mark !== null)
    .flatMap((mark) => [mark.text, ...(mark.detail ? [mark.detail] : [])]);
}

function sourcesLabelsOf(block: PageSourcesBlock): string[] {
  return [
    block.heading,
    block.linkOpensInNewTab,
    ...(block.emptyState ? [block.emptyState] : []),
    ...(block.unread ? [block.unread.summary] : []),
    ...block.entries.flatMap((entry) => sourceTierLabelsOf(entry.tier)),
  ];
}

function plainTextOf(text: PageText | null): string[] {
  return (text ?? []).flatMap((span) =>
    span.kind === "plain" && typeof span.text === "string" ? [span.text] : [],
  );
}

function checklistLabelsOf(block: PageChecklistBlock): string[] {
  return [
    ...plainTextOf(block.summary),
    ...block.groups.flatMap((group) => [
      ...(group.heading ? [group.heading] : []),
      ...group.items.flatMap((item) => marksOf(item.chips)),
    ]),
  ];
}

type PageBlockKind = (typeof PAGE_BLOCK_KINDS)[number];

function blockLabelsOf(block: PageBlock): string[] {
  const kind = block.kind as PageBlockKind;
  switch (kind) {
    case "checklist":
      return checklistLabelsOf(block as PageChecklistBlock);
    case "sources":
      return sourcesLabelsOf(block as PageSourcesBlock);
    default:
      return unguarded(kind);
  }
}

function unguarded(kind: never): never {
  throw new Error(
    `the set page wording guard reads no labels from a '${kind}' block`,
  );
}

function labelsOf(page: SetPageDocument): string[] {
  const notices = [
    page.banner,
    ...page.members.map((member) => member.body.unreadable),
  ];
  const blocks = page.members.flatMap((member) =>
    member.body.replacements.flatMap((replacement) =>
      blockLabelsOf(replacement.block),
    ),
  );
  return [
    ...marksOf(page.header.marks),
    ...notices.flatMap((notice) => (notice?.title ? [notice.title] : [])),
    ...page.sections.flatMap((section) => [
      section.title,
      ...(section.empty ? [section.empty.title] : []),
      ...(section.groups ?? []).flatMap((group) => [
        group.heading,
        ...group.entries.flatMap(entryLabelsOf),
      ]),
      ...(section.entries ?? []).flatMap(entryLabelsOf),
    ]),
    ...page.members.flatMap((member) => marksOf(member.marks)),
    ...blocks,
  ];
}

const TOPIC_PAGE_LABELS: SetPageWord[] = TOPIC_PAGES.flatMap((source) =>
  labelsOf(contract[source] as SetPageDocument).map((text) => ({
    text,
    source,
  })),
);

export const SET_PAGE_WORDING: SetPageWord[] = [
  ...DECLARED_RAMP_STATUSES,
  ...TOPIC_PAGE_LABELS,
].filter(
  (word, index, words) =>
    words.findIndex((other) => other.text === word.text) === index,
);

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function writes(text: string): (source: string) => boolean {
  const escaped = escapeRegExp(text);
  const quoted = new RegExp(`(["'\`])${escaped}\\1`);
  const jsxText = new RegExp(`>\\s*${escaped}\\s*<`);
  return (source) => quoted.test(source) || jsxText.test(source);
}

function breachOf(word: SetPageWord): string {
  const written =
    word.source === "statusRamp"
      ? `the status '${word.text}' from the contract's declared statusRamp`
      : `the label '${word.text}' from the contract's ${word.source}`;
  return `writes ${written}; set page text must come from the served document`;
}

const SHARED_STATUS_LEXICON_MODULE = "/status-variant.ts";
const STATUSES_EVERY_TYPE_SHARES = ["complete"];

function isSharedLexiconWriting(path: string, word: SetPageWord): boolean {
  return (
    path.endsWith(SHARED_STATUS_LEXICON_MODULE) &&
    word.source === "statusRamp" &&
    STATUSES_EVERY_TYPE_SHARES.includes(word.text)
  );
}

function rulesAgainstWritingSetPageWording(path: string): BoundaryRule[] {
  return SET_PAGE_WORDING.filter(
    (word) => !isSharedLexiconWriting(path, word),
  ).map((word) => ({
    breach: breachOf(word),
    isBrokenBy: writes(word.text),
  }));
}

function rulesForASetAgnosticModule(path: string): BoundaryRule[] {
  return [
    ...RULES_FOR_EVERY_OTHER_MODULE,
    ...RULES_AGAINST_NAMING_A_SET_DOC_TYPE,
    ...rulesAgainstWritingSetPageWording(path),
  ];
}

export function isLibraryDocumentAddressModule(path: string): boolean {
  return path.endsWith(ADDRESS_MODULE_FILENAME);
}

function isSetAwareApiModule(path: string): boolean {
  return SET_AWARE_API_MODULE_FILENAMES.some((filename) =>
    path.endsWith(filename),
  );
}

export function isSetAgnosticModule(path: string): boolean {
  if (isSetAwareApiModule(path)) return false;
  return (
    SET_AGNOSTIC_DIRECTORIES.some((directory) => path.includes(directory)) ||
    SET_AGNOSTIC_MODULE_FILENAMES.some((filename) => path.endsWith(filename))
  );
}

function rulesFor(path: string): BoundaryRule[] {
  if (isLibraryDocumentAddressModule(path)) {
    return RULES_AGAINST_NAMING_A_SET_DOC_TYPE;
  }
  if (isSetAgnosticModule(path)) return rulesForASetAgnosticModule(path);
  return RULES_FOR_EVERY_OTHER_MODULE;
}

export function libraryAddressingViolations(
  sources: Record<string, string>,
): string[] {
  return Object.entries(sources).flatMap(([path, source]) => {
    const rules = rulesFor(path);
    return rules
      .filter((rule) => rule.isBrokenBy(source))
      .map((rule) => `${path} ${rule.breach}`);
  });
}
