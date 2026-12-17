import { vi } from "vitest";
import * as fetchModule from "../api/fetch";
import type { DocTypeKey, DocTypeSet } from "../api/types";

export const TOPIC_RESEARCH_SET: DocTypeSet = {
  root: "manifest.md",
  documentSlots: ["findings/*.md"],
  assetSlots: [],
  presentation: "set-page",
  statusRamp: null,
};

export function declareNoSets() {
  return vi.spyOn(fetchModule, "fetchTypes").mockResolvedValue([]);
}

export function declareSet(type: DocTypeKey, declaration: DocTypeSet) {
  return vi.spyOn(fetchModule, "fetchTypes").mockResolvedValue([
    {
      key: type,
      label: type,
      dirPath: null,
      inLifecycle: false,
      inKanban: false,
      virtual: false,
      set: declaration,
    },
  ]);
}
