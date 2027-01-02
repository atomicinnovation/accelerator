import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MarkdownRenderer } from "../../../components/MarkdownRenderer/MarkdownRenderer";
import { MemberBody, type MemberFile } from "./MemberBody";
import type { BodyPart } from "./member-body";

const resolving = vi.hoisted(() => ({
  resolver: () => ({ kind: "pending" }),
  pattern: /\[\[(.+?)\]\]/g,
  bareIdPattern: /\b[A-Z]+-\d+\b/g,
}));

vi.mock("../../../api/use-wiki-link-resolver", () => ({
  useWikiLinkResolver: () => resolving,
}));

vi.mock("../../../components/MarkdownRenderer/MarkdownRenderer", () => ({
  MarkdownRenderer: vi.fn(({ content }: { content: string }) => (
    <div>{content}</div>
  )),
}));

const PARTS: BodyPart[] = [{ kind: "markdown", text: "A long finding.\n" }];

function fileOf(): MemberFile {
  return { frontmatter: {}, frontmatterState: "absent" };
}

describe("MemberBody", () => {
  it("does not render the markdown again while its parts stay the same", () => {
    const body = { composed: "parts", content: "", parts: PARTS } as const;
    const { rerender } = render(
      <MemberBody file={fileOf()} unreadable={null} body={body} />,
    );
    const rendersAfterFirst = vi.mocked(MarkdownRenderer).mock.calls.length;

    rerender(
      <MemberBody file={fileOf()} unreadable={null} body={{ ...body }} />,
    );

    expect(vi.mocked(MarkdownRenderer).mock.calls.length).toBe(
      rendersAfterFirst,
    );
  });
});
