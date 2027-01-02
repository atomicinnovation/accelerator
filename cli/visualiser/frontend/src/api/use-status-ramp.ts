import type { DocTypeKey } from "./types";
import { useSetDeclarations } from "./use-set-declarations";

export type KnownStatusRamp =
  | { status: "declared"; ramp: readonly string[] }
  | { status: "none" };

export type StatusRampReading = { status: "pending" } | KnownStatusRamp;

export function useStatusRamp(type: DocTypeKey | undefined): StatusRampReading {
  const declarations = useSetDeclarations();
  switch (declarations.status) {
    case "pending":
      return { status: "pending" };
    case "unreadable":
      return { status: "none" };
    case "known": {
      const ramp = type && declarations.setDeclarationOf(type)?.statusRamp;
      return ramp ? { status: "declared", ramp } : { status: "none" };
    }
  }
}
