import { useQuery } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { fetchDocs } from "../../api/fetch";
import { formatBytes, formatEtagShort } from "../../api/format";
import {
  documentsClaiming,
  resolveLibraryDocument,
} from "../../api/library-document-address";
import { queryKeys } from "../../api/query-keys";
import { chipVariantFor } from "../../api/status-variant";
import type { DocTypeKey } from "../../api/types";
import { isDocTypeKey } from "../../api/types";
import { useDeferredFetchingHint } from "../../api/use-deferred-fetching-hint";
import { useDocCluster } from "../../api/use-doc-cluster";
import { useDocPageData } from "../../api/use-doc-page-data";
import { useWikiLinkResolver } from "../../api/use-wiki-link-resolver";
import { CopyPathButton } from "../../components/DetailHeaderActions/CopyPathButton";
import { OpenInEditorButton } from "../../components/DetailHeaderActions/OpenInEditorButton";
import { EyebrowLabel } from "../../components/EyebrowLabel/EyebrowLabel";
import { FrontmatterChips } from "../../components/FrontmatterChips/FrontmatterChips";
import { FrontmatterTable } from "../../components/FrontmatterTable/FrontmatterTable";
import { MarkdownRenderer } from "../../components/MarkdownRenderer/MarkdownRenderer";
import { Page } from "../../components/Page/Page";
import { RelatedArtifacts } from "../../components/RelatedArtifacts/RelatedArtifacts";
import { RelatedCluster } from "../../components/RelatedCluster/RelatedCluster";
import styles from "./LibraryDocView.module.css";
import { errorMessage } from "./recovery/error-message";
import { LoadErrorSurface } from "./recovery/LoadErrorSurface";
import { NotFoundSurface } from "./recovery/NotFoundSurface";
import { SharedIdSurface } from "./recovery/SharedIdSurface";

/** Strip a leading YAML frontmatter block (`---\n…\n---\n`) from the
 *  raw document content. The server returns the file verbatim, so
 *  markdown parsers would otherwise render the closing `---` as a
 *  horizontal rule and the title line as a setext heading. The
 *  frontmatter is already surfaced via the FrontmatterTable above the
 *  body. */
const FRONTMATTER_RE = /^---\r?\n[\s\S]*?\r?\n---\r?\n?/;
function stripFrontmatter(content: string): string {
  return content.replace(FRONTMATTER_RE, "");
}

/** Case-insensitive `status` lookup, matching `FrontmatterChips`' folding, so
 *  the chip-variant override keys off the same value the badge renders. */
function statusFromFrontmatter(frontmatter: unknown): unknown {
  // A document with no frontmatter indexes as JSON null, not an empty object,
  // so guard before Object.entries — otherwise a status-less doc (e.g. a bare
  // note) crashes the detail view.
  if (typeof frontmatter !== "object" || frontmatter === null) {
    return undefined;
  }
  for (const [key, value] of Object.entries(frontmatter)) {
    if (key.trim().toLowerCase() === "status") return value;
  }
  return undefined;
}

interface Props {
  type?: DocTypeKey;
  documentId?: string;
}

export function LibraryDocView({
  type: propType,
  documentId: propDocumentId,
}: Props) {
  // See LibraryTypeView for the prop-or-param + narrowing rationale.
  const params = useParams({ strict: false }) as {
    type?: string;
    documentId?: string;
  };
  const rawType = propType ?? params.type;
  const documentId = propDocumentId ?? params.documentId ?? "";

  const type: DocTypeKey | undefined =
    rawType && isDocTypeKey(rawType) ? rawType : undefined;

  const {
    data: entries = [],
    isError: listError,
    error: listErr,
  } = useQuery({
    queryKey: type ? queryKeys.docs(type) : queryKeys.disabled("docs"),
    // biome-ignore lint/style/noNonNullAssertion: queryFn only runs while `enabled: type !== undefined`, so `type` is guaranteed defined here
    queryFn: () => fetchDocs(type!),
    enabled: type !== undefined,
  });

  const entry = resolveLibraryDocument(entries, documentId, null);

  // The doc-view's read path: content + related, both gated on
  // `entry?.relPath`. Body rendering is *not* gated on the wiki-link
  // resolver — pending markers handle the cache-warming window.
  const { content, related } = useDocPageData(entry?.relPath);
  const {
    cluster,
    isPending: clusterPending,
    isError: clusterError,
  } = useDocCluster(entry);
  const {
    resolver: resolveWikiLink,
    pattern: wikiLinkPattern,
    bareIdPattern,
  } = useWikiLinkResolver();
  const showUpdatingHint = useDeferredFetchingHint(related);

  if (type === undefined) {
    return <p role="alert">Unknown doc type: {String(rawType)}</p>;
  }
  if (!documentId) {
    return <p role="alert">Missing document id.</p>;
  }

  // Fetch failures are not missing documents: they render the sibling
  // load-error surface (no suggestions), each resolving its own error through
  // the shared `errorMessage()` helper so the surface receives a string.
  if (listError) {
    return (
      <LoadErrorSurface knownType={type} errorMessage={errorMessage(listErr)} />
    );
  }
  if (content.isError) {
    return (
      <LoadErrorSurface
        knownType={type}
        errorMessage={errorMessage(content.error)}
      />
    );
  }
  // True 404 — gated on `entries.length > 0` so loading/empty states fall
  // through to the Loading… default rather than rendering the not-found surface.
  if (!entry && entries.length > 0) {
    const holders = documentsClaiming(entries, documentId);
    if (holders.length > 1) {
      return (
        <SharedIdSurface sharedId={documentId} type={type} holders={holders} />
      );
    }
    return <NotFoundSurface missingDocumentId={documentId} knownType={type} />;
  }

  let title: ReactNode = "Loading…";
  let subtitle: ReactNode | undefined;
  let body: ReactNode = <p>Loading…</p>;

  if (entry && content.data) {
    title = entry.title;
    subtitle = (
      <FrontmatterChips
        frontmatter={entry.frontmatter as Record<string, unknown>}
        state={entry.frontmatterState}
        statusVariant={
          type
            ? chipVariantFor(type, statusFromFrontmatter(entry.frontmatter))
            : undefined
        }
      />
    );
    body = (
      <article className={styles.article}>
        <div className={styles.aside}>
          <section>
            <h3>Related artifacts</h3>
            {related.isError && (
              <p role="alert" className={styles.error}>
                Failed to load related artifacts:{" "}
                {related.error instanceof Error
                  ? related.error.message
                  : String(related.error)}
              </p>
            )}
            {related.isPending && !related.isError && <p>Loading…</p>}
            {related.data && (
              <RelatedArtifacts
                related={related.data}
                showUpdatingHint={showUpdatingHint}
              />
            )}
          </section>
          <section>
            <h3>File</h3>
            <p className={styles.meta}>{entry.relPath}</p>
            <p className={styles.fileDetail} title={entry.etag}>
              etag · {formatEtagShort(entry.etag)}
            </p>
            <p className={styles.fileDetail}>
              size · {formatBytes(entry.size)}
            </p>
          </section>
          {/* Cluster section degrades visibly, mirroring the Related
              artifacts section above: render the shell while the cluster
              query is pending/errored so the heading + state shows rather
              than the block silently vanishing; suppress the section
              entirely only once the query has settled with no match. */}
          {(clusterPending || clusterError || cluster) && (
            <section>
              <h3>Cluster</h3>
              {clusterError ? (
                <p role="alert" className={styles.error}>
                  Could not load cluster. Try again later.
                </p>
              ) : clusterPending ? (
                <p>Loading…</p>
              ) : cluster ? (
                <RelatedCluster cluster={cluster} />
              ) : null}
            </section>
          )}
        </div>

        <div className={styles.bodyColumn}>
          {entry.frontmatterState === "malformed" && (
            <div
              className={styles.malformedBanner}
              role="note"
              aria-label="Document metadata header notice"
            >
              <strong className={styles.malformedPrefix}>Warning:</strong> We
              couldn&rsquo;t read this document&rsquo;s metadata header; showing
              the file as-is.
            </div>
          )}

          {entry.frontmatterState === "parsed" && (
            <FrontmatterTable
              frontmatter={entry.frontmatter as Record<string, unknown>}
              resolveWikiLink={resolveWikiLink}
              bareIdPattern={bareIdPattern}
            />
          )}

          <div className={styles.body}>
            <MarkdownRenderer
              content={stripFrontmatter(content.data.content)}
              resolveWikiLink={resolveWikiLink}
              wikiLinkPattern={wikiLinkPattern}
            />
          </div>
        </div>
      </article>
    );
  }

  // Only show the per-doc-type eyebrow once the document has resolved —
  // not on the loading or "Document not found" branches.
  const hasResolvedDocument = Boolean(entry && content.data);

  return (
    <Page
      eyebrow={hasResolvedDocument ? <EyebrowLabel type={type} /> : undefined}
      title={title}
      subtitle={subtitle}
      actions={
        hasResolvedDocument && entry ? (
          <>
            <OpenInEditorButton absPath={entry.path} relPath={entry.relPath} />
            <CopyPathButton relPath={entry.relPath} />
          </>
        ) : undefined
      }
    >
      {body}
    </Page>
  );
}
