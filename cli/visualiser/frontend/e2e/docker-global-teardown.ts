import { chownSync, existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { DOCKER_SNAPSHOT_FILE, mutableSet } from "./docker-global-setup.js";
import { releaseFixtures } from "./fixture-snapshot.js";
import { type Environment, required } from "./required-environment.js";

export type ChangeOwner = (path: string, uid: number, gid: number) => void;

function pathsWithin(directory: string): string[] {
  return [
    directory,
    ...readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
      const path = join(directory, entry.name);
      return entry.isDirectory() ? pathsWithin(path) : [path];
    }),
  ];
}

export function releaseMutableSet(
  environment: Environment,
  snapshotFile: string,
  changeOwner: ChangeOwner = chownSync,
): void {
  const set = mutableSet(environment);
  const uid = Number(required("E2E_HOST_UID", environment));
  const gid = Number(required("E2E_HOST_GID", environment));
  try {
    releaseFixtures(set, snapshotFile);
  } finally {
    const keptSnapshot = existsSync(snapshotFile) ? [snapshotFile] : [];
    for (const path of [...pathsWithin(set.directory), ...keptSnapshot]) {
      changeOwner(path, uid, gid);
    }
  }
}

export default function dockerGlobalTeardown() {
  releaseMutableSet(process.env, DOCKER_SNAPSHOT_FILE);
}
