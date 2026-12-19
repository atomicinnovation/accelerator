import { stripFrontmatter } from "../../../api/frontmatter-block";
import type {
  PageBlock,
  PageChecklistBlock,
  PageMemberBody,
  PageReplacement,
  PageSourcesBlock,
} from "../../../api/types";
import type { FetchedBody } from "../../../api/use-open-document";
import { type KnownSourcesBlock, knownSourcesBlockOf } from "./tolerance";

export type BodyPart =
  | { kind: "markdown"; text: string }
  | { kind: "checklist"; block: PageChecklistBlock }
  | { kind: "sources"; block: KnownSourcesBlock };

type RenderableBlock = PageChecklistBlock | KnownSourcesBlock;

interface RenderableReplacement {
  firstLine: number;
  lastLine: number;
  block: RenderableBlock;
}

export function composeMemberBody(
  fetched: FetchedBody,
  body: PageMemberBody,
): BodyPart[] {
  const lines = linesOf(fetched.content);
  const replacements = etagsAgree(fetched, body)
    ? body.replacements.flatMap((replacement) =>
        appliedReplacementOf(replacement, lines.length),
      )
    : [];
  return withLinkDefinitionsInEveryPart(
    withLeadingFrontmatterStripped(partsOf(lines, replacements)),
    linkDefinitionsOf(lines),
  );
}

export function etagsAgree(
  fetched: FetchedBody,
  body: PageMemberBody,
): boolean {
  return body.etag === null || body.etag === unquoted(fetched.etag);
}

function unquoted(etag: string): string {
  return etag.replace(/^"(.*)"$/, "$1");
}

function linesOf(content: string): string[] {
  return content.match(/[^\n]*\n|[^\n]+$/g) ?? [];
}

function appliedReplacementOf(
  replacement: PageReplacement,
  lineCount: number,
): RenderableReplacement[] {
  const { firstLine, lastLine } = replacement;
  const block = renderableBlockOf(replacement.block);
  if (lastLine > lineCount || block === null) return [];
  return [{ firstLine, lastLine, block }];
}

function renderableBlockOf(block: PageBlock): RenderableBlock | null {
  if (isChecklist(block)) return block;
  if (isSources(block)) return knownSourcesBlockOf(block);
  return null;
}

function isChecklist(block: PageBlock): block is PageChecklistBlock {
  return block.kind === "checklist";
}

function isSources(block: PageBlock): block is PageSourcesBlock {
  return block.kind === "sources";
}

function partOf(block: RenderableBlock): BodyPart {
  switch (block.kind) {
    case "checklist":
      return { kind: "checklist", block };
    case "sources":
      return { kind: "sources", block };
  }
}

function partsOf(
  lines: string[],
  replacements: RenderableReplacement[],
): BodyPart[] {
  const parts: BodyPart[] = [];
  let nextLine = 1;
  for (const { firstLine, lastLine, block } of replacements) {
    parts.push(markdownOf(lines, nextLine, firstLine - 1));
    parts.push(partOf(block));
    nextLine = lastLine + 1;
  }
  parts.push(markdownOf(lines, nextLine, lines.length));
  return parts.filter((part) => part.kind !== "markdown" || part.text !== "");
}

function markdownOf(lines: string[], first: number, last: number): BodyPart {
  return { kind: "markdown", text: lines.slice(first - 1, last).join("") };
}

function withLeadingFrontmatterStripped(parts: BodyPart[]): BodyPart[] {
  const [leading, ...rest] = parts;
  if (leading?.kind !== "markdown") return parts;
  const text = stripFrontmatter(leading.text);
  return text === "" ? rest : [{ kind: "markdown", text }, ...rest];
}

const LINK_REFERENCE_DEFINITION = /^ {0,3}\[(?!\^)[^\]]+\]:[ \t]*\S/;

function linkDefinitionsOf(lines: string[]): string[] {
  return lines
    .filter((line) => LINK_REFERENCE_DEFINITION.test(line))
    .map((line) => (line.endsWith("\n") ? line : `${line}\n`));
}

function withLinkDefinitionsInEveryPart(
  parts: BodyPart[],
  definitions: string[],
): BodyPart[] {
  return parts.map((part) => {
    if (part.kind !== "markdown") return part;
    const missing = definitions.filter(
      (definition) => !part.text.includes(definition),
    );
    if (missing.length === 0) return part;
    const separator = part.text.endsWith("\n") ? "\n" : "\n\n";
    return {
      kind: "markdown",
      text: `${part.text}${separator}${missing.join("")}`,
    };
  });
}
