import { dirname } from "node:path";
import { describe, expect, it } from "vitest";
import { testSourcesOf, titlesThatNameNoCase } from "./parametrised-titles";

const FRONTEND = dirname(import.meta.dirname);

function namelessTitlesIn(source: string) {
  return titlesThatNameNoCase("sample.test.ts", source).map(
    ({ title }) => title,
  );
}

describe("a parametrised title that names no case", () => {
  it.each([
    'it.each([1, 2])("adds", (n) => {});',
    'test.each([1, 2])("adds", (n) => {});',
    'describe.each([1, 2])("adding", (n) => {});',
    'it.skip.each([1, 2])("adds", (n) => {});',
    'it.concurrent.each([[1, 2]])("adds", (a, b) => {});',
    'it.each([1, 2])("adds 100%%", (n) => {});',
    "it.each([1, 2])(`adds`, (n) => {});",
    `it.each\`\n  n\n  \${1}\n\`("adds", ({ n }) => {});`,
  ])("is found in %s", (source) => {
    expect(namelessTitlesIn(source)).toHaveLength(1);
  });

  it("is found when the title is not written out", () => {
    expect(namelessTitlesIn("it.each([1, 2])(title, (n) => {});")).toEqual([
      "title",
    ]);
  });

  it("is reported with its line", () => {
    const source = '\n\nit.each([1, 2])("adds", (n) => {});';

    expect(titlesThatNameNoCase("sample.test.ts", source)).toEqual([
      { file: "sample.test.ts", line: 3, title: "adds" },
    ]);
  });
});

describe("a parametrised title that names its case", () => {
  it.each([
    'it.each(["a"])("reads %s", (s) => {});',
    'it.each([1])("reads %d", (n) => {});',
    'it.each([1])("reads %i", (n) => {});',
    'it.each([1.5])("reads %f", (n) => {});',
    'it.each([{}])("reads %j", (o) => {});',
    'it.each([{}])("reads %o", (o) => {});',
    'it.each([{}])("reads %O", (o) => {});',
    'it.each([1])("reads case %#", (n) => {});',
    'it.each([1])("reads case %$", (n) => {});',
    'it.each([{ n: 1 }])("reads $n", ({ n }) => {});',
    'it.each([{ a: { n: 1 } }])("reads $a.n", ({ a }) => {});',
    `it.each([1])(\`reads \${prefix} %s\`, (n) => {});`,
    `it.each\`\n  n\n  \${1}\n\`("reads $n", ({ n }) => {});`,
    'it("is not parametrised", () => {});',
    'list.each([1])("is not a test", (n) => {});',
  ])("is accepted in %s", (source) => {
    expect(namelessTitlesIn(source)).toEqual([]);
  });
});

it("every parametrised test in the frontend names its case", () => {
  const sources = testSourcesOf(FRONTEND);

  expect(sources.length).toBeGreaterThan(0);
  expect(
    sources.flatMap(({ file, source }) => titlesThatNameNoCase(file, source)),
  ).toEqual([]);
});
