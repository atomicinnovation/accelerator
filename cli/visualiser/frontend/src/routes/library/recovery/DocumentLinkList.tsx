import { Link } from "@tanstack/react-router";
import { libraryLink } from "../../../api/library-document-address";
import { DOC_TYPE_LABELS_SINGULAR, type IndexEntry } from "../../../api/types";
import { Glyph } from "../../../components/Glyph/Glyph";
import { DOC_TYPE_COLOR_VAR } from "../../../components/Glyph/Glyph.constants";
import styles from "./RecoverySurface.module.css";

export interface LinkedDocument
  extends Pick<IndexEntry, "type" | "documentId" | "relPath" | "title"> {
  /** Shown beside the doc type, to tell documents of one title apart. */
  identifier: string;
}

export function DocumentLinkList({
  documents,
  label,
}: {
  documents: readonly LinkedDocument[];
  label: string;
}) {
  return (
    <ul className={styles.suggestList} aria-label={label}>
      {documents.map((document) => (
        <li key={document.relPath}>
          <Link {...libraryLink(document)} className={styles.suggestRowLink}>
            <Glyph docType={document.type} size={24} />
            <div className={styles.suggestRowBody}>
              <div className={styles.suggestRowTitle}>{document.title}</div>
              <div className={styles.suggestRowSub}>
                <span
                  className={styles.suggestRowType}
                  style={{ color: DOC_TYPE_COLOR_VAR[document.type] }}
                >
                  {DOC_TYPE_LABELS_SINGULAR[document.type]}
                </span>
                <span className={styles.suggestRowSep}>·</span>
                <span className={styles.suggestRowPath}>
                  {document.identifier}
                </span>
              </div>
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}
