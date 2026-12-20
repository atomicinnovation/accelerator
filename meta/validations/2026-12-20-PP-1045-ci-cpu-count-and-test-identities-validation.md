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
last_updated: "2026-12-20T19:50:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: CI CPU-Count Reporting and Test-Lane Identities Implementation Plan

Phases 1–4 are implemented as the plan specifies, one commit each on top of
`main@origin`. Phase 5 cannot run until the pull request exists. It is
specified correctly and is still pending, so the result is `partial` and
the plan stays open.

### Implementation Status

✓ Phase 1: Every job reports its CPU count - Fully implemented
✓ Phase 2: Verify the reporters empirically and pin zero-tests detection - Fully implemented (with recorded deviation D6)
✓ Phase 3: Vitest and Playwright lanes name each test - Fully implemented (with recorded deviation D9)
✓ Phase 4: Each `test:unit:visualiser` pass is identifiable - Fully implemented
⏳ Phase 5: Verify on CI and close - Pending by design (needs the PR's CI run, its parent's run and the first post-merge `main` run)

### Automated Verification Results

✗ First `mise run` (log `/private/tmp/claude-501/s/742913671393/scratchpad/mise-run-1.log`) failed only on the known debug-binary race:
  `test:integration:eval-fixtures` →
  `test_every_scenario_s_expectations_agree_with_the_cli_and_rule[e2-rewrite]`,
  `FileNotFoundError` for `cli/target/debug/accelerator-research`. This race also exists on `main` and is
  not counted against this plan.
✓ Second `mise run` (log `/private/tmp/claude-501/s/742913671393/scratchpad/mise-run-2.log`): exit 0, `Finished in 488.75s`.
  That run covers every phase-level automated criterion (the
  `test:unit:tasks` filters, `build-system:check`, `test:unit:visualiser`).
✓ Working copy clean after the runs, and no visualiser or e2e server left running.

### Code Review Findings

#### Matches Plan:

- `tasks/shared/ci_log_contract.py` holds `LOGICAL_CPUS`/`LOGICAL_CPUS_LINE`
  and `LIBTEST_PASS`/`LIBTEST_PASS_LINE`. `tasks/host.py`, `tasks/test/filters.py`
  and the test-support module import them, and nothing in `tasks/shared`
  imports a task module.
- `mise.toml`: `host:cpu-counts` no longer depends on `deps:install:python`.
- `.github/workflows/main.yml`: the diff only adds `Report the runner's
  CPU counts` steps. The 16 listed mise jobs gain the host form straight
  after mise-action (`check-architecture` before the nightly comment block),
  and `ci-passed`, `approve-release` and `deploy-docs` gain the quoted shell
  form with `shell: bash` as their first step. No job, `needs`, `if` or
  permission changed.
- `tests/unit/tasks/cpu_count_report.py`, `workflow_model.py`
  (`push_branches_of`, `workflow_paths`) and `mise_task_graph.py`
  (`tasks_run_by_step`) match the plan's code. The invariant, form, naming,
  mutation, experiment-trigger and trigger-shape tests are all present.
- `test_workflows.py` removes the two old CPU-count tests as the coverage
  table allows. `_run_gate` selects the gate step by name, and
  `test_deploy_docs_runs_no_build_commands` pins `[SHELL_FORM]` exactly.
- The reporter captures and their `.version` sidecars are under
  `tests/unit/tasks/fixtures/test-reporters/`, and the version tests pin
  them to the locked Vitest and the resolved Playwright.
- Lane commands: Vitest gets `--reporter=verbose`, host Playwright gets
  `--reporter=list` through `npm_test_script_arguments`, and the docker
  payload carries `--reporter=list` ahead of the trailing selection.
- `LibtestPass` / `run_libtest_pass` / `run_libtest_lane` print the heading
  before each pass. Both `test:unit:visualiser` passes, the
  `test:integration:visualiser` pass and the os-watcher lane are named.
  `test_each_libtest_pass_is_named_for_the_features_it_builds` derives the
  feature set from each command and from `Cargo.toml`'s defaults.
- The work item records the identity rules and the GitHub-hosted-runner
  assumption.

#### Deviations from Plan:

- D6 (recorded in the plan): four Vitest `it.each` titles gain `%s`, so each
  case prints apart. The same 2697 tests run.
- D9 (recorded in the plan): the plan's `test_script_arguments` is named
  `npm_test_script_arguments`, because pytest would otherwise collect it.
- `_report_after_another_task` places the step after the first step running
  any task, once the report has been removed. This is equivalent to the
  plan's "first step that `runs_another_task`".
- An extra held-trigger case, `ci-experiments/**` → not held, is an
  improvement.

#### Potential Issues:

- `has_the_right_form` compares `step["run"]` without stripping it, while
  `reports_cpu_counts` strips. A report step written as a block scalar with
  a trailing newline would therefore be flagged as the wrong form. That
  fails safe, and today's steps are plain scalars.

### In-log observations (second `mise run`)

- `test:unit:frontend`: 2696 ` ✓ ` lines, plus one line whose glyph mise
  split into U+FFFD (as recorded in Phase 3), make 2697 named, all distinct.
  The summary is `Tests  2697 passed (2697)`.
- `test:e2e:visualiser`: 355 ` ✓ ` lines, with summary `355 passed`,
  `1 skipped`.
- `libtest pass: dev-frontend` and `libtest pass: embed-dist` precede the
  two `test:unit:visualiser` passes, and `libtest pass: dev-frontend`
  precedes `test:integration:visualiser`.

### Phase 5 specification check

Phase 5 is correctly specified and pending:

- Its steps compare the PR's run against the run of its merge-ref parent:
  CPU-count lines in every started job, the host and shell forms on Linux
  and macOS, per-lane test-name extraction against summary run counts, and
  parent-vs-head summary counts with the `test:unit:tasks` delta defined.
- The coordinator owns the post-merge check on the first `main` run.
- The work item is closed through `accelerator:update-work-item`.
- All three of its success criteria are unticked, and the Phase 2 manual
  criterion (observations in the PR description) and the Phase 1 manual
  criterion (CPU line in the PR run's logs) are deferred to it.

### Manual Testing Required:

1. On the pull request's CI run (Phase 5 steps 1–4):
  - [ ] Every started job logs `logical CPUs (psutil): <n>`, failed jobs included.
  - [ ] The named-test count of every `test:*` leaf equals its summary run count, with attempts collapsed.
  - [ ] Per-lane run and skip counts match the parent commit's run (the `test:unit:tasks` delta as defined).
  - [ ] The PR description carries the Phase 2 observations.
2. Post-merge (Phase 5 step 5): repeat on the first `main` run, covering the push-only jobs.

### Recommendations:

- Raise the PR, then run Phase 5. Mark the plan `done` only after Phase 5's
  checks hold.
- Optionally strip `run` in `has_the_right_form` so it matches
  `reports_cpu_counts`. This is not required: the mismatch fails safe.
