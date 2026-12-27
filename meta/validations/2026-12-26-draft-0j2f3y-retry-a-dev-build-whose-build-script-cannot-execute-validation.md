---
type: "plan-validation"
id: "2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute-validation"
title: "Validation Report: Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan"
date: "2026-12-26T15:33:09+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-26-draft-0j2f3y-retry-a-dev-build-whose-build-script-cannot-execute"
tags: ["build-system", "ci", "flakes", "macos"]
last_updated: "2026-12-26T15:33:09+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Retry a Dev Build Whose Build Script Cannot Execute Implementation Plan

### Implementation Status

✓ Phase 1: Recognise an Unexecutable Build Script - Fully implemented
✓ Phase 2: Retry the Dev Build Once on the Signature, Printing the Evidence - Fully implemented (one manual check waits on the pull request's macOS run)
✓ Phase 3: Record the Attribution and the Observation - Fully implemented (the post-merge observation accumulates after merge)

### Automated Verification Results

✓ Signature unit tests, red then green: `mise run test:unit:tasks --filter unexecutable_build_script` (14 passed)
✓ Fidelity and deterministic tests on macOS against real cargo, the retry tests red at baseline (one run, then raise) then green: `mise run test:integration:tasks --filter unexecutable` (6 passed)
✓ Evidence, retry and task tests, red then green: `mise run test:unit:tasks --filter "build_script_evidence or build_script_retry or TestRetryingAnUnexecutableBuildScript"` (11 + 20 + 4 passed)
✓ The guard and annotations rules still hold: `mise run test:unit:tasks --filter test_rust_cache_workflow`
✓ `mise run build-system:check` exits 0
✓ Corpus check: `mise run test:unit:cli --filter 'test(this_repositorys_own_corpus_is_clean)'`
✓ The bare `mise run` exits 0 (870 s, first attempt, no reruns needed)
✓ `accelerator corpus frontmatter validate` passes for the plan and the work item

### Code Review Findings

#### Matches Plan:

- `UnexecutableBuildScript.reported_in` needs all three parts of the signature and takes the package and path from the same exit-126 line.
- `examine_build_script` never raises. Tools are resolved with `shutil.which` and launched by absolute path, with timeouts, `errors="replace"`, and a vanished file or directory recorded as part of the evidence.
- `run_cargo_retrying_an_unexecutable_build_script` retries once, and only on the signature. The second result is final. The evidence and a "Retrying:" line go to stderr, followed by a warning annotation, and an error annotation when the signature recurs. A cache-guard verdict on the first attempt wins. An examination that raises prints "evidence unavailable" and the retry still happens.
- Only `server_dev` and `cli_dev` reach the retry, pinned through the call graph. Release builds never retry.
- No page-cache flush, no uploads, and no harness or workflow change (D12).
- The README and `tasks/CLAUDE.md` are updated.

#### Deviations from Plan:

- D13 (implementation): cargo 1.90 on macOS copies `build_script_build-<hash>` over `build-script-build` before each run. The injection therefore zero-fills the original, and the evidence finds the original by name rather than by a shared inode. The plan text was updated to match.
- `FileStatus` is a value object built from `os.stat_result`, so rendering can be tested over constructed values on both operating systems. The plan text was updated.
- The two never-retried integration tests are one parametrised test.

#### Potential Issues:

- The deterministic tests are skipped off macOS. Only the pull request's macOS `test:integration:tasks` report shows that they run in CI.
- Without a flush, a defect whose bytes stay zero fails after one retry (accepted in D12).

### Manual Testing Required:

1. CI:
  - [ ] On the pull request's macOS `test-integration` leg, the deterministic tests are listed as passed, not skipped, and no retry annotation appears; record the run ID in the work item.
2. After merge:
  - [ ] Record qualifying macOS runs (at least 20) and any occurrence's evidence from its log; check D9's revisit conditions.

### Recommendations:

- Keep the work item `in-progress` until the post-merge observation is recorded.
