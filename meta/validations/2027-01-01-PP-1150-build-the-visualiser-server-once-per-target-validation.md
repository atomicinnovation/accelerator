---
type: "plan-validation"
id: "2027-01-01-PP-1150-build-the-visualiser-server-once-per-target-validation"
title: "Validation Report: Build the Visualiser Server Once per Target Implementation Plan"
date: "2027-01-01T20:13:33+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2027-01-01-PP-1150-build-the-visualiser-server-once-per-target"
tags: ["ci", "performance", "release", "build-system"]
last_updated: "2027-01-01T20:13:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Build the Visualiser Server Once per Target

### Implementation Status

✓ Phase 1: One cross-compile ships every program - Fully implemented

### Automated Verification Results

All of these ran on the branch on top of `5b4b43d3`, which holds #425.

✓ `mise run fix` and `mise run check` exit 0 and leave no change
✓ Bare `mise run` exits 0 and leaves no change. Its tasks suite has 16,036 passes
✓ The server's own tests, with every feature that ships, in the release profile: 512
pass and one is ignored, as always

### Checks Made Again, Apart from the Tests

- **Old and new server on one copy of `meta/`**: 808 requests, six runs of each. 801
  answers have the same bytes, headers and status in all twelve runs. The other seven
  vary in the old server too, and both servers give the same variants.
- **Commands**: `--version`, `--help`, `start`, `status` and `stop` say the same.
- **Debug log**: 2,184 lines from each server, the same number of each kind.
- **Frontend**: all 15 built files come back byte for byte.
- **Four targets**: each server of the workspace build passes the format, bypass and
  marker checks. Both Linux servers are static. The one for macOS on Intel also
  answers the requests. The Linux servers were not run.
- **Licences**: the seven libraries that are new in the server are in the published
  notices.

### Breakages Tried

| Breakage | Result |
| --- | --- |
| A debug build of the server added to both prepares | Three tests fail |
| `mise run build:server:release` added to both prepares | Two tests fail |
| The static-link check skipped for the server | One test fails |

### Deviations from the Plan

- `tasks/shared/build_measurement/wiring.py` changed too. `mise tasks` in a workspace
  inside another checkout also listed that checkout's tasks, so the removed task still
  seemed to exist and a test failed. It now lists only its own.

### Still Open

- The user hears the result before the merge.
- The first prerelease after the merge shows the seconds saved.
