import { vi } from "vitest";
import * as fetchModule from "../api/fetch";
import type {
  DocType,
  DocTypeKey,
  DocTypeSet,
  SetPageDocument,
} from "../api/types";

export const TOPIC_RESEARCH_SET: DocTypeSet = {
  root: "manifest.md",
  documentSlots: ["findings/*.md"],
  assetSlots: [],
  presentation: "set-page",
  statusRamp: null,
};

export const TEST_RAMP = [
  "sketched",
  "inked",
  "lettered",
  "coloured",
  "printed",
] as const;

export function withTestRamp(declaration: DocTypeSet): DocTypeSet {
  return { ...declaration, statusRamp: [...TEST_RAMP] };
}

export type SetDeclarationsByType = Partial<Record<DocTypeKey, DocTypeSet>>;

export function typesDeclaring(declarations: SetDeclarationsByType): DocType[] {
  return Object.entries(declarations).map(([type, declaration]) => ({
    key: type as DocTypeKey,
    label: type,
    dirPath: null,
    inLifecycle: false,
    inKanban: false,
    virtual: false,
    set: declaration ?? null,
  }));
}

export function declareSets(declarations: SetDeclarationsByType) {
  return vi
    .spyOn(fetchModule, "fetchTypes")
    .mockResolvedValue(typesDeclaring(declarations));
}

export function declareNoSets() {
  return declareSets({});
}

export function declareSet(type: DocTypeKey, declaration: DocTypeSet) {
  return declareSets({ [type]: declaration });
}

export function serveSetViews(pages: Record<string, SetPageDocument>) {
  return vi
    .spyOn(fetchModule, "fetchSetView")
    .mockImplementation((view) =>
      view.href in pages
        ? Promise.resolve(pages[view.href])
        : Promise.reject(
            new fetchModule.FetchError(404, `GET ${view.href}: 404`),
          ),
    );
}
