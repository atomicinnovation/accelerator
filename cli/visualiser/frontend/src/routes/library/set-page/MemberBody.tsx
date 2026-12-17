import { stripFrontmatter } from "../../../api/frontmatter-block";
import type { PageNotice } from "../../../api/types";
import type { MemberBodyReading } from "../../../api/use-open-document";
import { useWikiLinkResolver } from "../../../api/use-wiki-link-resolver";
import { FrontmatterTable } from "../../../components/FrontmatterTable/FrontmatterTable";
import { MarkdownRenderer } from "../../../components/MarkdownRenderer/MarkdownRenderer";
import { DocumentLoadingState } from "./DocumentLoadingState";
import styles from "./MemberBody.module.css";
import { Notice } from "./Notice";
import { UnreadableDocument } from "./UnreadableDocument";

export interface MemberFile {
  frontmatter: Record<string, unknown>;
  frontmatterState: "parsed" | "absent" | "malformed";
}

type BodyState =
  | { shows: "served-unreadable"; notice: PageNotice }
  | { shows: "loading" }
  | { shows: "unreadable" }
  | { shows: "raw"; content: string }
  | { shows: "markdown"; content: string };

interface MemberBodyProps {
  file: MemberFile;
  unreadable: PageNotice | null;
  body: MemberBodyReading;
}

export function MemberBody({ file, unreadable, body }: MemberBodyProps) {
  const state = bodyStateOf(file, unreadable, body);
  switch (state.shows) {
    case "served-unreadable":
      return <Notice notice={state.notice} />;
    case "loading":
      return <DocumentLoadingState />;
    case "unreadable":
      return <UnreadableDocument />;
    case "raw":
      return <pre className={styles.raw}>{state.content}</pre>;
    case "markdown":
      return <MarkdownBody file={file} content={state.content} />;
  }
}

function bodyStateOf(
  file: MemberFile,
  unreadable: PageNotice | null,
  body: MemberBodyReading,
): BodyState {
  if (unreadable !== null)
    return { shows: "served-unreadable", notice: unreadable };
  if (body.fetched === undefined) {
    return body.standing === "failed"
      ? { shows: "unreadable" }
      : { shows: "loading" };
  }
  return file.frontmatterState === "malformed"
    ? { shows: "raw", content: body.fetched.content }
    : { shows: "markdown", content: body.fetched.content };
}

function MarkdownBody({
  file,
  content,
}: {
  file: MemberFile;
  content: string;
}) {
  const { resolver, pattern, bareIdPattern } = useWikiLinkResolver();
  return (
    <>
      {file.frontmatterState === "parsed" && (
        <FrontmatterTable
          frontmatter={file.frontmatter}
          resolveWikiLink={resolver}
          bareIdPattern={bareIdPattern}
        />
      )}
      <div className={styles.markdown}>
        <MarkdownRenderer
          content={stripFrontmatter(content)}
          resolveWikiLink={resolver}
          wikiLinkPattern={pattern}
        />
      </div>
    </>
  );
}
