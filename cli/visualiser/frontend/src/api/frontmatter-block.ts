/** Strip a leading YAML frontmatter block (`---\n…\n---\n`) from the
 *  raw document content. The server returns the file verbatim, so
 *  markdown parsers would otherwise render the closing `---` as a
 *  horizontal rule and the title line as a setext heading. The
 *  frontmatter is already surfaced via the FrontmatterTable above the
 *  body. */
const FRONTMATTER_RE = /^---\r?\n[\s\S]*?\r?\n---\r?\n?/;
export function stripFrontmatter(content: string): string {
  return content.replace(FRONTMATTER_RE, "");
}
