import { useCallback, useState } from "react";
import type { DocTypeKey } from "./types";
import type { SetPageLookup } from "./use-set-page";

export interface SetKey {
  type: DocTypeKey;
  setId: string;
}

export type LatchedDefault =
  | { latched: "pending" }
  | { latched: "member"; set: SetKey; path: string }
  | { latched: "none" };

export interface DefaultMemberLatch {
  latchedDefault: LatchedDefault;
  release: () => void;
}

type HeldDefault = Extract<LatchedDefault, { latched: "member" }> | null;

type PresentedLookup = Extract<SetPageLookup, { status: "presented" }>;

export function useDefaultMemberLatch(
  lookup: SetPageLookup,
): DefaultMemberLatch {
  const [held, setHeld] = useState<HeldDefault>(null);
  const next = nextHeldDefault(held, lookup);
  if (next !== held) setHeld(next);
  const release = useCallback(() => setHeld(null), []);
  return { latchedDefault: readingOf(next, lookup), release };
}

function nextHeldDefault(
  held: HeldDefault,
  lookup: SetPageLookup,
): HeldDefault {
  if (lookup.status !== "presented") return held;
  if (lookup.memberPath !== null) return null;
  if (held !== null && isHeldFor(held, lookup)) return held;
  const { defaultMember } = lookup.page;
  if (lookup.pageStanding === "current" && defaultMember !== null) {
    return { latched: "member", set: setKeyOf(lookup), path: defaultMember };
  }
  return null;
}

function readingOf(held: HeldDefault, lookup: SetPageLookup): LatchedDefault {
  if (lookup.status !== "presented" || lookup.memberPath !== null) {
    return { latched: "pending" };
  }
  if (held !== null) return held;
  if (lookup.pageStanding === "current" && lookup.page.defaultMember === null) {
    return { latched: "none" };
  }
  return { latched: "pending" };
}

function setKeyOf(lookup: PresentedLookup): SetKey {
  return { type: lookup.set.set.type, setId: lookup.set.set.id };
}

function isHeldFor(
  held: NonNullable<HeldDefault>,
  lookup: PresentedLookup,
): boolean {
  const set = setKeyOf(lookup);
  return held.set.type === set.type && held.set.setId === set.setId;
}
