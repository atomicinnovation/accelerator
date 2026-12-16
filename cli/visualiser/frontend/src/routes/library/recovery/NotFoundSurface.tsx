import { displayedIdentifierOf } from "../../../api/library-document-address";
import type { DocTypeKey } from "../../../api/types";
import { DocumentLinkList } from "./DocumentLinkList";
import { RecoverySurface } from "./RecoverySurface";
import styles from "./RecoverySurface.module.css";
import { useDelayedFlag } from "./use-delayed-flag";
import { useNearbyDocumentSuggestions } from "./use-nearby-document-suggestions";

interface NotFoundSurfaceProps {
  /** The document id from an unresolved library URL. Absent on the
   *  router-level catch-all. Drives the H1, the mono-quoted
   *  query, and suggestion generation. */
  missingDocumentId?: string;
  /** The valid doc type from the URL's first /library/ segment, when it
   *  passes isDocTypeKey. Drives the eyebrow, the per-type hero hue, and the
   *  `Back to {type} list` link. Absent ⇒ catch-all (DefaultBigGlyph, no
   *  eyebrow, no back-to-type). */
  knownType?: DocTypeKey;
  suggestNearbyDocuments?: boolean;
}

export function NotFoundSurface({
  missingDocumentId,
  knownType,
  suggestNearbyDocuments = true,
}: NotFoundSurfaceProps) {
  const { suggestions, isPending } = useNearbyDocumentSuggestions(
    suggestNearbyDocuments ? (missingDocumentId ?? "") : "",
  );
  // Defer the working hint so the warm-cache path (fan-out settles near-
  // instantly under staleTime: Infinity) goes straight to the list with no
  // hint flash.
  const showHint = useDelayedFlag(isPending);

  const title = missingDocumentId ? "Document not found" : "Page not found";

  // Concise status string announced to assistive tech only (the <h2> + links
  // are navigable content rendered outside the live region below).
  const statusText = isPending
    ? showHint
      ? "Looking for similar documents…"
      : ""
    : suggestions.length > 0
      ? `${suggestions.length} similar document${
          suggestions.length === 1 ? "" : "s"
        } found`
      : "";

  return (
    <RecoverySurface title={title} knownType={knownType}>
      <p className={styles.copy} data-testid="not-found-body">
        {missingDocumentId ? (
          <>
            We couldn&rsquo;t find the document{" "}
            <code className={styles.mono}>{missingDocumentId}</code> in this
            library.
          </>
        ) : (
          <>That page doesn&rsquo;t exist in this workspace.</>
        )}
      </p>

      {/* Visually-hidden scoped live region: announces the deferred working
          hint while the fan-out is pending and a short summary on settle. The
          suggestion <h2> + links are deliberately rendered OUTSIDE this region
          so a screen reader summarises the outcome rather than reading all five
          link rows aloud. */}
      <span className="srOnly" role="status" aria-live="polite">
        {statusText}
      </span>

      {!isPending && suggestions.length > 0 && (
        <div className={styles.suggestions}>
          <h2 className={styles.suggestHeading}>Did you mean…</h2>
          <DocumentLinkList
            label="Did you mean…"
            documents={suggestions.map((s) => ({
              ...s,
              identifier: displayedIdentifierOf(s),
            }))}
          />
        </div>
      )}
    </RecoverySurface>
  );
}
