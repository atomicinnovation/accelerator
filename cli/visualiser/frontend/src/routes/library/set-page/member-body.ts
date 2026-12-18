import { stripFrontmatter } from "../../../api/frontmatter-block";
import type {
  PageChecklistBlock,
  PageMemberBody,
  PageReplacement,
} from "../../../api/types";
import type { FetchedBody } from "../../../api/use-open-document";

export type BodyPart =
  | { kind: "markdown"; text: string }
  | { kind: "checklist"; block: PageChecklistBlock };

interface ChecklistReplacement {
  firstLine: number;
  lastLine: number;
  block: PageChecklistBlock;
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
): ChecklistReplacement[] {
  const { block, lastLine } = replacement;
  if (lastLine > lineCount || !isChecklist(block)) return [];
  return [{ ...replacement, block }];
}

function isChecklist(
  block: PageReplacement["block"],
): block is PageChecklistBlock {
  return block.kind === "checklist";
}

function partsOf(
  lines: string[],
  replacements: ChecklistReplacement[],
): BodyPart[] {
  const parts: BodyPart[] = [];
  let nextLine = 1;
  for (const { firstLine, lastLine, block } of replacements) {
    parts.push(markdownOf(lines, nextLine, firstLine - 1));
    parts.push({ kind: "checklist", block });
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
