import type { PageSection } from "../../../api/types";
import { NavigationEntry } from "./NavigationEntry";
import { NavigationGroup } from "./NavigationGroup";
import styles from "./NavigationSection.module.css";
import { NoteCard } from "./NoteCard";
import { PageText } from "./PageText";
import { sectionContentOf } from "./tolerance";

interface NavigationSectionProps {
  section: PageSection;
  openPath: string | null;
}

export function NavigationSection({
  section,
  openPath,
}: NavigationSectionProps) {
  return (
    <section className={styles.section}>
      <h2 className={styles.heading}>
        <span>{section.title}</span>
        {section.count !== null && (
          <span className={styles.count}> {section.count}</span>
        )}
      </h2>
      {section.note !== null && (
        <div className={styles.note}>
          <PageText text={section.note} />
        </div>
      )}
      <SectionContent section={section} openPath={openPath} />
    </section>
  );
}

function SectionContent({ section, openPath }: NavigationSectionProps) {
  const content = sectionContentOf(section);
  switch (content.holds) {
    case "groups":
      return (
        <div className={styles.groups}>
          {content.groups.map((group, index) => (
            <NavigationGroup
              // biome-ignore lint/suspicious/noArrayIndexKey: groups are positional and carry no identity
              key={index}
              group={group}
              openPath={openPath}
            />
          ))}
        </div>
      );
    case "entries":
      return (
        <ul className={styles.entries}>
          {content.entries.map((entry, index) => (
            <NavigationEntry
              key={entry.href ?? index}
              entry={entry}
              openPath={openPath}
            />
          ))}
        </ul>
      );
    case "nothing":
      return (
        section.empty !== null && (
          <NoteCard title={section.empty.title} lines={[section.empty.body]} />
        )
      );
  }
}
