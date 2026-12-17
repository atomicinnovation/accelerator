import { resolveSetMemberAddress } from "../../../api/library-document-address";
import type {
  DocumentInSet,
  PageMemberPresentation,
  SetResponse,
} from "../../../api/types";
import type { MemberBodyReading } from "../../../api/use-open-document";
import { Mark } from "./Mark";
import { MemberBody } from "./MemberBody";
import styles from "./MemberView.module.css";
import { PageText } from "./PageText";

interface MemberViewProps {
  set: SetResponse;
  path: string;
  presentation: PageMemberPresentation | undefined;
  body: MemberBodyReading;
}

export function MemberView({ set, path, presentation, body }: MemberViewProps) {
  const member = memberOf(set, path);
  return (
    <article className={styles.member}>
      <header className={styles.head}>
        <div className={styles.path}>
          {set.set.id}/{path}
        </div>
        <h1 className={styles.title}>
          {presentation?.title || member?.title || fileNameOf(path)}
        </h1>
        {presentation && presentation.marks.length > 0 && (
          <div className={styles.marks}>
            {presentation.marks.map((mark, index) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: marks are positional and carry no identity
              <Mark key={index} mark={mark} />
            ))}
          </div>
        )}
        {presentation?.notes.map((note, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: notes are positional and carry no identity
          <div key={index} className={styles.note}>
            <PageText text={note} />
          </div>
        ))}
      </header>
      <MemberBody
        file={{
          frontmatter: member?.frontmatter ?? {},
          frontmatterState: member?.frontmatterState ?? "absent",
        }}
        unreadable={presentation?.body.unreadable ?? null}
        body={body}
      />
    </article>
  );
}

function memberOf(set: SetResponse, path: string): DocumentInSet | undefined {
  const named = resolveSetMemberAddress(set, path);
  switch (named?.names) {
    case "root":
      return set.root;
    case "document":
      return named.member;
    case undefined:
      return undefined;
  }
}

function fileNameOf(path: string): string {
  return path.split("/").at(-1) ?? path;
}
