import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, sep } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  type FixtureScope,
  guardFixtures,
  releaseFixtures,
  removeRuntimeSets,
  restoreFixtures,
  snapshotFixtures,
} from "./fixture-snapshot";

const WORK_ITEM = join("work", "0001-x.md");
const RESEARCH_SET = join("research", "topics", "a", "manifest.md");
const INVENTORY = join(
  "research",
  "design-inventories",
  "2026-01-01-a",
  "inventory.md",
);

let metaDir: string;
let metaRoot: FixtureScope;

function writeFixture(file: string, content: string): void {
  mkdirSync(dirname(join(metaDir, file)), { recursive: true });
  writeFileSync(join(metaDir, file), content);
}

function readFixture(file: string): string {
  return readFileSync(join(metaDir, file), "utf-8");
}

beforeEach(() => {
  metaDir = mkdtempSync(join(tmpdir(), "fixture-snapshot-"));
  metaRoot = { fixtures: "meta-root", directory: metaDir };
  writeFixture(WORK_ITEM, "original work item");
  writeFixture(RESEARCH_SET, "original research set");
  writeFixture(INVENTORY, "original inventory");
});

afterEach(() => {
  rmSync(metaDir, { recursive: true, force: true });
});

describe("restoreFixtures", () => {
  it("puts back every edited fixture a snapshot holds", () => {
    const snapshot = snapshotFixtures(metaRoot);
    writeFixture(WORK_ITEM, "edited");
    writeFixture(RESEARCH_SET, "edited");
    writeFixture(INVENTORY, "edited");

    restoreFixtures(metaRoot, snapshot);

    expect(readFixture(WORK_ITEM)).toBe("original work item");
    expect(readFixture(RESEARCH_SET)).toBe("original research set");
    expect(readFixture(INVENTORY)).toBe("original inventory");
  });

  it("rejects a snapshot naming a file that is not an editable fixture, writing nothing", () => {
    writeFixture(WORK_ITEM, "edited");
    const staleSnapshot = {
      [WORK_ITEM]: "original work item",
      "0001-x.md": "from an older snapshot layout",
    };

    expect(() => restoreFixtures(metaRoot, staleSnapshot)).toThrow(
      /0001-x\.md/,
    );
    expect(readFixture(WORK_ITEM)).toBe("edited");
    expect(existsSync(join(metaDir, "0001-x.md"))).toBe(false);
  });
});

describe("restoreFixtures for a topic-research set's members", () => {
  const NESTED_MEMBER = join(
    "research",
    "topics",
    "a",
    "findings",
    "01-x.levels",
    "1.md",
  );

  it("recreates a nested member deleted after the snapshot", () => {
    writeFixture(NESTED_MEMBER, "a level note");
    const snapshot = snapshotFixtures(metaRoot);
    rmSync(join(metaDir, "research", "topics", "a", "findings"), {
      recursive: true,
    });

    restoreFixtures(metaRoot, snapshot);

    expect(readFixture(NESTED_MEMBER)).toBe("a level note");
  });

  it("refuses a member path that climbs out of its set, writing nothing", () => {
    const escaping = ["research", "topics", "a", "..", "..", "escaped.md"].join(
      sep,
    );

    expect(() => restoreFixtures(metaRoot, { [escaping]: "x" })).toThrow(
      /not editable/,
    );
    expect(existsSync(join(metaDir, "research", "escaped.md"))).toBe(false);
  });

  it("leaves runtime sets out of the snapshot", () => {
    writeFixture(
      join("research", "topics", "e2e-runtime-x", "manifest.md"),
      "x",
    );

    expect(Object.keys(snapshotFixtures(metaRoot))).not.toContain(
      join("research", "topics", "e2e-runtime-x", "manifest.md"),
    );
  });
});

describe("removeRuntimeSets", () => {
  it("deletes every leftover runtime set and keeps committed sets", () => {
    writeFixture(
      join("research", "topics", "e2e-runtime-a-1", "manifest.md"),
      "x",
    );
    writeFixture(
      join("research", "topics", "e2e-runtime-b-2", "findings", "a.md"),
      "x",
    );

    removeRuntimeSets(metaDir);

    expect(
      existsSync(join(metaDir, "research", "topics", "e2e-runtime-a-1")),
    ).toBe(false);
    expect(
      existsSync(join(metaDir, "research", "topics", "e2e-runtime-b-2")),
    ).toBe(false);
    expect(readFixture(RESEARCH_SET)).toBe("original research set");
  });
});

describe("guardFixtures and releaseFixtures for a lone set directory", () => {
  const SET = join("research", "topics", "a");
  const MANIFEST = join(SET, "manifest.md");
  const LEVEL_NOTE = join(SET, "findings", "01-x.levels", "1.md");
  let set: FixtureScope;
  let snapshotFile: string;

  beforeEach(() => {
    writeFixture(LEVEL_NOTE, "a level note");
    set = { fixtures: "set", directory: join(metaDir, SET) };
    snapshotFile = join(metaDir, "snapshot.json");
  });

  it("restores every file of the set, recreating a nested member deleted after the guard", () => {
    guardFixtures(set, snapshotFile);
    writeFixture(MANIFEST, "edited");
    rmSync(join(metaDir, SET, "findings"), { recursive: true });

    releaseFixtures(set, snapshotFile);

    expect(readFixture(MANIFEST)).toBe("original research set");
    expect(readFixture(LEVEL_NOTE)).toBe("a level note");
    expect(existsSync(snapshotFile)).toBe(false);
  });

  it("restores an interrupted run's set before guarding it again", () => {
    guardFixtures(set, snapshotFile);
    rmSync(join(metaDir, LEVEL_NOTE));

    guardFixtures(set, snapshotFile);
    releaseFixtures(set, snapshotFile);

    expect(readFixture(LEVEL_NOTE)).toBe("a level note");
  });

  it("leaves the rest of the meta root alone", () => {
    guardFixtures(set, snapshotFile);
    writeFixture(WORK_ITEM, "edited");

    releaseFixtures(set, snapshotFile);

    expect(readFixture(WORK_ITEM)).toBe("edited");
  });

  it.each([
    ["a path that climbs out of the set", join("..", "escaped.md")],
    ["an absolute path", join(tmpdir(), "escaped.md")],
  ])("refuses a snapshot naming %s, writing nothing", (_, file) => {
    const target = join(metaDir, SET, file);

    expect(() => restoreFixtures(set, { [file]: "x" })).toThrow(/not editable/);
    expect(existsSync(target)).toBe(false);
  });

  it("releases nothing when no guard was taken", () => {
    writeFixture(MANIFEST, "edited");

    releaseFixtures(set, snapshotFile);

    expect(readFixture(MANIFEST)).toBe("edited");
  });
});
