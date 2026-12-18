import { type ReactNode, useState } from "react";
import { DocumentPaneContext } from "./document-pane";
import styles from "./SetPageLayout.module.css";

interface SetPageLayoutProps {
  navigation: ReactNode;
  document: ReactNode;
}

export function SetPageLayout({ navigation, document }: SetPageLayoutProps) {
  const [pane, setPane] = useState<HTMLElement | null>(null);
  return (
    <div className={styles.setPage} data-set-page>
      <div className={styles.navigationPane}>{navigation}</div>
      <section
        className={styles.documentPane}
        ref={setPane}
        // biome-ignore lint/a11y/noNoninteractiveTabindex: a scroll region whose body may hold nothing focusable must take focus itself to scroll from the keyboard (axe scrollable-region-focusable)
        tabIndex={0}
        aria-label="Document"
        data-document-pane
      >
        <div className={styles.column}>
          <DocumentPaneContext.Provider value={pane}>
            {document}
          </DocumentPaneContext.Provider>
        </div>
      </section>
    </div>
  );
}
