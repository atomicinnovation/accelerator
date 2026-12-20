---
type: "plan-validation"
id: "2026-12-20-PP-1045-ci-cpu-count-and-test-identities-validation"
title: "Validation Report: CI CPU-Count Reporting and Test-Lane Identities Implementation Plan"
date: "2026-12-20T19:50:02+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "partial"
target: "plan:2026-12-20-PP-1045-ci-cpu-count-and-test-identities"
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-20T21:34:32+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: CI CPU-Count Reporting and Test-Lane Identities Implementation Plan

All five phases are implemented and verified as far as they can be before
merge. Phases 1–4 match the plan. Phase 5's pull-request checks (steps 1–4)
hold on PR #314's green `Main` run `50676436259`. One success criterion is
still open: Phase 5 step 5, which repeats the checks on the first `main` run
after merge. The coordinator runs it after the merge, so it cannot be run
yet. Step 6, closing the work item, follows it.

The result is `partial` only because of that post-merge check. This skill
sets the plan to `done` when the result is `pass`. Closing the plan before
its last success criterion holds would be wrong, so the plan stays open.
Once the post-merge check holds, re-validate to `pass`, which also marks the
plan `done`.

### Implementation Status

✓ Phase 1: Every job reports its CPU count - Fully implemented
✓ Phase 2: Verify the reporters empirically and pin zero-tests detection - Fully implemented (with recorded deviation D6)
✓ Phase 3: Vitest and Playwright lanes name each test - Fully implemented (with recorded deviation D9)
✓ Phase 4: Each `test:unit:visualiser` pass is identifiable - Fully implemented
⏳ Phase 5: Verify on CI and close - Steps 1–4 verified on the PR run. Step 5 (first post-merge `main` run, owned by the coordinator) and step 6 (close the work item) are outstanding.

### Automated Verification Results

✓ `mise run` on the final code commit `5198aa80376a` (code as at
  `c63b6ae3890e`): exit 0, `Finished in 523.02s`. Log:
  `/private/tmp/claude-501/s/742913671393/scratchpad/pp-1045-mise-run-phase5.log`.
  `test:unit:tasks`: `6883 passed`.
✓ The only commit after `5198aa80376a` is the Phase 5 findings commit, and
  it changes only the plan. The code CI ran is therefore the code under
  validation.
✓ PR #314 head `5198aa80376a02255c03a0cc22bafcf236cf9bf0`: every check is
  `SUCCESS` or, for the push-only and approval-gated jobs, `SKIPPED`.
✓ Every Decision Log `Enforced at` path and `Pinned by` test exists, after
  the correction listed under Deviations.

### Code Review Findings

#### Matches Plan:

- `tasks/shared/ci_log_contract.py` holds `LOGICAL_CPUS`/`LOGICAL_CPUS_LINE`
  and `LIBTEST_PASS`/`LIBTEST_PASS_LINE`. `tasks/host.py`,
  `tasks/test/filters.py` and the test-support module import them, and
  `tasks/shared` imports no task module.
- `mise.toml`: `host:cpu-counts` runs `invoke host.cpu-counts` with no
  `deps:install:python` dependency. Two tests pin that this is enough:
  `test_the_cpu_count_report_needs_only_what_mise_installs` and
  `test_what_mise_installs_is_enough_to_run_the_cpu_count_report`.
- `.github/workflows/main.yml` only gains `Report the runner's CPU counts`
  steps. Phase 5 confirms this: the head and the parent have the same 21
  jobs, the same `ci-passed` `needs` and the same top-level keys, and every
  job is identical once those steps are removed.
- `tests/unit/tasks/cpu_count_report_rules.py` holds the invariant, the form
  rule and the experiment-trigger selection. A mise job's report must now
  directly follow mise-action (`follows_mise_directly`). The form check
  compares the trimmed command, so block scalars pass. That closes the
  previous validation's `has_the_right_form` concern, and
  `test_a_report_written_as_a_block_scalar_has_the_right_form` pins it.
- Lane commands: Vitest runs with `--reporter=verbose`, host Playwright with
  `--reporter=list`, and the docker payload with `--reporter=list`, each
  ahead of the trailing selection.
- `LibtestPass` headings come before every libtest pass and are flushed
  before cargo writes. Each one names the feature set its command builds.
- Phase 5 findings (recorded in the plan):
  - All 16 started jobs print exactly one `logical CPUs (psutil): <n>`
    line. Linux reports `4` in both forms, macOS `3`.
  - On all 44 lane instances, named = distinct = the summary run count.
  - Compared with the parent, run and skipped counts are unchanged except
    in `test:unit:tasks` (6805 → 6880) and `test:unit:frontend`
    (2697 → 2723). In both, the set differences are accounted for exactly
    by the tests the PR removes and adds.

#### Deviations from Plan:

- D6 and D9, both recorded in the plan, are unchanged from the previous
  validation.
- After the previous validation, review added a test, mise-action
  adjacency and a rename. These tighten the rules without changing their
  intent:
  - A test that fails the frontend suite when a parametrised title names
    no case.
  - The "straight after mise is set up" rule.
  - The rename to `cpu_count_report_rules.py`.
- Fixed in this validation: the rename left three stale Decision Log
  references (D2, D4, D5). They now point at
  `tests/unit/tasks/cpu_count_report_rules.py`,
  `test_a_cpu_count_report_uses_the_host_task_straight_after_mise_is_set_up`
  and `test_a_workflow_a_ci_experiment_push_would_run_is_held`. No code
  changed.
- Baseline substitution: the branch's parent `19bf112b` is a `[skip ci]`
  version bump with no `Main` run, so the baseline is its parent
  `387bbee8`'s run `50650976209`. The bump touches only version strings
  and `Cargo.lock`, so no lane's tests differ. The substitution is sound.

#### Potential Issues:

- None open. Two log-reading caveats are recorded in the Phase 5 findings
  for PP-1020's reader: a multi-byte glyph can arrive as U+FFFD, so don't
  key on `✓` alone, and CI keeps the ANSI colour codes.

### Manual Testing Required:

1. Post-merge (Phase 5 step 5, owned by the coordinator):
  - [ ] On the first `main` run after PR #314 merges, every started job
        prints `logical CPUs (psutil): <n>`. That includes the push-only
        jobs `check-measure-harness`, `assemble-runtime`, `smoke-runtime`
        and `prerelease`. Approval-gated jobs that don't start are recorded
        as covered by the invariant.
  - [ ] Step 3's name extraction holds on that run: named count = summary
        run count for every `test:*` leaf.
2. Close-out (Phase 5 step 6):
  - [ ] Copy the Phase 5 findings onto the work item, tick its acceptance
        criteria and move it to done via `accelerator:update-work-item`.

### Recommendations:

- After merge, run Phase 5 step 5, tick its criterion in the plan and
  re-run `validate-plan`. A `pass` result then sets the plan to `done`.
  Then close the work item (step 6).
