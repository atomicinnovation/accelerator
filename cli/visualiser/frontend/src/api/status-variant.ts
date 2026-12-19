import type { ChipVariant } from "../components/Chip/Chip";
import { normaliseValue } from "./normalise-value";
import type { KnownStatusRamp } from "./use-status-ramp";

// These sets are a shared, doc-type-agnostic status lexicon (matching the
// prototype's StatusBadge) — they colour the status column of EVERY doc type,
// not just one. `resolved`/`monitoring` were added for the RCA status verbs
// (0110) but apply wherever those words appear; they are not RCA-private and
// should not be "cleaned up" as such.
const GREEN = new Set([
  "done",
  "complete",
  "accepted",
  "approved",
  "implemented",
  "final",
  "shipped",
  "resolved",
]);
const INDIGO = new Set([
  "inprogress",
  "reviewed",
  "ready",
  "active",
  "proposed",
  "live",
  "monitoring",
]);
const AMBER = new Set([
  "approvewithchanges",
  "approvewchanges",
  "review",
  "revised",
]);
const RED = new Set([
  "blocked",
  "rejected",
  "deprecated",
  "superseded",
  "abandoned",
]);

export const __SETS_FOR_TEST = [GREEN, INDIGO, AMBER, RED];

export function statusToVariant(value: unknown): ChipVariant {
  const key = normaliseValue(value);
  if (GREEN.has(key)) return "green";
  if (INDIGO.has(key)) return "indigo";
  if (AMBER.has(key)) return "amber";
  if (RED.has(key)) return "red";
  return "neutral";
}

const LIFECYCLE_STAGE_VARIANTS = [
  "lifecycle-stage-1",
  "lifecycle-stage-2",
  "lifecycle-stage-3",
  "lifecycle-stage-4",
  "lifecycle-stage-5",
] as const satisfies readonly ChipVariant[];

export function isLifecycleStage(stage: number): boolean {
  return (
    Number.isInteger(stage) &&
    stage >= 1 &&
    stage <= LIFECYCLE_STAGE_VARIANTS.length
  );
}

export function lifecycleStageVariant(stage: number): ChipVariant {
  if (!isLifecycleStage(stage)) return "neutral";
  return LIFECYCLE_STAGE_VARIANTS[stage - 1];
}

export function statusChipVariant(
  reading: KnownStatusRamp,
  status: unknown,
): ChipVariant {
  switch (reading.status) {
    case "none":
      return statusToVariant(status);
    case "declared": {
      const stage = stageOf(reading.ramp, status);
      return stage === null ? "neutral" : lifecycleStageVariant(stage);
    }
  }
}

function stageOf(ramp: readonly string[], status: unknown): number | null {
  const wanted = normaliseValue(status);
  const position = ramp.findIndex((step) => normaliseValue(step) === wanted);
  return position === -1 ? null : position + 1;
}
