import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import ts from "typescript";

export interface NamelessTitle {
  file: string;
  line: number;
  title: string;
}

export interface TestSource {
  file: string;
  source: string;
}

const TEST_FUNCTIONS = new Set(["it", "test", "describe"]);
const CASE_PLACEHOLDER = /%[sdifjoO#$]|\$[A-Za-z_]/;
const TEST_FILE = /\.(test|spec)\.[cm]?[jt]sx?$/;
const NOT_COLLECTED_BY_VITEST = new Set(["node_modules", "e2e", "tests"]);

function isTestFunction(expression: ts.Expression): boolean {
  if (ts.isIdentifier(expression)) return TEST_FUNCTIONS.has(expression.text);
  return (
    ts.isPropertyAccessExpression(expression) &&
    isTestFunction(expression.expression)
  );
}

function isEach(expression: ts.Expression): boolean {
  const each = ts.isTaggedTemplateExpression(expression)
    ? expression.tag
    : ts.isCallExpression(expression)
      ? expression.expression
      : undefined;
  return (
    each !== undefined &&
    ts.isPropertyAccessExpression(each) &&
    each.name.text === "each" &&
    isTestFunction(each.expression)
  );
}

function writtenText(title: ts.Expression): string | undefined {
  if (ts.isStringLiteral(title) || ts.isNoSubstitutionTemplateLiteral(title)) {
    return title.text;
  }
  if (ts.isTemplateExpression(title)) {
    return [title.head, ...title.templateSpans.map((span) => span.literal)]
      .map((part) => part.text)
      .join("");
  }
  return undefined;
}

function namesItsCase(title: ts.Expression): boolean {
  const text = writtenText(title);
  return text !== undefined && CASE_PLACEHOLDER.test(text);
}

export function titlesThatNameNoCase(
  file: string,
  source: string,
): NamelessTitle[] {
  const tree = ts.createSourceFile(
    file,
    source,
    ts.ScriptTarget.Latest,
    true,
    file.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
  );
  const nameless: NamelessTitle[] = [];
  const visit = (node: ts.Node): void => {
    if (ts.isCallExpression(node) && isEach(node.expression)) {
      const [title] = node.arguments;
      if (title !== undefined && !namesItsCase(title)) {
        nameless.push({
          file,
          line: tree.getLineAndCharacterOfPosition(title.getStart()).line + 1,
          title: writtenText(title) ?? title.getText(),
        });
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(tree);
  return nameless;
}

function testFilesUnder(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) {
      return NOT_COLLECTED_BY_VITEST.has(entry.name) ||
        entry.name.startsWith(".")
        ? []
        : testFilesUnder(path);
    }
    return TEST_FILE.test(entry.name) ? [path] : [];
  });
}

export function testSourcesOf(frontend: string): TestSource[] {
  return testFilesUnder(frontend).map((path) => ({
    file: relative(frontend, path),
    source: readFileSync(path, "utf8"),
  }));
}
