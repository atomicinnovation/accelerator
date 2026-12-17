import { useState } from "react";
import { type CacheStanding, isSettled } from "./cache-standing";

export type MemberSighting = "unsettled" | "listed" | "unlisted";

export interface MemberEvidence {
  setStanding: CacheStanding;
  listedInSet: boolean;
  bodyStanding: CacheStanding;
  bodyGoneFromServer: boolean;
}

export function sightingOf(evidence: MemberEvidence): MemberSighting {
  const { setStanding, listedInSet, bodyStanding, bodyGoneFromServer } =
    evidence;
  if (setStanding === "failed" && bodyStanding === "current") return "listed";
  if (!isSettled(setStanding)) return "unsettled";
  if (!listedInSet) return "unlisted";
  if (!isSettled(bodyStanding)) return "unsettled";
  return bodyGoneFromServer ? "unlisted" : "listed";
}

export type MemberPresence = "unseen" | "present" | "absent" | "removed";

interface HeldPresence {
  openMember: string;
  presence: MemberPresence;
}

export function useMemberPresence(
  openMember: string | null,
  sighting: MemberSighting,
): MemberPresence {
  const [held, setHeld] = useState<HeldPresence | null>(null);
  const next = nextHeldPresence(held, openMember, sighting);
  if (next !== held) setHeld(next);
  return next?.presence ?? "unseen";
}

function nextHeldPresence(
  held: HeldPresence | null,
  openMember: string | null,
  sighting: MemberSighting,
): HeldPresence | null {
  if (openMember === null) return null;
  const from = held?.openMember === openMember ? held.presence : "unseen";
  const to = presenceAfter(from, sighting);
  if (held?.openMember === openMember && held.presence === to) return held;
  return { openMember, presence: to };
}

function presenceAfter(
  presence: MemberPresence,
  sighting: MemberSighting,
): MemberPresence {
  switch (sighting) {
    case "unsettled":
      return presence;
    case "listed":
      return "present";
    case "unlisted":
      return presence === "present" || presence === "removed"
        ? "removed"
        : "absent";
  }
}
