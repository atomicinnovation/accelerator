---
type: "plan-validation"
id: "2026-12-30-PP-1096-name-each-asset-the-prerelease-scan-checks-validation"
title: "Validation Report: Name Each Asset the Prerelease Scan Checks and Cover the Visualiser Servers Implementation Plan"
date: "2026-12-30T07:30:24+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-30-PP-1096-name-each-asset-the-prerelease-scan-checks"
tags: ["build-system", "ci", "release-guard", "test-loopback", "visualiser"]
last_updated: "2026-12-30T07:30:24+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Name Each Asset the Prerelease Scan Checks and Cover the Visualiser Servers

The result is `partial` for one reason: Phase 4's second part needs a real
prerelease after the merge. Everything that can be done before the merge is
done and passes.

### Implementation Status

✓ Phase 1: Name each CLI binary the scan checks - Fully implemented
✓ Phase 2: Scan the visualiser servers and update the documents - Fully implemented
✓ Phase 3: Hold the scanned set to the attached set - Fully implemented
⚠️ Phase 4: Full local gate, and the check after merge - The gate passes; the check after merge is open

### Automated Verification Results

All were run on the branch after its rebase onto `main` at `fffc8178`.

✓ The bare `mise run` exits 0, and leaves the working copy unchanged: 13,284 unit tests of the tasks passed and 1 was skipped, 9,254 CLI tests, 2,723 frontend tests and 355 visualiser end-to-end tests passed
✓ `mise run build-system:check` exits 0
✓ `mise run test:unit:tasks --filter 'test_build or registration_docs'`: 258 passed
✓ The marker's text is in only `cli/launcher/src/main.rs` and `cli/test-loopback-seam/src/lib.rs`
✓ `RELEASING.md` no longer says "scan of every shipped artefact"

Each guard was broken in turn, the `TestScanningReleaseBinaries` tests were
run, and the code was restored:

| Break | Tests that fail |
|---|---|
| `flush=True` removed from the helper | both `names_each` tests |
| The static-linking check moved after staging | the dynamic-binary test |
| The server copied without the scan | the server naming test, the marked-server test on all 4 platforms, and the coverage test |
| The insecure-bypass check removed | the bypass test |
| `accelerator-linear` removed from `_CLI_RELEASE_BINARIES` | the CLI refusal test and the coverage test |
| `accelerator-visualiser` added to `_CLI_RELEASE_BINARIES` | the test that no binary is staged twice |
| The staged name removed from the refusal | both refusal tests |

### Code Review Findings

#### Matches Plan:

- `_stage_release_binary` is the only way either cross-compile task stages a binary, and it scans before it prints and prints before it copies
- `_assert_no_test_loopback`'s behaviour, `_guard_refuses` and the canary proof are unchanged, so the canary still proves the guard the staged binaries meet
- Both prepare tasks run both cross-compile tasks before anything is signed
- The code's own lists give 48 CLI binaries and 4 servers scanned, 52 in all, and 135 uploads, 48 of them unarchived binaries
- `RELEASING.md`, `tasks/README.md`, the docstrings and the `mise.toml` description say what the code does

#### Deviations from Plan:

- The tests share a helper, `_write_clean_servers_but_one`, that the plan does not have. The bypass test therefore writes all 4 servers, not only the marked one. It proves the same thing
- The tests sit in a different order in their class

#### Potential Issues:

- No pull-request lane runs a real cross-compile, so the server's scan first reads a real binary in the first prerelease after merge. The plan accepts this

### Manual Testing Required:

1. After merge, on the first prerelease that publishes, with nobody triggering it:
  - [ ] The prepare log's scan lines name 52 binaries at today's counts, none twice
  - [ ] They name all 48 attached binaries
  - [ ] The only other names are the 4 `accelerator-verify` shims
  - [ ] The run, job, tag and counts are recorded under the item's third criterion

### Recommendations:

- Keep the item open after the merge until that check is made
