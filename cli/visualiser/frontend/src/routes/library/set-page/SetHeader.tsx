import type { DocTypeKey, PageHeader } from "../../../api/types";
import { EyebrowLabel } from "../../../components/EyebrowLabel/EyebrowLabel";
import { Mark } from "./Mark";
import { PageText } from "./PageText";
import styles from "./SetHeader.module.css";
import { SetUrlLink } from "./SetUrlLink";

interface SetHeaderProps {
  type: DocTypeKey;
  header: PageHeader;
}

export function SetHeader({ type, header }: SetHeaderProps) {
  return (
    <header className={styles.head}>
      <div className={styles.eyebrow} data-slot="eyebrow">
        <EyebrowLabel type={type} />
      </div>
      <SetUrlLink className={styles.title}>{header.title}</SetUrlLink>
      {header.marks.length > 0 && (
        <div className={styles.marks}>
          {header.marks.map((mark, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: marks are positional and carry no identity
            <Mark key={index} mark={mark} />
          ))}
        </div>
      )}
      {header.meta !== null && (
        <div className={styles.meta}>
          <PageText text={header.meta} />
        </div>
      )}
    </header>
  );
}
