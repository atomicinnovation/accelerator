import type { DocTypeKey, IndexEntry } from "../../../api/types";
import { DocumentLinkList } from "./DocumentLinkList";
import { RecoverySurface } from "./RecoverySurface";
import styles from "./RecoverySurface.module.css";

interface SharedIdSurfaceProps {
  sharedId: string;
  type: DocTypeKey;
  holders: readonly IndexEntry[];
}

export function SharedIdSurface({
  sharedId,
  type,
  holders,
}: SharedIdSurfaceProps) {
  const label = "Documents with this id";
  return (
    <RecoverySurface title="Id is shared" knownType={type}>
      <p className={styles.copy} data-testid="shared-id-body">
        {holders.length} documents have the id{" "}
        <code className={styles.mono}>{sharedId}</code>, so it opens none of
        them. Give each its own id to open it here.
      </p>
      <div className={styles.suggestions}>
        <h2 className={styles.suggestHeading}>{label}</h2>
        <DocumentLinkList
          label={label}
          documents={holders.map((holder) => ({
            ...holder,
            identifier: holder.documentId,
          }))}
        />
      </div>
    </RecoverySurface>
  );
}
