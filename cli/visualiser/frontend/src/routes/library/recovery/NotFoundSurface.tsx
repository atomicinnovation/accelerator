import { Link } from "@tanstack/react-router";
import { libraryLink } from "../../../api/library-document-address";
import {
  DOC_TYPE_LABELS_SINGULAR,
  type DocTypeKey,
  type IndexEntry,
} from "../../../api/types";
import btnStyles from "../../../components/DetailHeaderActions/HeaderActionButton.module.css";
import { Glyph } from "../../../components/Glyph/Glyph";
import { DOC_TYPE_COLOR_VAR } from "../../../components/Glyph/Glyph.constants";
import { RecoverySurface } from "./RecoverySurface";
import styles from "./RecoverySurface.module.css";
import { useDelayedFlag } from "./use-delayed-flag";
import { useNearbySlugSuggestions } from "./use-nearby-slug-suggestions";

interface NotFoundSurfaceProps {
  /** What an unresolved library URL named: a document id, or a path within
   *  a set or beneath a document. Absent on the router-level catch-all.
   *  Drives the H1, the mono-quoted query, and suggestion generation. */
  missingDocument?: string;
  /** The valid doc type from the URL's first /library/ segment, when it
   *  passes isDocTypeKey. Drives the eyebrow, the per-type hero hue, and the
   *  `Back to {type} list` link. Absent ⇒ catch-all (DefaultBigGlyph, no
   *  eyebrow, no back-to-type). */
  knownType?: DocTypeKey;
  suggestNearbyDocuments?: boolean;
  /** The root of the set the missing document was looked for in. */
  inSet?: IndexEntry;
}

export function NotFoundSurface({
  missingDocument,
  knownType,
  suggestNearbyDocuments = true,
  inSet,
}: NotFoundSurfaceProps) {
  const { suggestions, isPending } = useNearbySlugSuggestions(
    suggestNearbyDocuments ? (missingDocument ?? "") : "",
  );
  // Defer the working hint so the warm-cache path (fan-out settles near-
  // instantly under staleTime: Infinity) goes straight to the list with no
  // hint flash.
  const showHint = useDelayedFlag(isPending);

  const title = missingDocument ? "Document not found" : "Page not found";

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
    <RecoverySurface
      title={title}
      knownType={knownType}
      nearerWaysBack={
        inSet && (
          <Link {...libraryLink(inSet)} className={btnStyles.btn}>
            Back to set
          </Link>
        )
      }
    >
      <p className={styles.copy} data-testid="not-found-body">
        {missingDocument ? (
          <>
            We couldn&rsquo;t find the document{" "}
            <code className={styles.mono}>{missingDocument}</code>{" "}
            {inSet ? <>in the set {inSet.title}.</> : <>in this library.</>}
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
          <ul className={styles.suggestList}>
            {suggestions.map((s) => (
              <li key={s.relPath}>
                <Link {...libraryLink(s)} className={styles.suggestRowLink}>
                  <Glyph docType={s.type} size={24} />
                  <div className={styles.suggestRowBody}>
                    <div className={styles.suggestRowTitle}>{s.title}</div>
                    <div className={styles.suggestRowSub}>
                      <span
                        className={styles.suggestRowType}
                        style={{ color: DOC_TYPE_COLOR_VAR[s.type] }}
                      >
                        {DOC_TYPE_LABELS_SINGULAR[s.type]}
                      </span>
                      <span className={styles.suggestRowSep}>·</span>
                      <span className={styles.suggestRowPath}>
                        {s.type}/{s.slug}
                      </span>
                    </div>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </RecoverySurface>
  );
}
