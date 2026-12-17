import { act, renderHook } from "@testing-library/react";
import { StrictMode } from "react";
import { describe, expect, it } from "vitest";
import { documentInSet, pagedNotesSet } from "../test/notes-set";
import type { CacheStanding } from "./cache-standing";
import contract from "./testing/server-contract.json";
import type { SetPageDocument } from "./types";
import {
  type LatchedDefault,
  useDefaultMemberLatch,
} from "./use-default-member-latch";
import type { SetPageLookup } from "./use-set-page";

const PAGE = contract.topicPage as SetPageDocument;
const SET_A = pagedNotesSet("a", [documentInSet("brief.md")]);
const SET_B = pagedNotesSet("b", [documentInSet("brief.md")]);

function presented(
  defaultMember: string | null,
  pageStanding: CacheStanding = "current",
  overrides: Partial<Extract<SetPageLookup, { status: "presented" }>> = {},
): SetPageLookup {
  return {
    status: "presented",
    set: SET_A,
    page: { ...PAGE, defaultMember },
    memberPath: null,
    setStanding: "current",
    pageStanding,
    ...overrides,
  };
}

function inSetB(defaultMember: string): SetPageLookup {
  return { ...presented(defaultMember), set: SET_B } as SetPageLookup;
}

function latchedTo(path: string, setId = "a"): LatchedDefault {
  return { latched: "member", set: { type: "notes", setId }, path };
}

const PENDING: LatchedDefault = { latched: "pending" };

describe.each([
  ["", false],
  [" under StrictMode", true],
])("useDefaultMemberLatch%s", (_, strict) => {
  function renderLatch(initial: SetPageLookup) {
    const seen: LatchedDefault[] = [];
    const hook = renderHook(
      ({ lookup }: { lookup: SetPageLookup }) => {
        const latch = useDefaultMemberLatch(lookup);
        seen.push(latch.latchedDefault);
        return latch;
      },
      {
        initialProps: { lookup: initial },
        wrapper: strict ? StrictMode : undefined,
      },
    );
    const show = (lookup: SetPageLookup) => {
      seen.length = 0;
      hook.rerender({ lookup });
      return seen;
    };
    return { ...hook, show };
  }

  it("latches a current page's default and holds it across a view naming another", () => {
    const { result, show } = renderLatch(presented("synthesis.md"));
    expect(result.current.latchedDefault).toEqual(latchedTo("synthesis.md"));

    show(presented("brief.md"));

    expect(result.current.latchedDefault).toEqual(latchedTo("synthesis.md"));
  });

  it("stays pending while the page is invalidated, and latches once the refetch lands", () => {
    const { result, show } = renderLatch(presented("brief.md", "awaiting"));
    expect(result.current.latchedDefault).toEqual(PENDING);

    show(presented("synthesis.md"));

    expect(result.current.latchedDefault).toEqual(latchedTo("synthesis.md"));
  });

  it("reads none for a current page naming no default, and opens a default a later page names", () => {
    const { result, show } = renderLatch(presented(null));
    expect(result.current.latchedDefault).toEqual({ latched: "none" });

    show(presented("brief.md"));

    expect(result.current.latchedDefault).toEqual(latchedTo("brief.md"));
  });

  it("lets go on release, and latches the next current page's default", () => {
    const { result, show } = renderLatch(presented("synthesis.md"));
    show(presented("brief.md"));

    act(() => result.current.release());

    expect(result.current.latchedDefault).toEqual(latchedTo("brief.md"));
  });

  it("lets go on a member path, and latches again back on the set URL in the first render", () => {
    const { show } = renderLatch(presented("synthesis.md"));
    show(presented("brief.md", "current", { memberPath: "outline.md" }));

    const seen = show(presented("brief.md"));

    expect(seen[0]).toEqual(latchedTo("brief.md"));
  });

  it("never carries one set's default into the first render of another set", () => {
    const { show } = renderLatch(presented("synthesis.md"));

    const seen = show(inSetB("brief.md"));

    expect(seen[0]).toEqual(latchedTo("brief.md", "b"));
  });

  it("lets go of another set's default, and latches A's current default on returning", () => {
    const { show } = renderLatch(presented("synthesis.md"));
    show(inSetB("brief.md"));

    const seen = show(presented("outline.md"));

    expect(seen[0]).toEqual(latchedTo("outline.md"));
  });

  it("reads pending for a resolving lookup", () => {
    const { result } = renderLatch({ status: "resolving" });

    expect(result.current.latchedDefault).toEqual(PENDING);
  });
});
