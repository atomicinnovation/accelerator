---
type: "plan-validation"
id: "2026-12-20-PP-1047-claim-dev-binaries-out-of-cargos-output-path-validation"
title: "Validation Report: Claim Dev Binaries Out of Cargo's Output Path Implementation Plan"
date: "2026-12-21T00:13:17+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-20-PP-1047-claim-dev-binaries-out-of-cargos-output-path"
tags: ["build-system", "ci", "flakes"]
last_updated: "2026-12-21T00:13:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Claim Dev Binaries Out of Cargo's Output Path Implementation Plan

Validated against the six implementation commits on top of `main@origin`,
after the documents were renamed from their draft ID to PP-1047, and against
the acceptance criteria of work item PP-1047.

### Implementation Status

✓ Phase 1: Shared claim core and the task-side claim - Fully implemented
✓ Phase 2: The cargo-output reader guard - Fully implemented
✓ Phase 3: The overlay and the conformance lane - Fully implemented
✓ Phase 4: Research, hooks and evals readers - Fully implemented
✓ Phase 5: The eval-fixtures toolchain - Fully implemented
✓ Phase 6: Close the guard, document, and prove the fix - Fully implemented

### Automated Verification Results

✓ `mise run check` exits 0
✓ `mise run test:unit:tasks --filter "dev_binary_claims or artefacts or
  cargo_output_readers or accelerator_env or eval_toolchain or
  ask_and_report_runs"`: 105 passed
✓ `mise run test:integration:hooks`: 32 passed (after the rename below)
✓ Bare `mise run` (after the rename) exits 0 in 329 s; no output contains
  "No such file or directory"
✓ Every PP-1047 document passes `accelerator corpus frontmatter validate`

Phase 6's recorded evidence (three consecutive green bare `mise run`s, the
stress run of 162 alternating research and conformance runs against 9,226
looped builds, both forced reproductions) is in the work item's
Implementation Notes and was not re-run.

### Code Review Findings

#### Matches Plan:

- `tasks/shared/dev_binary_claims.py` owns the timeout, the output-path
  mapping, the copy-and-retry core, the dev-build refusal, the lazy
  per-process `ClaimedBinaries` store with one subdirectory per
  `(target_dir, binary)`, `overridden_or_claimed` and `claim_or_exit`.
- `tests/support/artefacts.py` delegates to it, keeping only the
  `pytest.fail` translation and the cargo-building helpers.
- The overlay, the conformance launcher, both research modules, the hooks
  test, the evals contract test and the eval-fixtures toolchain each resolve
  through a named lookup returning the override as given or a claimed copy.
- The guard reports nothing on the tree; `tasks/README.md` documents the
  claim and the guard.

#### Deviations from Plan:

- D6, D7 and D10 to D13, D16 are implementation decisions recorded in the
  Decision Log; each is pinned by a test and none weakens the plan.

#### Fixed during validation:

- `_plugin_root` in
  `tests/integration/hooks/test_research_guard_registration.py` took a
  parameter named `built_launcher`, shadowing the module's
  `built_launcher()` lookup. Renamed to `claimed_launcher`.

#### Mutation checks:

No Decision Log entry flags a test as never seen red. Spot mutants of the
claim core were each killed: dropping the memo, sharing one claim directory
across target directories, ignoring a set override, giving up without
retrying, and creating the store eagerly. Adding a rooted cargo output path
back to `_launcher()` fails the guard's real-tree test.

#### Document links:

Every `work-item:`, `plan:` and `codebase-research:` reference and every
`meta/` path naming a PP-1047 document resolves. The draft ID survives only
in the work item's `aliases`.

#### Potential Issues:

- Evals run by operators still use `Toolchain.debug` and keep the race
  (D19's recorded cost).
- A task process killed by a signal leaves its claimed copies in the
  temporary directory, as the pytest-side claims already do.

### Manual Testing Required:

None beyond the recorded Phase 6 evidence.

### Recommendations:

- Tick the work item's acceptance criteria and move it to done when the
  change merges.
- The Open Question on PP-1014's tooling gate still decides when this may
  merge.
