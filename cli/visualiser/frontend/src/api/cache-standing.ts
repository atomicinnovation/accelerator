import type { UseQueryResult } from "@tanstack/react-query";

export type CacheStanding = "current" | "awaiting" | "failed";

export function standingOf(
  query: Pick<
    UseQueryResult,
    "isEnabled" | "isStale" | "status" | "fetchStatus"
  >,
): CacheStanding {
  if (query.isEnabled && query.status === "success" && !query.isStale) {
    return "current";
  }
  if (query.status === "error" && query.fetchStatus === "idle") {
    return "failed";
  }
  return "awaiting";
}

export function isSettled(standing: CacheStanding): boolean {
  return standing !== "awaiting";
}
