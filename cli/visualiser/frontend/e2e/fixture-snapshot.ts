import {
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { dirname, isAbsolute, join, sep } from "node:path";

export type FixtureSnapshot = Record<string, string>;

export type FixtureScope =
  | { fixtures: "meta-root"; directory: string }
  | { fixtures: "set"; directory: string };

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

interface PathBeneath {
  path: string;
  isFile: boolean;
}

export function pathsBeneath(root: string, directory = ""): PathBeneath[] {
  return readdirSync(join(root, directory), { withFileTypes: true }).flatMap(
    (entry) => {
      const path = join(directory, entry.name);
      if (!entry.isDirectory()) return [{ path, isFile: entry.isFile() }];
      return [{ path, isFile: false }, ...pathsBeneath(root, path)];
    },
  );
}

function filesBeneath(metaDir: string, directory: string): string[] {
  return pathsBeneath(metaDir, directory)
    .filter((beneath) => beneath.isFile)
    .map((beneath) => beneath.path);
}

function committedTopicSets(metaDir: string): string[] {
  return readdirSync(join(metaDir, TOPIC_SETS_DIR), { withFileTypes: true })
    .filter(
      (entry) =>
        entry.isDirectory() && !entry.name.startsWith(RUNTIME_SET_PREFIX),
    )
    .map((entry) => join(TOPIC_SETS_DIR, entry.name));
}

function editableFixtures(scope: FixtureScope): string[] {
  const { directory } = scope;
  if (scope.fixtures === "set") return filesBeneath(directory, "");
  return [
    ...workItemFixtures(directory),
    ...committedTopicSets(directory).flatMap((set) =>
      filesBeneath(directory, set),
    ),
    ...setManifestFixtures(
      directory,
      join("research", "design-inventories"),
      "inventory.md",
    ),
  ];
}

function staysWithin(file: string): boolean {
  return !isAbsolute(file) && !file.split(sep).includes("..");
}

function isRestorable(scope: FixtureScope, file: string): boolean {
  if (!staysWithin(file)) return false;
  if (scope.fixtures === "set") return true;
  return committedTopicSets(scope.directory).some((set) =>
    file.startsWith(`${set}/`),
  );
}

export function snapshotFixtures(scope: FixtureScope): FixtureSnapshot {
  const snapshot: FixtureSnapshot = {};
  for (const file of editableFixtures(scope)) {
    snapshot[file] = readFileSync(join(scope.directory, file), "utf-8");
  }
  return snapshot;
}

export function restoreFixtures(
  scope: FixtureScope,
  snapshot: FixtureSnapshot,
): void {
  const editable = new Set(editableFixtures(scope));
  const unknown = Object.keys(snapshot).filter(
    (file) => !editable.has(file) && !isRestorable(scope, file),
  );
  if (unknown.length > 0) {
    throw new Error(
      `[e2e] The fixture snapshot names files that are not editable ` +
        `fixtures: ${unknown.join(", ")}. It predates the current fixture ` +
        `layout; delete the snapshot file and rerun.`,
    );
  }
  for (const [file, content] of Object.entries(snapshot)) {
    mkdirSync(dirname(join(scope.directory, file)), { recursive: true });
    writeFileSync(join(scope.directory, file), content);
  }
}

export function guardFixtures(scope: FixtureScope, snapshotFile: string): void {
  if (existsSync(snapshotFile)) releaseFixtures(scope, snapshotFile);
  writeFileSync(snapshotFile, JSON.stringify(snapshotFixtures(scope), null, 2));
}

export function releaseFixtures(
  scope: FixtureScope,
  snapshotFile: string,
): void {
  if (!existsSync(snapshotFile)) return;
  restoreFixtures(scope, JSON.parse(readFileSync(snapshotFile, "utf-8")));
  rmSync(snapshotFile);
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
