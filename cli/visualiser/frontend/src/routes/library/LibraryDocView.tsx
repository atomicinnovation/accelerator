import type { DocumentBeingRead } from "../../api/document-being-read";
import { formatBytes, formatEtagShort } from "../../api/format";
import {
  type LibraryAddress,
  listedDocumentIdOf,
} from "../../api/library-document-address";
import { chipVariantFor } from "../../api/status-variant";
import { useDeferredFetchingHint } from "../../api/use-deferred-fetching-hint";
import { useDocCluster } from "../../api/use-doc-cluster";
import { useDocPageData } from "../../api/use-doc-page-data";
import { useLibraryAddress } from "../../api/use-library-address";
import {
  type LibraryDocumentLookup,
  useLibraryDocument,
} from "../../api/use-library-document";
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
import { isMissingDocument } from "./recovery/is-missing-document";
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
  address?: LibraryAddress;
}

export function LibraryDocView({ address: addressOverride }: Props) {
  const routeAddress = useLibraryAddress();
  const address = addressOverride ?? routeAddress;
  const lookup = useLibraryDocument(address);

  if (address === undefined) return <NotFoundSurface />;
  if (lookup.status === "found") {
    return <DocumentPage address={address} document={lookup.document} />;
  }
  return <DocumentNotRead lookup={lookup} address={address} />;
}

function DocumentNotRead({
  lookup,
  address,
}: {
  lookup: Exclude<LibraryDocumentLookup, { status: "found" }>;
  address: LibraryAddress;
}) {
  switch (lookup.status) {
    case "unreadable":
      return (
        <LoadErrorSurface
          knownType={address.type}
          errorMessage={errorMessage(lookup.error)}
        />
      );
    case "missing":
      return <DocumentMissing address={address} missing={lookup.missing} />;
    case "shared":
      return (
        <SharedIdSurface
          sharedId={listedDocumentIdOf(address)}
          type={address.type}
          holders={lookup.holders}
        />
      );
    case "resolving":
      return <DocumentLoading />;
  }
}

function DocumentMissing({
  address,
  missing,
}: {
  address: LibraryAddress;
  missing: LibraryAddress["names"];
}) {
  if (missing === "set-member" && address.names === "set-member") {
    return (
      <NotFoundSurface
        missingDocumentId={address.memberPath}
        knownType={address.type}
        suggestNearbyDocuments={false}
      />
    );
  }
  return (
    <NotFoundSurface
      missingDocumentId={listedDocumentIdOf(address)}
      knownType={address.type}
    />
  );
}

function DocumentLoading() {
  return (
    <Page title="Loading…">
      <p>Loading…</p>
    </Page>
  );
}

function DocumentPage({
  address,
  document,
}: {
  address: LibraryAddress;
  document: DocumentBeingRead;
}) {
  const { type } = address;
  // Body rendering is *not* gated on the wiki-link resolver — pending
  // markers handle the cache-warming window.
  const { content, related } = useDocPageData(document.relPath);
  const {
    cluster,
    isPending: clusterPending,
    isError: clusterError,
  } = useDocCluster(document);
  const {
    resolver: resolveWikiLink,
    pattern: wikiLinkPattern,
    bareIdPattern,
  } = useWikiLinkResolver();
  const showUpdatingHint = useDeferredFetchingHint(related);

  if (content.isError && isMissingDocument(content.error)) {
    return <DocumentMissing address={address} missing={address.names} />;
  }
  if (content.isError) {
    return (
      <LoadErrorSurface
        knownType={type}
        errorMessage={errorMessage(content.error)}
      />
    );
  }
  if (!content.data) return <DocumentLoading />;

  return (
    <Page
      eyebrow={<EyebrowLabel type={type} />}
      title={document.title}
      subtitle={
        <FrontmatterChips
          frontmatter={document.frontmatter}
          state={document.frontmatterState}
          statusVariant={chipVariantFor(
            type,
            statusFromFrontmatter(document.frontmatter),
          )}
        />
      }
      actions={
        <>
          {document.path !== null && (
            <OpenInEditorButton
              absPath={document.path}
              relPath={document.relPath}
            />
          )}
          <CopyPathButton relPath={document.relPath} />
        </>
      }
    >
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
          <DocumentFileDetails document={document} />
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
          {document.frontmatterState === "malformed" && (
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

          {document.frontmatterState === "parsed" && (
            <FrontmatterTable
              frontmatter={document.frontmatter}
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
    </Page>
  );
}

function DocumentFileDetails({ document }: { document: DocumentBeingRead }) {
  return (
    <section>
      <h3>File</h3>
      <p className={styles.meta}>{document.relPath}</p>
      <p className={styles.fileDetail} title={document.etag}>
        etag · {formatEtagShort(document.etag)}
      </p>
      {document.size !== null && (
        <p className={styles.fileDetail}>size · {formatBytes(document.size)}</p>
      )}
    </section>
  );
}
