import { releaseFixtures, removeRuntimeSets } from "./fixture-snapshot.js";
import {
  FIXTURE_META_DIR,
  FIXTURE_META_ROOT,
  SNAPSHOT_FILE,
} from "./global-setup.js";

export default function globalTeardown() {
  removeRuntimeSets(FIXTURE_META_DIR);
  releaseFixtures(FIXTURE_META_ROOT, SNAPSHOT_FILE);
}
