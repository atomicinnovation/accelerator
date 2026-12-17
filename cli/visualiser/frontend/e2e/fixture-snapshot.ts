import {
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { dirname, join } from "node:path";

export type FixtureSnapshot = Record<string, string>;

export const TOPIC_SETS_DIR = join("research", "topics");
export const RUNTIME_SET_PREFIX = "e2e-runtime-";

function workItemFixtures(metaDir: string): string[] {
  return readdirSync(join(metaDir, "work"))
    .filter((file) => file.endsWith(".md"))
    .map((file) => join("work", file));
}

function setManifestFixtures(
  metaDir: string,
  setsDir: string,
  manifest: string,
): string[] {
  return readdirSync(join(metaDir, setsDir), { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => join(setsDir, entry.name, manifest))
    .filter((file) => existsSync(join(metaDir, file)));
}

function filesBeneath(metaDir: string, directory: string): string[] {
  return readdirSync(join(metaDir, directory), { withFileTypes: true }).flatMap(
    (entry) => {
      const path = join(directory, entry.name);
      if (entry.isDirectory()) return filesBeneath(metaDir, path);
      return entry.isFile() ? [path] : [];
    },
  );
}

function committedTopicSets(metaDir: string): string[] {
  return readdirSync(join(metaDir, TOPIC_SETS_DIR), { withFileTypes: true })
    .filter(
      (entry) =>
        entry.isDirectory() && !entry.name.startsWith(RUNTIME_SET_PREFIX),
    )
    .map((entry) => join(TOPIC_SETS_DIR, entry.name));
}

function editableFixtures(metaDir: string): string[] {
  return [
    ...workItemFixtures(metaDir),
    ...committedTopicSets(metaDir).flatMap((set) => filesBeneath(metaDir, set)),
    ...setManifestFixtures(
      metaDir,
      join("research", "design-inventories"),
      "inventory.md",
    ),
  ];
}

function isUnderCommittedTopicSet(metaDir: string, file: string): boolean {
  return committedTopicSets(metaDir).some((set) => file.startsWith(`${set}/`));
}

export function snapshotFixtures(metaDir: string): FixtureSnapshot {
  const snapshot: FixtureSnapshot = {};
  for (const file of editableFixtures(metaDir)) {
    snapshot[file] = readFileSync(join(metaDir, file), "utf-8");
  }
  return snapshot;
}

export function restoreFixtures(
  metaDir: string,
  snapshot: FixtureSnapshot,
): void {
  const editable = new Set(editableFixtures(metaDir));
  const unknown = Object.keys(snapshot).filter(
    (file) => !editable.has(file) && !isUnderCommittedTopicSet(metaDir, file),
  );
  if (unknown.length > 0) {
    throw new Error(
      `[e2e] The fixture snapshot names files that are not editable ` +
        `fixtures: ${unknown.join(", ")}. It predates the current fixture ` +
        `layout; delete .e2e-fixture-snapshot.json and rerun.`,
    );
  }
  for (const [file, content] of Object.entries(snapshot)) {
    mkdirSync(dirname(join(metaDir, file)), { recursive: true });
    writeFileSync(join(metaDir, file), content);
  }
}

export function removeRuntimeSets(metaDir: string): void {
  for (const entry of readdirSync(join(metaDir, TOPIC_SETS_DIR))) {
    if (entry.startsWith(RUNTIME_SET_PREFIX)) {
      rmSync(join(metaDir, TOPIC_SETS_DIR, entry), {
        recursive: true,
        force: true,
      });
    }
  }
}
