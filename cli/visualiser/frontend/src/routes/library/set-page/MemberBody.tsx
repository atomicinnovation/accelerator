import { useMemo } from "react";
import type { PageNotice } from "../../../api/types";
import { useWikiLinkResolver } from "../../../api/use-wiki-link-resolver";
import { FrontmatterTable } from "../../../components/FrontmatterTable/FrontmatterTable";
import { MarkdownRenderer } from "../../../components/MarkdownRenderer/MarkdownRenderer";
import type { Resolver } from "../../../components/MarkdownRenderer/wiki-link-plugin";
import { ChecklistBlock } from "./ChecklistBlock";
import { DocumentLoadingState } from "./DocumentLoadingState";
import styles from "./MemberBody.module.css";
import type { BodyPart } from "./member-body";
import { Notice } from "./Notice";
import { SourcesBlock } from "./SourcesBlock";
import { UnreadableDocument } from "./UnreadableDocument";
import type { ComposedBody } from "./use-member-body";

export interface MemberFile {
  frontmatter: Record<string, unknown>;
  frontmatterState: "parsed" | "absent" | "malformed";
}

type BodyState =
  | { shows: "served-unreadable"; notice: PageNotice }
  | { shows: "loading" }
  | { shows: "unreadable" }
  | { shows: "raw"; content: string }
  | { shows: "parts"; parts: BodyPart[] };

interface MemberBodyProps {
  file: MemberFile;
  unreadable: PageNotice | null;
  body: ComposedBody;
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
    case "parts":
      return <ComposedParts file={file} parts={state.parts} />;
  }
}

function bodyStateOf(
  file: MemberFile,
  unreadable: PageNotice | null,
  body: ComposedBody,
): BodyState {
  if (unreadable !== null)
    return { shows: "served-unreadable", notice: unreadable };
  switch (body.composed) {
    case "awaiting":
      return { shows: "loading" };
    case "unreadable":
      return { shows: "unreadable" };
    case "parts":
      return file.frontmatterState === "malformed"
        ? { shows: "raw", content: body.content }
        : { shows: "parts", parts: body.parts };
  }
}

function ComposedParts({
  file,
  parts,
}: {
  file: MemberFile;
  parts: BodyPart[];
}) {
  const { resolver, pattern, bareIdPattern } = useWikiLinkResolver();
  const rendered = useMemo(
    () =>
      parts.map((part, index) => (
        <ComposedPart
          // biome-ignore lint/suspicious/noArrayIndexKey: parts are positional and carry no identity
          key={index}
          part={part}
          resolver={resolver}
          pattern={pattern}
        />
      )),
    [parts, resolver, pattern],
  );
  return (
    <>
      {file.frontmatterState === "parsed" && (
        <FrontmatterTable
          frontmatter={file.frontmatter}
          resolveWikiLink={resolver}
          bareIdPattern={bareIdPattern}
        />
      )}
      <div className={styles.markdown}>{rendered} </div>
    </>
  );
}

function ComposedPart({
  part,
  resolver,
  pattern,
}: {
  part: BodyPart;
  resolver: Resolver;
  pattern: RegExp;
}) {
  switch (part.kind) {
    case "checklist":
      return <ChecklistBlock block={part.block} />;
    case "sources":
      return <SourcesBlock block={part.block} />;
    case "markdown":
      return (
        <MarkdownRenderer
          content={part.text}
          resolveWikiLink={resolver}
          wikiLinkPattern={pattern}
        />
      );
  }
}
