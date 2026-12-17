import { renderHook } from "@testing-library/react";
import { StrictMode } from "react";
import { describe, expect, it } from "vitest";
import type { CacheStanding } from "../../../api/cache-standing";
import type {
  PageChecklistBlock,
  PageMemberPresentation,
} from "../../../api/types";
import type {
  FetchedBody,
  MemberBodyReading,
} from "../../../api/use-open-document";
import {
  type ComposedBody,
  type MemberBodyPage,
  useMemberBody,
} from "./use-member-body";

const OUTLINE_A = "meta/notes/a/outline.md";
const OUTLINE_B = "meta/notes/b/outline.md";
const FINDING_A = "meta/notes/a/findings/01-plan-web.md";

const CHECKLIST: PageChecklistBlock = {
  kind: "checklist",
  summary: null,
  groups: [{ heading: "Round 1", items: [] }],
};

const OUTLINE_CONTENT = "---\ntitle: Outline\n---\nintro\n- [ ] item\n";
const EDITED_OUTLINE_CONTENT =
  "---\ntitle: Outline\n---\nintro, edited\n- [x] item\n";

function fetched(content: string, etag: string): FetchedBody {
  return { content, etag: `"${etag}"` };
}

function reading(
  body: FetchedBody | undefined,
  standing: CacheStanding = "current",
): MemberBodyReading {
  return { fetched: body, standing };
}

function outlineShown(etag: string): PageMemberPresentation {
  return {
    path: "outline.md",
    title: null,
    marks: [],
    notes: [],
    body: {
      replacements: [{ firstLine: 5, lastLine: 5, block: CHECKLIST }],
      unreadable: null,
      etag,
    },
  };
}

const FINDING_SHOWN: PageMemberPresentation = {
  path: "findings/01-plan-web.md",
  title: null,
  marks: [],
  notes: [],
  body: { replacements: [], unreadable: null, etag: "finding" },
};

function presented(
  presentation: PageMemberPresentation | undefined,
  pageStanding: CacheStanding = "current",
): MemberBodyPage {
  return { page: "presented", presentation, pageStanding };
}

interface Props {
  openMember: string | null;
  body: MemberBodyReading;
  page: MemberBodyPage;
}

function renderMemberBody(initialProps: Props) {
  const seen: ComposedBody[] = [];
  const hook = renderHook(
    ({ openMember, body, page }: Props) => {
      const composed = useMemberBody(openMember, body, page);
      seen.push(composed);
      return composed;
    },
    { initialProps, wrapper: StrictMode },
  );
  return { ...hook, seen };
}

function hasChecklist(composed: ComposedBody): boolean {
  return (
    composed.composed === "parts" &&
    composed.parts.some((part) => part.kind === "checklist")
  );
}

function plainMarkdown(text: string): ComposedBody {
  return {
    composed: "parts",
    content: expect.any(String),
    parts: [{ kind: "markdown", text }],
  } as ComposedBody;
}

const AGREED_OUTLINE: Props = {
  openMember: OUTLINE_A,
  body: reading(fetched(OUTLINE_CONTENT, "v1")),
  page: presented(outlineShown("v1")),
};

describe("useMemberBody", () => {
  it("composes the checklist in place of the lines the view replaces", () => {
    const { result } = renderMemberBody(AGREED_OUTLINE);

    expect(result.current).toEqual({
      composed: "parts",
      content: OUTLINE_CONTENT,
      parts: [
        { kind: "markdown", text: "intro\n" },
        { kind: "checklist", block: CHECKLIST },
      ],
    });
  });

  it("keeps the checklist at every render when the body is refetched before the view", () => {
    const { rerender, seen, result } = renderMemberBody(AGREED_OUTLINE);

    rerender({
      ...AGREED_OUTLINE,
      body: reading(fetched(EDITED_OUTLINE_CONTENT, "v2")),
      page: presented(outlineShown("v1"), "awaiting"),
    });
    rerender({
      ...AGREED_OUTLINE,
      body: reading(fetched(EDITED_OUTLINE_CONTENT, "v2")),
      page: presented(outlineShown("v2")),
    });

    expect(seen.every(hasChecklist)).toBe(true);
    expect(result.current).toMatchObject({ content: EDITED_OUTLINE_CONTENT });
  });

  it("keeps the checklist at every render when the view is refetched before the body", () => {
    const { rerender, seen, result } = renderMemberBody(AGREED_OUTLINE);

    rerender({
      ...AGREED_OUTLINE,
      body: reading(fetched(OUTLINE_CONTENT, "v1"), "awaiting"),
      page: presented(outlineShown("v2")),
    });
    rerender({
      ...AGREED_OUTLINE,
      body: reading(fetched(EDITED_OUTLINE_CONTENT, "v2")),
      page: presented(outlineShown("v2")),
    });

    expect(seen.every(hasChecklist)).toBe(true);
    expect(result.current).toMatchObject({ content: EDITED_OUTLINE_CONTENT });
  });

  it("keeps the same parts while a composition is held", () => {
    const { rerender, result } = renderMemberBody(AGREED_OUTLINE);
    const held = result.current;

    rerender({
      ...AGREED_OUTLINE,
      body: reading(fetched(EDITED_OUTLINE_CONTENT, "v2"), "current"),
      page: presented(outlineShown("v1"), "awaiting"),
    });

    expect(result.current).toBe(held);
  });

  it("shows plain markdown once both settle with different etags", () => {
    const { rerender, result } = renderMemberBody(AGREED_OUTLINE);

    rerender({
      ...AGREED_OUTLINE,
      body: reading(fetched(EDITED_OUTLINE_CONTENT, "v2")),
      page: presented(outlineShown("v1")),
    });

    expect(result.current).toEqual(
      plainMarkdown("intro, edited\n- [x] item\n"),
    );
  });

  it("shows plain markdown with its frontmatter stripped on a first load whose etags disagree", () => {
    const { result } = renderMemberBody({
      ...AGREED_OUTLINE,
      page: presented(outlineShown("v0"), "awaiting"),
    });

    expect(result.current).toEqual(plainMarkdown("intro\n- [ ] item\n"));
  });

  it("never shows the outline's checklist under a finding opened while the view refetches", () => {
    const { rerender, seen } = renderMemberBody(AGREED_OUTLINE);
    const outlineRenders = seen.length;

    rerender({
      openMember: FINDING_A,
      body: reading(undefined, "awaiting"),
      page: presented(FINDING_SHOWN, "awaiting"),
    });
    rerender({
      openMember: FINDING_A,
      body: reading(fetched("---\ntitle: F\n---\nA finding.\n", "finding")),
      page: presented(FINDING_SHOWN, "awaiting"),
    });

    const findingRenders = seen.slice(outlineRenders);
    expect(findingRenders.some(hasChecklist)).toBe(false);
    expect(findingRenders.at(-1)).toEqual(plainMarkdown("A finding.\n"));
  });

  it("never shows one set's checklist under another set's outline", () => {
    const { rerender, seen } = renderMemberBody(AGREED_OUTLINE);
    const firstSetRenders = seen.length;

    rerender({
      openMember: OUTLINE_B,
      body: reading(undefined, "awaiting"),
      page: presented(outlineShown("b1"), "awaiting"),
    });
    rerender({
      openMember: OUTLINE_B,
      body: reading(fetched(EDITED_OUTLINE_CONTENT, "b2")),
      page: presented(outlineShown("b1"), "awaiting"),
    });

    expect(seen.slice(firstSetRenders).some(hasChecklist)).toBe(false);
  });

  it("is loading while the body is awaited with nothing cached", () => {
    const { result } = renderMemberBody({
      ...AGREED_OUTLINE,
      body: reading(undefined, "awaiting"),
    });

    expect(result.current).toEqual({ composed: "awaiting" });
  });

  it("is unreadable when the body request fails with nothing cached", () => {
    const { result } = renderMemberBody({
      ...AGREED_OUTLINE,
      body: reading(undefined, "failed"),
    });

    expect(result.current).toEqual({ composed: "unreadable" });
  });

  it("keeps a held checklist when the body refetch fails", () => {
    const { rerender, result } = renderMemberBody(AGREED_OUTLINE);

    rerender({
      ...AGREED_OUTLINE,
      body: reading(fetched(OUTLINE_CONTENT, "v1"), "failed"),
    });

    expect(hasChecklist(result.current)).toBe(true);
  });

  it("keeps the checklist when the view refetch fails while the etags still agree", () => {
    const { rerender, result } = renderMemberBody(AGREED_OUTLINE);

    rerender({
      ...AGREED_OUTLINE,
      page: presented(outlineShown("v1"), "failed"),
    });

    expect(hasChecklist(result.current)).toBe(true);
  });

  it("shows plain markdown with its frontmatter stripped on a set with no view", () => {
    const { result } = renderMemberBody({
      ...AGREED_OUTLINE,
      page: { page: "none" },
    });

    expect(result.current).toEqual(plainMarkdown("intro\n- [ ] item\n"));
  });

  it("shows plain markdown for a member the view does not present", () => {
    const { result } = renderMemberBody({
      ...AGREED_OUTLINE,
      page: presented(undefined),
    });

    expect(result.current).toEqual(plainMarkdown("intro\n- [ ] item\n"));
  });
});
