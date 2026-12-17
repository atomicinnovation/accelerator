import type { DocTypeKey } from "./types";

export interface SetKey {
  type: DocTypeKey;
  setId: string;
}

export type LatchedDefault =
  | { latched: "pending" }
  | { latched: "member"; set: SetKey; path: string }
  | { latched: "none" };
