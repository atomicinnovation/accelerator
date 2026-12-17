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
      <div className={styles.documentPane} ref={setPane} data-document-pane>
        <div className={styles.column}>
          <DocumentPaneContext.Provider value={pane}>
            {document}
          </DocumentPaneContext.Provider>
        </div>
      </div>
    </div>
  );
}
