import { renderHook } from "@testing-library/react";
import { StrictMode } from "react";
import { describe, expect, it } from "vitest";
import {
  type MemberEvidence,
  type MemberPresence,
  type MemberSighting,
  sightingOf,
  useMemberPresence,
} from "./use-member-presence";

function evidence(overrides: Partial<MemberEvidence> = {}): MemberEvidence {
  return {
    setStanding: "current",
    listedInSet: true,
    bodyStanding: "current",
    bodyGoneFromServer: false,
    ...overrides,
  };
}

describe("sightingOf", () => {
  it.each<[string, Partial<MemberEvidence>, MemberSighting]>([
    ["a listed member whose body was served", {}, "listed"],
    [
      "a listed member whose body failed but is not gone",
      { bodyStanding: "failed" },
      "listed",
    ],
    [
      "an unlisted path once the set is current",
      { listedInSet: false, bodyStanding: "awaiting" },
      "unlisted",
    ],
    [
      "an unlisted path once the set request failed",
      { setStanding: "failed", listedInSet: false, bodyStanding: "awaiting" },
      "unlisted",
    ],
    [
      "a listed member whose body is gone, both settled",
      { bodyStanding: "failed", bodyGoneFromServer: true },
      "unlisted",
    ],
    [
      "a listed member whose body is gone while the set is awaiting",
      {
        setStanding: "awaiting",
        bodyStanding: "failed",
        bodyGoneFromServer: true,
      },
      "unsettled",
    ],
    [
      "an unlisted path while the set is awaiting",
      { setStanding: "awaiting", listedInSet: false },
      "unsettled",
    ],
    [
      "a listed member whose body is awaiting",
      { bodyStanding: "awaiting" },
      "unsettled",
    ],
    [
      "a body awaiting its refetch over a prior 404",
      { bodyStanding: "awaiting", bodyGoneFromServer: true },
      "unsettled",
    ],
    [
      "a body just served beside a failed set request",
      { setStanding: "failed", listedInSet: false },
      "listed",
    ],
  ])("sights %s as %s", (_, overrides, sighting) => {
    expect(sightingOf(evidence(overrides))).toBe(sighting);
  });
});

interface Reading {
  openMember: string | null;
  sighting: MemberSighting;
}

describe.each([
  ["", false],
  [" under StrictMode", true],
])("useMemberPresence%s", (_, strict) => {
  function renderPresence(initial: Reading) {
    const seen: MemberPresence[] = [];
    const hook = renderHook(
      ({ openMember, sighting }: Reading) => {
        const presence = useMemberPresence(openMember, sighting);
        seen.push(presence);
        return presence;
      },
      {
        initialProps: initial,
        wrapper: strict ? StrictMode : undefined,
      },
    );
    const show = (reading: Reading) => {
      seen.length = 0;
      hook.rerender(reading);
      return seen;
    };
    return { ...hook, show };
  }

  const A = "meta/notes/a/brief.md";
  const B = "meta/notes/b/brief.md";
  const A_OUTLINE = "meta/notes/a/outline.md";

  function removedAt(member: string) {
    const rendered = renderPresence({ openMember: member, sighting: "listed" });
    rendered.show({ openMember: member, sighting: "unlisted" });
    expect(rendered.result.current).toBe("removed");
    return rendered;
  }

  it.each<[MemberSighting, MemberPresence]>([
    ["unsettled", "unseen"],
    ["listed", "present"],
    ["unlisted", "absent"],
  ])("reads an unseen member sighted %s as %s", (sighting, presence) => {
    const { result } = renderPresence({ openMember: A, sighting });
    expect(result.current).toBe(presence);
  });

  it("reads a present member sighted unlisted as removed", () => {
    removedAt(A);
  });

  it("reads a removed member sighted listed again as present", () => {
    const { show } = removedAt(A);
    expect(show({ openMember: A, sighting: "listed" })).not.toContain(
      "removed",
    );
  });

  it("reads an absent path that is then created as present", () => {
    const { result, show } = renderPresence({
      openMember: A,
      sighting: "unlisted",
    });
    expect(result.current).toBe("absent");

    show({ openMember: A, sighting: "listed" });

    expect(result.current).toBe("present");
  });

  it("reads an absent path sighted unlisted again as absent, never removed", () => {
    const { result, show } = renderPresence({
      openMember: A,
      sighting: "unlisted",
    });

    show({ openMember: A, sighting: "unlisted" });

    expect(result.current).toBe("absent");
  });

  it.each<MemberPresence>([
    "present",
    "absent",
  ])("leaves a %s member unchanged by an unsettled sighting", (presence) => {
    const sighting = presence === "present" ? "listed" : "unlisted";
    const { result, show } = renderPresence({ openMember: A, sighting });

    show({ openMember: A, sighting: "unsettled" });

    expect(result.current).toBe(presence);
  });

  it("leaves a removed member unchanged by an unsettled sighting", () => {
    const { result, show } = removedAt(A);

    show({ openMember: A, sighting: "unsettled" });

    expect(result.current).toBe("removed");
  });

  it("reads no open member as unseen", () => {
    const { show } = removedAt(A);

    expect(show({ openMember: null, sighting: "listed" })).toEqual(
      expect.not.arrayContaining(["removed", "present"]),
    );
  });

  it.each([
    ["in the same set", A_OUTLINE],
    ["sharing its set-relative path in another set", B],
  ])("reads another member %s, sighted listed, as present from its first render", (_, other) => {
    const { show } = removedAt(A);

    const seen = show({ openMember: other, sighting: "listed" });

    expect(seen).not.toContain("removed");
    expect(seen.at(-1)).toBe("present");
  });

  it.each([
    ["in the same set", A_OUTLINE],
    ["sharing its set-relative path in another set", B],
  ])("reads another member %s as unseen while unsettled and absent once unlisted", (_, other) => {
    const { show } = removedAt(A);

    const unsettled = show({ openMember: other, sighting: "unsettled" });
    expect(unsettled).not.toContain("removed");
    expect(unsettled.at(-1)).toBe("unseen");
    const seen = show({ openMember: other, sighting: "unlisted" });

    expect(seen).not.toContain("removed");
    expect(seen.at(-1)).toBe("absent");
  });
});
