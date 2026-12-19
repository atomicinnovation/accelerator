import { useId } from "react";
import type { PageGroup } from "../../../api/types";
import { NavigationEntry } from "./NavigationEntry";
import styles from "./NavigationGroup.module.css";
import { PageText } from "./PageText";
import { groupHoldsEntries } from "./tolerance";

interface NavigationGroupProps {
  group: PageGroup;
  openPath: string | null;
}

export function NavigationGroup({ group, openPath }: NavigationGroupProps) {
  const headingId = useId();
  return (
    <div className={styles.group} data-group>
      <h3 id={headingId} className={styles.heading}>
        {group.tag !== null && <span className={styles.tag}>{group.tag}</span>}
        <span className={styles.headingText}>{group.heading}</span>
      </h3>
      {group.subheading !== null && (
        <div className={styles.subheading}>{group.subheading}</div>
      )}
      {groupHoldsEntries(group) ? (
        <ul className={styles.entries} aria-labelledby={headingId}>
          {group.entries.map((entry, index) => (
            <NavigationEntry
              key={entry.href ?? index}
              entry={entry}
              openPath={openPath}
            />
          ))}
        </ul>
      ) : (
        group.empty !== null && (
          <div className={styles.empty}>
            <PageText text={group.empty} />
          </div>
        )
      )}
    </div>
  );
}
