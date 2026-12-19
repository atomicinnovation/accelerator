import { useId } from "react";
import type {
  PageDetails,
  PageEntry,
  PageMark,
  PageText as PageTextValue,
  PageToken,
} from "../../../api/types";
import { LibraryLinkTo } from "../../../components/LibraryLinkTo/LibraryLinkTo";
import { InsideLink } from "./inside-link";
import { Mark } from "./Mark";
import styles from "./NavigationEntry.module.css";
import { NoteCard } from "./NoteCard";
import { isOpenWithin } from "./navigation-entry";
import { PageText } from "./PageText";
import { useLinkToMember } from "./set-member-links";
import { revealOf, tokenStyleOf } from "./tolerance";

interface NavigationEntryProps {
  entry: PageEntry;
  openPath: string | null;
}

export function NavigationEntry({ entry, openPath }: NavigationEntryProps) {
  const entryId = useId();
  const showsChildren =
    entry.children.length > 0 &&
    (revealOf(entry.reveal) === "always" || isOpenWithin(entry, openPath));
  return (
    <li>
      {entry.href === null ? (
        <NoteCard
          id={entryId}
          title={entry.label && <PageText text={entry.label} />}
          lines={entry.notes}
        >
          <Marks marks={entry.marks} />
        </NoteCard>
      ) : (
        <EntryLink
          entry={entry}
          href={entry.href}
          isOpen={entry.href === openPath}
          id={entryId}
        />
      )}
      {showsChildren && (
        <ul className={styles.children} aria-labelledby={entryId}>
          {entry.children.map((child, index) => (
            <NavigationEntry
              key={child.href ?? index}
              entry={child}
              openPath={openPath}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

interface EntryLinkProps {
  entry: PageEntry;
  href: string;
  isOpen: boolean;
  id: string;
}

function EntryLink({ entry, href, isOpen, id }: EntryLinkProps) {
  const linkToMember = useLinkToMember();
  const partId = useId();
  const headedByTag = entry.tag !== null;
  const labelLineId = `${partId}-label`;
  const tokenLineId = `${partId}-tokens`;
  const marksId = `${partId}-marks`;
  const noteIds = entry.notes.map((_, index) => `${partId}-note-${index}`);
  const detailsId = `${partId}-details`;
  const hasLabelLine = entry.label !== null || entry.path !== null;
  const hasTokenLine = entry.tag !== null || entry.tokens.length > 0;
  const described = [
    ...(hasTokenLine ? [tokenLineId] : []),
    ...(entry.marks.length > 0 ? [marksId] : []),
    ...noteIds,
    ...(entry.details !== null ? [detailsId] : []),
  ];
  return (
    <LibraryLinkTo
      id={id}
      link={linkToMember(href)}
      className={styles.item}
      aria-current={isOpen ? "page" : undefined}
      aria-labelledby={hasLabelLine ? labelLineId : undefined}
      aria-describedby={
        hasLabelLine && described.length > 0 ? described.join(" ") : undefined
      }
      data-open={isOpen || undefined}
    >
      <InsideLink>
        {headedByTag && (
          <TokenLine id={tokenLineId} tag={entry.tag} tokens={entry.tokens} />
        )}
        <LabelLine id={labelLineId} label={entry.label} path={entry.path} />
        {!headedByTag && (
          <TokenLine id={tokenLineId} tag={null} tokens={entry.tokens} />
        )}
        <Marks id={marksId} marks={entry.marks} />
        <Notes ids={noteIds} notes={entry.notes} />
        {entry.details !== null && (
          <Details id={detailsId} details={entry.details} />
        )}
      </InsideLink>
    </LibraryLinkTo>
  );
}

function LabelLine({
  id,
  label,
  path,
}: {
  id: string;
  label: PageTextValue | null;
  path: string | null;
}) {
  if (label === null && path === null) return null;
  return (
    <span id={id} className={styles.labelLine}>
      {label !== null && (
        <span className={styles.label}>
          <PageText text={label} />
        </span>
      )}
      {path !== null && <span className={styles.path}>{path}</span>}
    </span>
  );
}

function TokenLine({
  id,
  tag,
  tokens,
}: {
  id: string;
  tag: string | null;
  tokens: PageToken[];
}) {
  if (tag === null && tokens.length === 0) return null;
  return (
    <span id={id} className={styles.tokens}>
      {tag !== null && <span className={styles.tag}>{tag}</span>}
      {tokens.map((token, index) => (
        <span
          // biome-ignore lint/suspicious/noArrayIndexKey: tokens are positional and carry no identity
          key={index}
          className={styles.token}
          data-style={tokenStyleOf(token.style)}
        >
          {token.text}
        </span>
      ))}
    </span>
  );
}

function Marks({ id, marks }: { id?: string; marks: PageMark[] }) {
  if (marks.length === 0) return null;
  return (
    <span id={id} className={styles.marks}>
      {marks.map((mark, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: marks are positional and carry no identity
        <Mark key={index} mark={mark} />
      ))}
    </span>
  );
}

function Notes({ ids, notes }: { ids: string[]; notes: PageTextValue[] }) {
  return notes.map((note, index) => (
    // biome-ignore lint/suspicious/noArrayIndexKey: notes are positional and carry no identity
    <span key={index} id={ids[index]} className={styles.note}>
      <PageText text={note} />
    </span>
  ));
}

function Details({ id, details }: { id: string; details: PageDetails }) {
  const headingId = useId();
  return (
    <span id={id} className={styles.details}>
      <span id={headingId} className={styles.detailsHeading}>
        {details.heading}
      </span>
      <ul className={styles.detailsList} aria-labelledby={headingId}>
        {details.items.map((item, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: items are positional and carry no identity
          <li key={index} className={styles.detailsItem}>
            <PageText text={item} />
          </li>
        ))}
      </ul>
    </span>
  );
}
