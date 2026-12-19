import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { type FixtureScope, guardFixtures } from "./fixture-snapshot.js";
import { type Environment, required } from "./required-environment.js";

const E2E_DIR = dirname(fileURLToPath(import.meta.url));
export const DOCKER_SNAPSHOT_FILE = join(
  E2E_DIR,
  "..",
  ".e2e-docker-fixture-snapshot.json",
);

export function mutableSet(environment: Environment): FixtureScope {
  return {
    fixtures: "set",
    directory: required("E2E_MUTABLE_SET_DIR", environment),
  };
}

export function guardMutableSet(
  environment: Environment,
  snapshotFile: string,
): void {
  guardFixtures(mutableSet(environment), snapshotFile);
}

export default function dockerGlobalSetup() {
  guardMutableSet(process.env, DOCKER_SNAPSHOT_FILE);
}
