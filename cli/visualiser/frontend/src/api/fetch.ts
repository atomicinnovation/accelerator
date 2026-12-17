import { legacyDocumentIdOf } from "./library-document-address";
import { normaliseSelection } from "./query-keys";
import type {
  ActivityEvent,
  DocType,
  DocTypeKey,
  DocTypeSet,
  IndexEntry,
  LatestPreview,
  LibraryDocType,
  LibraryPhase,
  LibrarySelection,
  LibraryStructureResponse,
  LifecycleCluster,
  RelatedArtifactsResponse,
  SetPageDocument,
  SetResponse,
  SetSummary,
  TemplateDetail,
  TemplateSummaryListResponse,
  ViewLink,
} from "./types";

/** Typed error thrown by fetch helpers on non-2xx responses, so
 *  callers can branch on its status rather than substring-matching the
 *  message. */
export class FetchError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "FetchError";
  }
}

export function isGoneFromServer(error: unknown): boolean {
  return error instanceof FetchError && error.status === 404;
}

export class ConflictError extends FetchError {
  constructor(
    status: number,
    message: string,
    public readonly currentEtag: string,
  ) {
    super(status, message);
    this.name = "ConflictError";
  }
}

export interface PatchResult {
  etag: string;
}

export async function patchWorkItemFrontmatter(
  relPath: string,
  patch: { status: string },
  etag: string,
): Promise<PatchResult> {
  const encodedPath = relPath.split("/").map(encodeURIComponent).join("/");
  const r = await fetch(`/api/docs/${encodedPath}/frontmatter`, {
    method: "PATCH",
    headers: {
      "If-Match": `"${etag}"`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ patch }),
  });
  if (r.status === 412) {
    const body = (await r.json()) as { currentEtag: string };
    throw new ConflictError(
      412,
      `PATCH /api/docs/${relPath}/frontmatter: 412`,
      body.currentEtag,
    );
  }
  if (!r.ok) {
    throw new FetchError(
      r.status,
      `PATCH /api/docs/${relPath}/frontmatter: ${r.status}`,
    );
  }
  const rawEtag = r.headers.get("etag") ?? "";
  const parsedEtag =
    rawEtag.startsWith('"') && rawEtag.endsWith('"')
      ? rawEtag.slice(1, -1)
      : rawEtag;
  return { etag: parsedEtag };
}

/** Why work-item IDs are switched off, and each item it lists beneath. */
export interface WorkItemProblem {
  summary: string;
  items: string[];
}

/** The work-item ID settings a page reads IDs through, and why the IDs
 *  cannot be trusted when they cannot. */
export interface WorkItemConfig {
  /** `work.key`; absent when none is configured or while the IDs cannot
   *  be trusted. */
  key?: string | null;
  problem?: WorkItemProblem | null;
  restartNeeded?: boolean;
  /** The `work` commands that refuse while the corpus cannot be trusted. */
  gatedCommands?: string[];
  /** A regular-expression source matching every ID the configured pattern
   *  writes; absent while the pattern cannot be read or the corpus cannot
   *  be trusted. */
  idToken?: string | null;
}

export async function fetchWorkItemConfig(): Promise<WorkItemConfig> {
  const r = await fetch("/api/work-item/config");
  if (!r.ok)
    throw new FetchError(r.status, `GET /api/work-item/config: ${r.status}`);
  return r.json() as Promise<WorkItemConfig>;
}

export async function fetchTypes(): Promise<DocType[]> {
  const r = await fetch("/api/types");
  if (!r.ok) throw new FetchError(r.status, `GET /api/types: ${r.status}`);
  const body: { types: WireDocType[] } = await r.json();
  return body.types.map((type) => ({
    ...type,
    set: type.set
      ? { ...type.set, statusRamp: type.set.statusRamp ?? null }
      : null,
  }));
}

/** Servers that predate sets omit `set`, and those that predate status
 *  ramps omit `statusRamp`. */
type WireDocType = Omit<DocType, "set"> & { set?: WireDocTypeSet };
type WireDocTypeSet = Omit<DocTypeSet, "statusRamp"> & {
  statusRamp?: string[] | null;
};

/** Wire-shape variant of `IndexEntry` — older servers may omit the
 *  `completeness` and `linkedCount` fields. The exported `IndexEntry`
 *  type requires both; we accept the broader shape here and narrow at
 *  the boundary. */
type WireIndexEntry = Omit<
  IndexEntry,
  | "completeness"
  | "linkedCount"
  | "draft"
  | "workItemKey"
  | "documentId"
  | "frontmatterId"
  | "setId"
  | "setRelativePath"
> & {
  completeness?: IndexEntry["completeness"];
  linkedCount?: number;
  draft?: boolean;
  workItemKey?: string | null;
  documentId?: string;
  frontmatterId?: string | null;
  setId?: string | null;
  setRelativePath?: string | null;
};

/** Normalises an `IndexEntry` shape from the wire. Servers older than the
 *  per-entry-completeness deployment omit `completeness` entirely (JSON
 *  `undefined`); newer servers emit `null` for orphans. Collapsing both to
 *  `null` here means consumers see a single shape. */
function normaliseEntry(raw: WireIndexEntry): IndexEntry {
  return {
    ...raw,
    completeness: raw.completeness ?? null,
    linkedCount: raw.linkedCount ?? 0,
    draft: raw.draft ?? false,
    workItemKey: raw.workItemKey ?? null,
    documentId: raw.documentId ?? legacyDocumentIdOf(raw.relPath),
    frontmatterId: raw.frontmatterId ?? null,
    setId: raw.setId ?? null,
    setRelativePath: raw.setRelativePath ?? null,
  };
}

export async function fetchDocs(type: DocTypeKey): Promise<IndexEntry[]> {
  const r = await fetch(`/api/docs?type=${encodeURIComponent(type)}`);
  if (!r.ok)
    throw new FetchError(r.status, `GET /api/docs?type=${type}: ${r.status}`);
  const body: { docs: WireIndexEntry[] } = await r.json();
  return body.docs.map(normaliseEntry);
}

export async function fetchSet(
  type: DocTypeKey,
  setId: string,
): Promise<SetResponse> {
  const path = `/api/sets/${encodeURIComponent(type)}/${encodeURIComponent(setId)}`;
  const r = await fetch(path);
  if (!r.ok) throw new FetchError(r.status, `GET ${path}: ${r.status}`);
  return r.json() as Promise<SetResponse>;
}

export function pageViewOf(set: SetSummary): ViewLink | undefined {
  return set.views[0];
}

export async function fetchSetView(view: ViewLink): Promise<SetPageDocument> {
  const r = await fetch(view.href);
  if (!r.ok) throw new FetchError(r.status, `GET ${view.href}: ${r.status}`);
  return r.json() as Promise<SetPageDocument>;
}

export async function fetchDocContent(
  relPath: string,
): Promise<{ content: string; etag: string }> {
  // Encode per-segment so filenames containing '#', '?', '%', or
  // non-ASCII are transmitted correctly. '/' separators between segments
  // stay literal since the server accepts them as path structure.
  const encodedPath = relPath.split("/").map(encodeURIComponent).join("/");
  const r = await fetch(`/api/docs/${encodedPath}`);
  if (!r.ok)
    throw new FetchError(r.status, `GET /api/docs/${relPath}: ${r.status}`);
  const content = await r.text();
  const etag = r.headers.get("etag") ?? "";
  return { content, etag };
}

export async function fetchLibraryStructure(
  selection?: LibrarySelection,
): Promise<LibraryStructureResponse> {
  const normalised = normaliseSelection(selection);
  const params = new URLSearchParams();
  for (const [docType, perType] of Object.entries(normalised)) {
    for (const [facetId, options] of Object.entries(perType)) {
      for (const option of options) {
        params.append(`selection[${docType}][${facetId}]`, option);
      }
    }
  }
  const qs = params.toString();
  const url = qs ? `/api/library/structure?${qs}` : "/api/library/structure";
  const r = await fetch(url);
  if (!r.ok) throw new FetchError(r.status, `GET ${url}: ${r.status}`);
  const body: WireLibraryStructure = await r.json();
  return {
    phases: body.phases.map((phase) => ({
      ...phase,
      docTypes: phase.docTypes.map(normaliseLibraryDocType),
    })),
    templates: body.templates && normaliseLibraryDocType(body.templates),
  };
}

type WireLatestPreview = Omit<LatestPreview, "status"> & {
  status?: string | null;
};

type WireLibraryDocType = Omit<LibraryDocType, "latest"> & {
  latest: WireLatestPreview | null;
};

interface WireLibraryStructure {
  phases: (Omit<LibraryPhase, "docTypes"> & {
    docTypes: WireLibraryDocType[];
  })[];
  templates: WireLibraryDocType | null;
}

function normaliseLibraryDocType(raw: WireLibraryDocType): LibraryDocType {
  return {
    ...raw,
    latest: raw.latest && { ...raw.latest, status: raw.latest.status ?? null },
  };
}

export async function fetchTemplates(): Promise<TemplateSummaryListResponse> {
  const r = await fetch("/api/templates");
  if (!r.ok) throw new FetchError(r.status, `GET /api/templates: ${r.status}`);
  return r.json();
}

export async function fetchTemplateDetail(
  name: string,
): Promise<TemplateDetail> {
  const r = await fetch(`/api/templates/${encodeURIComponent(name)}`);
  if (!r.ok)
    throw new FetchError(r.status, `GET /api/templates/${name}: ${r.status}`);
  return r.json();
}

type WireLifecycleCluster = Omit<LifecycleCluster, "entries"> & {
  entries: WireIndexEntry[];
};

function normaliseCluster(raw: WireLifecycleCluster): LifecycleCluster {
  return {
    ...raw,
    entries: raw.entries.map(normaliseEntry),
  };
}

export async function fetchLifecycleClusters(): Promise<LifecycleCluster[]> {
  const r = await fetch("/api/lifecycle");
  if (!r.ok) throw new FetchError(r.status, `GET /api/lifecycle: ${r.status}`);
  const body: { clusters: WireLifecycleCluster[] } = await r.json();
  return body.clusters.map(normaliseCluster);
}

export async function fetchLifecycleCluster(
  slug: string,
): Promise<LifecycleCluster> {
  const r = await fetch(`/api/lifecycle/${encodeURIComponent(slug)}`);
  if (!r.ok)
    throw new FetchError(r.status, `GET /api/lifecycle/${slug}: ${r.status}`);
  const body: WireLifecycleCluster = await r.json();
  return normaliseCluster(body);
}

type WireActivityEvent = Omit<ActivityEvent, "documentId"> & {
  documentId?: string | null;
};

/** A server that predates addressed rows leaves each to its path. */
function normaliseActivityEvent(raw: WireActivityEvent): ActivityEvent {
  const { documentId = legacyDocumentIdOf(raw.path) } = raw;
  return { ...raw, documentId };
}

export async function fetchActivity(limit: number): Promise<ActivityEvent[]> {
  const r = await fetch(
    `/api/activity?limit=${encodeURIComponent(String(limit))}`,
  );
  if (!r.ok)
    throw new FetchError(
      r.status,
      `GET /api/activity?limit=${limit}: ${r.status}`,
    );
  const body: { events: WireActivityEvent[] } = await r.json();
  return body.events.map(normaliseActivityEvent);
}

export interface SearchResult {
  docType: DocTypeKey;
  title: string;
  slug: string;
  documentId: string;
  /** The work item's ID; null for any other document. */
  workItemId: string | null;
  relPath: string;
  mtimeMs: number;
  setId: string | null;
  setRelativePath: string | null;
  status: string | null;
}

type WireSearchResult = Omit<
  SearchResult,
  | "documentId"
  | "workItemId"
  | "relPath"
  | "setId"
  | "setRelativePath"
  | "status"
> & {
  documentId?: string;
  workItemId?: string | null;
  relPath?: string;
  setId?: string | null;
  setRelativePath?: string | null;
  status?: string | null;
};

/** A server that predates ids sends neither `documentId` nor `relPath`, so its rows
 *  are addressed by their slug, which the library still resolves. */
function normaliseSearchResult(raw: WireSearchResult): SearchResult {
  const workItemId = raw.workItemId ?? null;
  const absentAsNull = {
    setId: raw.setId ?? null,
    setRelativePath: raw.setRelativePath ?? null,
    status: raw.status ?? null,
  };
  if (raw.relPath === undefined) {
    return {
      ...raw,
      ...absentAsNull,
      documentId: raw.slug,
      workItemId,
      relPath: "",
    };
  }
  return {
    ...raw,
    ...absentAsNull,
    workItemId,
    documentId: raw.documentId ?? legacyDocumentIdOf(raw.relPath),
    relPath: raw.relPath,
  };
}

export async function fetchSearch(
  q: string,
  signal?: AbortSignal,
): Promise<SearchResult[]> {
  try {
    const r = await fetch(`/api/search?q=${encodeURIComponent(q)}`, { signal });
    if (!r.ok) throw new FetchError(r.status, `GET /api/search: ${r.status}`);
    const body: { results: WireSearchResult[] } = await r.json();
    return body.results.map(normaliseSearchResult);
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    console.error(err);
    throw err;
  }
}

export async function fetchRelated(
  relPath: string,
): Promise<RelatedArtifactsResponse> {
  const encodedPath = relPath.split("/").map(encodeURIComponent).join("/");
  const r = await fetch(`/api/related/${encodedPath}`);
  if (!r.ok)
    throw new FetchError(r.status, `GET /api/related/${relPath}: ${r.status}`);
  return r.json();
}
