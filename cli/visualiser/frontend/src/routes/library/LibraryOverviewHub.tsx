import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { fetchLibraryStructure } from "../../api/fetch";
import { queryKeys } from "../../api/query-keys";
import { isPhysicalDocTypeKey, type LibraryDocType } from "../../api/types";
import { Glyph } from "../../components/Glyph/Glyph";
import { IconFrame, iconFrameInner } from "../../components/Glyph/IconFrame";
import { Icon } from "../../components/Icon/Icon";
import { Page } from "../../components/Page/Page";
import { RampStatusBadge } from "../../components/StatusBadge/RampStatusBadge";
import styles from "./LibraryOverviewHub.module.css";

export function LibraryOverviewHub() {
  const { data, isPending, isError } = useQuery({
    queryKey: queryKeys.libraryStructure(),
    queryFn: () => fetchLibraryStructure(),
  });

  let body: React.ReactNode;
  if (isPending) {
    body = <p>Loading…</p>;
  } else if (isError || !data) {
    body = <p>Could not load library structure.</p>;
  } else {
    body = data.phases.map((phase) => (
      <section key={phase.id} className={styles.phaseSection}>
        <h2 className={styles.phaseHeading}>{phase.label.toUpperCase()}</h2>
        <div className={styles.hubGrid} data-testid="hub-grid">
          {phase.docTypes.map((dt) => (
            <HubCard key={dt.id} docType={dt} />
          ))}
        </div>
      </section>
    ));
  }

  return (
    <Page
      eyebrow={
        <>
          <LibraryIcon /> LIBRARY
        </>
      }
      title={
        <>
          All artifacts in <span className={styles.metaToken}>meta/</span>
        </>
      }
      subtitle="Every document grouped by lifecycle phase."
    >
      {body}
    </Page>
  );
}

function HubCard({ docType }: { docType: LibraryDocType }) {
  const isEmpty = docType.count === 0;
  const className = `${styles.card} ${isEmpty ? styles.cardEmpty : ""}`;
  return (
    <Link
      to="/library/$type"
      params={{ type: docType.id }}
      className={className}
      aria-label={
        isEmpty ? `${docType.label} (no documents yet)` : docType.label
      }
    >
      {/* templates excluded — see meta/work/0074 */}
      {isPhysicalDocTypeKey(docType.id) && (
        <Glyph docType={docType.id} size={24} framed />
      )}
      <div className={styles.cardBody}>
        <div className={styles.cardTopRow}>
          <span className={styles.cardLabel}>{docType.label}</span>
          <span className={styles.cardCount}>{docType.count}</span>
        </div>
        <p className={styles.cardLatest}>
          {docType.latest ? `latest · ${docType.latest.title}` : "no docs yet"}
        </p>
        <RampStatusBadge
          type={docType.id}
          status={docType.latest?.status ?? null}
          className={styles.cardStatus}
        />
      </div>
    </Link>
  );
}

/** Framed library eyebrow glyph — matches the tinted-square treatment
 *  used by per-doc-type `Glyph framed` on the library type/templates
 *  pages, so the overview hub's eyebrow reads in the same family. */
function LibraryIcon() {
  return (
    <IconFrame size={16}>
      <Icon name="library" size={iconFrameInner(16)} />
    </IconFrame>
  );
}
