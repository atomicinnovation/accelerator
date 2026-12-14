import { describe, expect, it } from "vitest";
import type {
  AssetInSet,
  DocType,
  DocTypeSet,
  DocumentInSet,
  SetResponse,
  SetSummary,
  ViewLink,
} from "../types";
import contract from "./server-contract.json";

const setResponseKeys: Record<keyof SetResponse, true> = {
  set: true,
  root: true,
  members: true,
};
const setSummaryKeys: Record<keyof SetSummary, true> = {
  type: true,
  id: true,
  directory: true,
  presentation: true,
  views: true,
};
const viewLinkKeys: Record<keyof ViewLink, true> = {
  name: true,
  href: true,
};
const documentKeys: Record<keyof DocumentInSet, true> = {
  kind: true,
  setRelativePath: true,
  title: true,
  frontmatter: true,
  frontmatterState: true,
  mtimeMs: true,
  etag: true,
};
const assetKeys: Record<keyof AssetInSet, true> = {
  kind: true,
  setRelativePath: true,
  size: true,
  mtimeMs: true,
};
const docTypeKeys: Record<keyof DocType, true> = {
  key: true,
  label: true,
  dirPath: true,
  inLifecycle: true,
  inKanban: true,
  virtual: true,
  count: true,
  set: true,
};
const docTypeSetKeys: Record<keyof DocTypeSet, true> = {
  root: true,
  documentSlots: true,
  assetSlots: true,
  presentation: true,
};

const keysOf = (value: object) => Object.keys(value).sort();

describe("the server contract fixture", () => {
  it("serves sets in the frontend's set types", () => {
    for (const set of [contract.documentSet, contract.assetSet]) {
      expect(keysOf(set)).toEqual(keysOf(setResponseKeys));
      expect(keysOf(set.set)).toEqual(keysOf(setSummaryKeys));
      expect(keysOf(set.root)).toEqual(keysOf(documentKeys));
      expect(set.root.kind).toBe("document");
    }
    expect(contract.documentSet.members.map(keysOf)).toEqual([
      keysOf(documentKeys),
    ]);
    expect(contract.assetSet.members.map(keysOf)).toEqual([keysOf(assetKeys)]);
    expect(contract.assetSet.members.map((member) => member.kind)).toEqual([
      "asset",
    ]);
  });

  it("links a set to its views", () => {
    expect(contract.documentSet.set.views.map(keysOf)).toEqual([
      keysOf(viewLinkKeys),
    ]);
    expect(contract.assetSet.set.views).toEqual([]);
  });

  it("serves doc types in the frontend's doc type types", () => {
    const types = contract.types.types;
    expect([...new Set(types.flatMap(keysOf))].sort()).toEqual(
      keysOf(docTypeKeys),
    );
    const sets = types.flatMap((type) => (type.set ? [type.set] : []));
    expect(sets.length).toBeGreaterThan(0);
    for (const set of sets) {
      expect(keysOf(set)).toEqual(keysOf(docTypeSetKeys));
    }
  });
});
