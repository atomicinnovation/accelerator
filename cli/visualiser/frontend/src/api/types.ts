// All fields use camelCase to match the server's
// `#[serde(rename_all = "camelCase")]` output.

export type DocTypeKey =
  | "decisions"
  | "work-items"
  | "plans"
  | "codebase-research"
  | "plan-reviews"
  | "pr-reviews"
  | "work-item-reviews"
  | "validations"
  | "notes"
  | "pr-descriptions"
  | "design-gaps"
  | "design-inventories"
  | "topic-research"
  | "root-cause-analyses"
  | "templates";

/** Single source of truth for the DocTypeKey union at runtime. Drives both
 *  the `isDocTypeKey` type guard and the router's `parseParams` validators,
 *  so URL params are narrowed at the routing boundary rather than inside
 *  each view component. */
export const DOC_TYPE_KEYS: readonly DocTypeKey[] = [
  "decisions",
  "work-items",
  "plans",
  "codebase-research",
  "plan-reviews",
  "pr-reviews",
  "work-item-reviews",
  "validations",
  "notes",
  "pr-descriptions",
  "design-gaps",
  "design-inventories",
  "topic-research",
  "root-cause-analyses",
  "templates",
] as const;

/** Type guard: narrows a string to `DocTypeKey` when valid. */
export function isDocTypeKey(s: string): s is DocTypeKey {
  return (DOC_TYPE_KEYS as readonly string[]).includes(s);
}

/** Doc-type keys that are virtual (not backed by on-disk documents). Static
 *  mirror of the server's `virtual: true` flag on `DocType`. Keep in lock-step
 *  with the server-side `DocType.virtual` flag (see `RootLayout.tsx` useQuery).
 *  Used by `Glyph` to filter `DocTypeKey` down to the renderable subset. */
export const VIRTUAL_DOC_TYPE_KEYS = [
  "templates",
] as const satisfies readonly DocTypeKey[];

/** The virtual `DocTypeKey` literal union — `'templates'` today, broadening
 *  automatically if `VIRTUAL_DOC_TYPE_KEYS` grows. */
export type VirtualDocTypeKey = (typeof VIRTUAL_DOC_TYPE_KEYS)[number];

/** Type guard: true for doc types backed by on-disk documents (i.e. not
 *  virtual). Narrows away the virtual keys so callers can rely on a real
 *  per-doc colour palette and fixture existing. */
export function isPhysicalDocTypeKey(
  key: DocTypeKey,
): key is Exclude<DocTypeKey, VirtualDocTypeKey> {
  return !(VIRTUAL_DOC_TYPE_KEYS as readonly DocTypeKey[]).includes(key);
}

/** Static, human-friendly labels for each `DocTypeKey`. Mirrors the
 *  server-emitted `DocType.label` field; used in dev-only routes (e.g.
 *  the `/dev` reference page) and tests where a runtime `useQuery` is undesirable. */
export const DOC_TYPE_LABELS: Readonly<Record<DocTypeKey, string>> = {
  decisions: "Decisions",
  "work-items": "Work items",
  plans: "Plans",
  "codebase-research": "Codebase research",
  "plan-reviews": "Plan reviews",
  "pr-reviews": "PR reviews",
  "work-item-reviews": "Work item reviews",
  validations: "Validations",
  notes: "Notes",
  "pr-descriptions": "PR descriptions",
  "design-gaps": "Design gaps",
  "design-inventories": "Design inventories",
  "topic-research": "Topic research",
  "root-cause-analyses": "Root cause analyses",
  templates: "Templates",
};

/** Singular human-friendly label for each `DocTypeKey` — for surfaces that
 *  name a single document (search-result and related-artifact rows) rather
 *  than a collection. `codebase-research` is a mass noun (no singular/plural
 *  split). */
export const DOC_TYPE_LABELS_SINGULAR: Readonly<Record<DocTypeKey, string>> = {
  decisions: "Decision",
  "work-items": "Work item",
  plans: "Plan",
  "codebase-research": "Codebase research",
  "plan-reviews": "Plan review",
  "pr-reviews": "PR review",
  "work-item-reviews": "Work item review",
  validations: "Validation",
  notes: "Note",
  "pr-descriptions": "PR description",
  "design-gaps": "Design gap",
  "design-inventories": "Design inventory",
  "topic-research": "Topic research",
  "root-cause-analyses": "Root cause analysis",
  templates: "Template",
};

export interface DocType {
  key: DocTypeKey;
  label: string;
  dirPath: string | null;
  inLifecycle: boolean;
  inKanban: boolean;
  // Required: the server always emits this field (see Step 1b). Templates
  // and any future virtual/derived types set `virtual: true`; real
  // document types set `virtual: false`. Sidebar partitions on this flag.
  virtual: boolean;
  count?: number;
  set: DocTypeSet | null;
}

/** A set type's shape: its root file and its member slots, as patterns
 *  relative to the set directory, and how a set is presented. */
export interface DocTypeSet {
  root: string;
  documentSlots: string[];
  assetSlots: string[];
  presentation: "set-page" | "entry-point";
  statusRamp: string[] | null;
}

export interface IndexEntry {
  type: DocTypeKey;
  path: string;
  relPath: string;
  slug: string | null;
  /** What the library's URLs call this document, which no other document of
   *  its type is called. Not always the file's frontmatter `id`, which can be
   *  missing or shared. */
  documentId: string;
  /** The `id` in the document's own frontmatter; null when it has none. */
  frontmatterId: string | null;
  /** The work item's `id`, normalised under the configured scheme; null for
   *  other types, an `id` the scheme does not admit, or any item while the
   *  corpus cannot be trusted. */
  workItemId: string | null;
  /** The key `workItemId` holds under the configured scheme, which the
   *  project facet filters on; null when it holds none, or while the corpus
   *  cannot be trusted. Older servers omitting the field are normalised to
   *  null at the API client boundary. */
  workItemKey: string | null;
  /** A work item whose `id` is a draft's, which no tracker has confirmed.
   *  Older servers omitting the field are normalised to `false` at the API
   *  client boundary. */
  draft: boolean;
  title: string;
  frontmatter: Record<string, unknown>;
  frontmatterState: "parsed" | "absent" | "malformed";
  workItemRefs: string[];
  mtimeMs: number;
  size: number;
  etag: string;
  bodyPreview: string;
  /** Cluster-level Completeness back-filled by the server. `null` for orphan
   *  entries (no cluster slug) — kanban cards switch to orphan rendering on
   *  this signal. Older servers that omit the field are normalised to `null`
   *  at the API client boundary. */
  completeness: Completeness | null;
  /** Total related-artifact count from `count_from_resolution`. Equals the
   *  sum of the three array lengths returned by `/api/related/{path}` for
   *  the same entry, by construction. `0` when the entry has no
   *  cross-links. Older servers omitting the field are normalised to `0`
   *  at the API client boundary. */
  linkedCount: number;
  /** Composite cluster key — the canonical work-item id this entry's
   *  typed-linkage chain resolves to (e.g. `"0040"` or `"PROJ-0040"`).
   *  `null` for entries that fall back to slug-bucket clustering or to
   *  per-path orphan buckets. */
  clusterKey: string | null;
  /** Both null outside a set. Older servers omit both, and the API client
   *  normalises them to null. */
  setId: string | null;
  setRelativePath: string | null;
}

export interface DocsListResponse {
  docs: IndexEntry[];
}

export interface SetResponse {
  set: SetSummary;
  root: DocumentInSet;
  members: SetMember[];
}

export interface SetSummary {
  type: DocTypeKey;
  id: string;
  directory: string;
  presentation: DocTypeSet["presentation"];
  /** Ordered by `name`; `[]` for a set type with no view. A set type
   *  presents at most one view, which the set page renders. */
  views: ViewLink[];
}

/** `href` is an API path carrying the `setId` percent-encoded as one
 *  segment, unlike a set page document's set-relative paths. */
export interface ViewLink {
  name: string;
  href: string;
}

export type SetMember = DocumentInSet | AssetInSet;

/** A set view, served at `GET /api/sets/{type}/{setId}/views/{name}`: the
 *  set page's layout and presentation as data, which the set's owning
 *  context presents. Every key is present and an absent value is `null`.
 *  Each enumerated value is open, so a renderer must fall back on one it
 *  does not know, and every `href` and `path` is set-relative. */
export interface SetPageDocument {
  header: PageHeader;
  banner: PageNotice | null;
  defaultMember: string | null;
  sections: PageSection[];
  members: PageMemberPresentation[];
}

export interface PageHeader {
  title: string;
  marks: PageMark[];
  meta: PageText | null;
}

/** Holds either `groups` or `entries`; the other is `null`. */
export interface PageSection {
  title: string;
  count: number | null;
  note: PageText | null;
  empty: PageEmptyState | null;
  groups: PageGroup[] | null;
  entries: PageEntry[] | null;
}

export interface PageEmptyState {
  title: string;
  body: PageText;
}

export interface PageGroup {
  tag: string | null;
  heading: string;
  subheading: string | null;
  empty: PageText | null;
  entries: PageEntry[];
}

/** A link to a member when `href` holds its path, and a note in its place
 *  when `href` is `null`. */
export interface PageEntry {
  href: string | null;
  label: PageText | null;
  path: string | null;
  tag: string | null;
  tokens: PageToken[];
  marks: PageMark[];
  notes: PageText[];
  details: PageDetails | null;
  reveal: PageReveal;
  children: PageEntry[];
}

export const PAGE_REVEALS = ["while-open", "always"] as const;
export type PageReveal = (typeof PAGE_REVEALS)[number] | (string & {});

export interface PageToken {
  style: PageTokenStyle;
  text: string;
}

export const PAGE_TOKEN_STYLES = ["emphasis", "muted", "mono"] as const;
export type PageTokenStyle = (typeof PAGE_TOKEN_STYLES)[number] | (string & {});

export interface PageDetails {
  heading: string;
  items: PageText[];
}

export interface PageMemberPresentation {
  path: string;
  title: string | null;
  marks: PageMark[];
  notes: PageText[];
  body: PageMemberBody;
}

/** `etag` is the `/api/docs` etag, unquoted, of the body the replacements
 *  count lines in, or `null` when the view read none; a renderer whose
 *  fetched body has another etag shows it without the replacements. */
export interface PageMemberBody {
  replacements: PageReplacement[];
  unreadable: PageNotice | null;
  etag: string | null;
}

/** Lines counted from 1 in the file `/api/docs` serves, frontmatter
 *  included, from `firstLine` to `lastLine` inclusive. */
export interface PageReplacement {
  firstLine: number;
  lastLine: number;
  block: PageBlock;
}

export const PAGE_BLOCK_KINDS = ["checklist", "sources"] as const;
export type PageBlock =
  | PageChecklistBlock
  | PageSourcesBlock
  | ({ kind: string } & Record<string, unknown>);

export interface PageChecklistBlock {
  kind: "checklist";
  summary: PageText | null;
  groups: PageChecklistGroup[];
}

export interface PageChecklistGroup {
  heading: string | null;
  items: PageChecklistItem[];
}

export interface PageChecklistItem {
  checked: boolean;
  tag: string | null;
  text: PageText;
  meta: PageText[];
  chips: PageMark[];
}

/** `emptyState` and `unread` are `null` when they are not shown. */
export interface PageSourcesBlock {
  kind: "sources";
  heading: string;
  entries: PageSourceEntry[];
  emptyState: string | null;
  unread: PageUnreadLines | null;
  linkOpensInNewTab: string;
}

/** `url` is an `http` or `https` address, or `null` when the source was
 *  written with any other. */
export interface PageSourceEntry {
  title: string;
  url: string | null;
  tier: PageSourceTier;
  venue: string | null;
  metadata: PageSourceMetadataPair[];
}

const WEB_ADDRESS = /^https?:\/\//i;

export function isWebAddress(url: string): boolean {
  return WEB_ADDRESS.test(url);
}

export const PAGE_SOURCE_TIER_KINDS = ["tiered", "rejected"] as const;
export type PageSourceTier =
  | PageTieredSource
  | PageRejectedTier
  | ({ kind: string } & Record<string, unknown>);

export interface PageTieredSource {
  kind: "tiered";
  base: PageMark;
  retracted: PageMark | null;
  withdrawn: PageMark | null;
  also: PageMark[];
}

export interface PageRejectedTier {
  kind: "rejected";
  label: string;
  text: string;
}

export interface PageSourceMetadataPair {
  key: string;
  value: string;
}

/** Lines exactly as written, never rendered as markdown. */
export interface PageUnreadLines {
  summary: string;
  lines: string[];
}

export interface PageMark {
  tone: PageTone;
  pip: PagePip | null;
  text: string;
  detail: string | null;
  href: string | null;
}

export const PAGE_TONES = [
  "neutral",
  "quiet",
  "strong",
  "accent",
  "green",
  "amber",
  "red",
  "stage-1",
  "stage-2",
  "stage-3",
  "stage-4",
  "stage-5",
] as const;
export type PageTone = (typeof PAGE_TONES)[number] | (string & {});

export const PAGE_PIPS = ["filled", "hollow", "faded"] as const;
export type PagePip = (typeof PAGE_PIPS)[number] | (string & {});

export interface PageNotice {
  tone: PageNoticeTone;
  title: string | null;
  body: PageText;
  link: PageLink | null;
}

export const PAGE_NOTICE_TONES = ["neutral", "warn", "error"] as const;
export type PageNoticeTone = (typeof PAGE_NOTICE_TONES)[number] | (string & {});

export type PageText = PageSpan[];

export const PAGE_SPAN_KINDS = ["plain", "code", "link"] as const;
export type PageSpan =
  | PagePlainSpan
  | PageCodeSpan
  | PageLinkSpan
  | ({ kind: string } & Record<string, unknown>);

export interface PagePlainSpan {
  kind: "plain";
  text: string;
}

export interface PageCodeSpan {
  kind: "code";
  text: string;
}

export interface PageLinkSpan extends PageLink {
  kind: "link";
}

export interface PageLink {
  href: string;
  text: string;
}

/** `setRelativePath` is never percent-encoded; a consumer building a
 *  `/api/docs` URL from it encodes each segment. */
export interface DocumentInSet {
  kind: "document";
  setRelativePath: string;
  title: string;
  frontmatter: Record<string, unknown>;
  frontmatterState: IndexEntry["frontmatterState"];
  mtimeMs: number;
  etag: string;
}

export interface AssetInSet {
  kind: "asset";
  setRelativePath: string;
  size: number;
  mtimeMs: number;
}

export type TemplateTierSource =
  | "config-override"
  | "user-override"
  | "plugin-default";

export interface TemplateTier {
  source: TemplateTierSource;
  path: string;
  present: boolean;
  active: boolean;
  content?: string;
  etag?: string;
  /** Project-root-relative path of the config file (e.g.
   *  `.accelerator/config.md` or `.accelerator/config.local.md`) in which
   *  the config-override for this template is declared. Only meaningful
   *  for the `config-override` tier; absent for the user-override /
   *  plugin-default tiers and for config-override tiers whose source
   *  file is unknown to the launcher. */
  configSource?: string;
}

export interface TemplateSummary {
  name: string;
  tiers: TemplateTier[];
  activeTier: TemplateTierSource;
}

export interface TemplateSummaryListResponse {
  templates: TemplateSummary[];
}

export interface TemplateDetail {
  name: string;
  tiers: TemplateTier[];
  activeTier: TemplateTierSource;
  sha256?: string;
}

export type ActionKind = "created" | "edited" | "deleted";

export interface SseDocChangedEvent {
  type: "doc-changed";
  action: ActionKind;
  docType: DocTypeKey;
  path: string;
  etag?: string;
  timestamp: string;
}

export interface ActivityEvent {
  action: ActionKind;
  docType: DocTypeKey;
  path: string;
  timestamp: string;
  /** What the library's URLs call the document now at `path`; null when none
   *  is there. */
  documentId: string | null;
}

export interface SseDocInvalidEvent {
  type: "doc-invalid";
  docType: DocTypeKey;
  path: string;
}

export interface SseTemplateChangedEvent {
  type: "template-changed";
  template: string;
  sha256?: string;
  timestamp: string;
}

/** The server dropped events this client had not yet received. */
export interface SseResyncEvent {
  type: "resync";
}

export type SseEvent =
  | SseDocChangedEvent
  | SseDocInvalidEvent
  | SseTemplateChangedEvent
  | SseResyncEvent;

export interface Completeness {
  hasWorkItem: boolean;
  hasResearch: boolean;
  hasPlan: boolean;
  hasPlanReview: boolean;
  hasValidation: boolean;
  hasPrDescription: boolean;
  hasPrReview: boolean;
  /** `decisions` still clusters and is pushed into `present` server-side, but
   *  is intentionally NOT a lifecycle pipeline stage: it is absent from
   *  LIFECYCLE_PIPELINE_STEPS, so it never renders as a pipeline tile/dot and is
   *  excluded from the workflow stage count. The flag is retained so decisions
   *  surface in related-artifacts and the wire shape / fixtures stay stable. */
  hasDecision: boolean;
  hasNotes: boolean;
  hasDesignInventory: boolean;
  hasDesignGap: boolean;
  /** Kebab-case `DocTypeKey` strings for every stage whose corresponding
   *  `has*` flag is true, in canonical order (workflow then long-tail).
   *  See `LIFECYCLE_PIPELINE_STEPS` for the canonical ordering. */
  present: string[];
}

export interface LifecycleCluster {
  slug: string;
  title: string;
  entries: IndexEntry[];
  completeness: Completeness;
  lastChangedMs: number;
  /** Canonical cluster identity — the resolved work-item id when present,
   *  else `null` for slug-fallback / orphan-by-design clusters. */
  clusterKey: string | null;
}

export interface LifecycleListResponse {
  clusters: LifecycleCluster[];
}

export interface RelatedArtifactsResponse {
  inferredCluster: IndexEntry[];
  declaredOutbound: IndexEntry[];
  declaredInbound: IndexEntry[];
}

type PipelineStepKey =
  | "hasWorkItem"
  | "hasResearch"
  | "hasPlan"
  | "hasPlanReview"
  | "hasValidation"
  | "hasPrDescription"
  | "hasPrReview"
  | "hasNotes"
  | "hasDesignInventory"
  | "hasDesignGap";

export const LIFECYCLE_PIPELINE_STEPS: ReadonlyArray<{
  key: PipelineStepKey;
  docType: DocTypeKey;
  label: string;
  placeholder: string;
  longTail?: boolean;
}> = [
  {
    key: "hasWorkItem",
    docType: "work-items",
    label: "Work item",
    placeholder: "no work item yet",
  },
  {
    key: "hasResearch",
    docType: "codebase-research",
    label: "Codebase research",
    placeholder: "no codebase research yet",
  },
  {
    key: "hasPlan",
    docType: "plans",
    label: "Plan",
    placeholder: "no plan yet",
  },
  {
    key: "hasPlanReview",
    docType: "plan-reviews",
    label: "Plan review",
    placeholder: "no plan review yet",
  },
  {
    key: "hasValidation",
    docType: "validations",
    label: "Validation",
    placeholder: "no validation yet",
  },
  {
    key: "hasPrDescription",
    docType: "pr-descriptions",
    label: "PR descriptions",
    placeholder: "no PR description yet",
  },
  {
    key: "hasPrReview",
    docType: "pr-reviews",
    label: "PR review",
    placeholder: "no PR review yet",
  },
  {
    key: "hasNotes",
    docType: "notes",
    label: "Notes",
    placeholder: "no notes yet",
    longTail: true,
  },
  {
    key: "hasDesignInventory",
    docType: "design-inventories",
    label: "Design inventory",
    placeholder: "no design inventory yet",
    longTail: true,
  },
  {
    key: "hasDesignGap",
    docType: "design-gaps",
    label: "Design gap",
    placeholder: "no design gap yet",
    longTail: true,
  },
] as const;

export const WORKFLOW_PIPELINE_STEPS = LIFECYCLE_PIPELINE_STEPS.filter(
  (s) => !s.longTail,
);

export const LONG_TAIL_PIPELINE_STEPS = LIFECYCLE_PIPELINE_STEPS.filter(
  (s) => s.longTail,
);

/** Number of workflow (non-long-tail) stages present, for the "N of
 *  {WORKFLOW_PIPELINE_STEPS.length}" pipeline counter. Filters against
 *  `docType` because `Completeness.present` holds kebab-case `DocTypeKey`
 *  strings (NOT the camelCase `has*` keys), and excludes the three long-tail
 *  keys so the numerator shares the workflow domain of the denominator. */
export function workflowStagesComplete(present: readonly string[]): number {
  const set = new Set(present);
  return WORKFLOW_PIPELINE_STEPS.filter((s) => set.has(s.docType)).length;
}

export interface LibraryStructureResponse {
  phases: LibraryPhase[];
  templates: LibraryDocType | null;
}

export interface LibraryPhase {
  id: string;
  label: string;
  docTypes: LibraryDocType[];
}

export interface LibraryDocType {
  id: DocTypeKey;
  label: string;
  /** Total entries (selection-unaware). */
  count: number;
  /** Entries matching the active selection. */
  filteredCount: number;
  latest: LatestPreview | null;
  filterFacets: LibraryFacet[];
}

export interface LatestPreview {
  title: string;
  slug: string | null;
  modifiedAt: number;
  status: string | null;
}

export interface LibraryFacet {
  /** camelCase facet id: "status" | "clusterSlug" | "project". */
  id: string;
  label: string;
  options: LibraryFacetOption[];
}

export interface LibraryFacetOption {
  id: string;
  label: string;
  count: number;
}

/** Selection state for one or more doc types. Keyed by doc type, then by
 *  facet id; values are arrays of selected option ids (OR within a facet,
 *  AND across facets). Empty arrays / missing keys ⇒ no filter for that
 *  facet. */
export type LibrarySelection = Partial<
  Record<DocTypeKey, LibrarySelectionPerType>
>;

/** Per-doc-type selection slice — what `FilterPill` consumes. */
export type LibrarySelectionPerType = Record<string, string[]>;

export interface KanbanColumn {
  key: string;
  label: string;
}

export interface EditorConfig {
  /** Configured editor preset key or custom template; null → render disabled. */
  editor: string | null;
  /** Resolved JetBrains project name (server-defaulted to project_root basename). */
  editorProject: string;
}

export const OTHER_COLUMN_KEY = "other" as const;

export const OTHER_COLUMN: { key: typeof OTHER_COLUMN_KEY; label: string } = {
  key: OTHER_COLUMN_KEY,
  label: "Other",
};
