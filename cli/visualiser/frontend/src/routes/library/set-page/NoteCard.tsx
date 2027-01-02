import type { ReactNode } from "react";
import type { PageText as PageTextValue } from "../../../api/types";
import styles from "./NoteCard.module.css";
import { PageText } from "./PageText";

interface NoteCardProps {
  id?: string;
  title: ReactNode;
  lines: PageTextValue[];
  children?: ReactNode;
}

export function NoteCard({ id, title, lines, children }: NoteCardProps) {
  return (
    <div id={id} className={styles.noteCard} data-note-card>
      {title !== null && <div className={styles.title}>{title}</div>}
      {lines.map((line, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: lines are positional and carry no identity
        <div key={index} className={styles.line}>
          <PageText text={line} />
        </div>
      ))}
      {children}
    </div>
  );
}
