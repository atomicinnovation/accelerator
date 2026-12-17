import type { PageEntry, SetResponse } from "../../../api/types";
import { NavigationEntry } from "./NavigationEntry";
import styles from "./PlainMemberListing.module.css";

interface PlainMemberListingProps {
  set: SetResponse;
  openPath: string | null;
}

export function PlainMemberListing({ set, openPath }: PlainMemberListingProps) {
  const paths = [
    set.root.setRelativePath,
    ...set.members
      .filter((member) => member.kind === "document")
      .map((member) => member.setRelativePath),
  ];
  return (
    <ul className={styles.members}>
      {paths.map((path) => (
        <NavigationEntry
          key={path}
          entry={plainEntry(path)}
          openPath={openPath}
        />
      ))}
    </ul>
  );
}

function plainEntry(path: string): PageEntry {
  return {
    href: path,
    label: null,
    path,
    tag: null,
    tokens: [],
    marks: [],
    notes: [],
    details: null,
    reveal: "always",
    children: [],
  };
}
