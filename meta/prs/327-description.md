---
type: "pr-description"
id: "327"
title: "[PP-1049] Check CI coverage against the baseline inventory"
date: "2026-12-22T10:47:04+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1049"
parent: "work-item:PP-1049"
relates_to: ["work-item:PP-1051", "work-item:PP-1027", "work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/327"
pr_number: 327
tags: ["build-system", "ci", "measurement"]
revision: "3c144afe32ef9182f6201e9dcce5a182a2edf8bc"
repository: "accelerator"
last_updated: "2026-12-22T10:47:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1049] Check CI coverage against the baseline inventory

## Summary

Adds `measure:check-coverage`, an operator-run task that judges a set of
CI runs against the committed PP-1014 baseline inventory. Every baseline
test reference, lane count and check must either still run in the named
runs, be accounted for by a gate change recorded in the experiment
ledger, or be accounted for by a named ordinary removal or rename
(`--removed` / `--renamed`). The task exits 1 when coverage does not
hold, so a CI-speed experiment cannot silently drop tests or checks.

**Stacked PR:** this is based on `PP-1051-baseline-inventory-model`
(#326) and should merge after it. GitHub will retarget it to `main` once
#326 merges.

## Changes

- **The task.** `measure:check-coverage` (in `mise.toml` and
  `tasks/measure.py`) takes `--run <run-id>[/<attempt>]` (repeatable),
  `--removed` / `--renamed '<leaf>|<os>|<identity>=<commit>'`,
  `--mapping`, `--json`, `--offline`, `--copies`, `--inventory`,
  `--ledger`, `--checkout`, `--signatures` and `--repository`. Runs are
  read the way `measure:ci-run` reads them; the inventory is read only
  through the shared `tasks/shared/ci_timing/baseline_inventory.py`
  model from #326; the checkout history is read read-only through jj or
  git. Every invocation writes `API requests: <n>` to stderr.
- **The package `tasks/shared/baseline_coverage/`.** The domain of the
  judgement: run classification (counted, listed apart, not read) and
  what each counted run shows (`runs.py`, `observations.py`); per-
  reference judgement (`references.py`); lane-count comparison against
  the count expected after gate changes and accepted removals
  (`lane_counts.py`); baseline-check judgement, including checks moved
  to scheduled workflows and checks not run at the baseline
  (`checks.py`); the gate-change ledger parser (`gate_changes.py`); named
  ordinary commits and their acceptance rules (`named_commits.py`:
  the checkout holds the commit, the baseline does not contain it, a
  counted pipeline run's commit does, and its first-parent diff touches
  nothing under `.github/`, `tasks/` or the root `mise.toml`); and the
  overall verdict (`coverage.py`).
- **A machine-readable Gate change template.** The ledger's "Gate change"
  template (`meta/measurements/PP-1014-experiment-ledger.md`) replaces the
  free-text "Baseline tests its replacements cover" field with five list
  fields — references removed, references replaced, lanes removed from a
  pipeline, checks removed, checks moved — each stating its item syntax
  and carrying an example item. An entry with a missing field or an item
  that does not parse is reported as malformed; its well-formed items
  still apply.
- **The report, the mapping and the JSON document.** The report lists the
  runs counted, listed apart and not read; malformed ledger entries; the
  named commits and how each was judged; readings not reported that
  could hide a test or check; missing references and checks with their
  reasons; fallen lane counts; and checks not run at the baseline.
  `--mapping` also prints how every baseline reference and check is
  accounted for; `--json` prints a versioned document
  (`schema_version` 1) instead (`coverage_report.py`,
  `coverage_document.py`).
- **Exit status.** 1 for a missing reference, a missing check, a fallen
  lane count, a malformed ledger entry or a run not read, and for a
  refusal (no `--run`, an unreadable inventory/ledger/`--removed`/
  `--renamed`, a baseline commit the checkout lacks, or unreadable
  history), naming the remedy. Runs listed apart and checks not run at
  the baseline alone leave it at 0.
- **Fences.** The task is absent from the aggregate `check`, the bare
  `default` task and every workflow; the existing guards in
  `tests/unit/tasks/test_mise.py` and `tests/unit/tasks/test_workflows.py`
  now include it.
- **README.** A new "Coverage against the baseline inventory" section in
  `tasks/README.md` documents the invocation, what counts, gate changes,
  ordinary removals and renames, the report, the exit status, and how to
  fetch pull-request heads into a git checkout or a jj workspace.
- **Meta.** The PP-1049 research, plan, plan review, work-item review and
  validation documents, and the work item's criteria ticked where met.

## Context

- Work item: `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- Plan: `meta/plans/2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory.md`
- Validation: `meta/validations/2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory-validation.md`
- Builds on the shared baseline inventory model from PP-1051 (#326).

**The work item stays `in-progress`.** Its first acceptance criterion —
running the coverage check over the REAL baseline inventory and its
source runs, listing nothing missing or fallen and exiting 0 — waits for
PP-1027 to record that inventory. Today a synthetic stand-in,
`TestCheckCoverageTask::test_the_baseline_set_still_covers_itself`,
shows it over a synthetic baseline set. Every other criterion is met
against fixture inventories, ledgers, records and repositories.

## Testing

- [x] Test-driven unit tests for every module of
  `tasks/shared/baseline_coverage/`, plus task-level tests over saved
  run copies (`test_check_coverage_task.py`) and golden report fixtures.
- [x] Ledger template tests (`tests/unit/tasks/test_experiment_ledger.py`)
  confirm each Gate change list field states its item syntax and gives one
  example, naming tests and checks in their parseable text forms.
- [x] Fence guards: `test_mise.py` and `test_workflows.py` keep the task
  out of `check`, `default` and every workflow.
- [x] `mise run check` exits 0.
- [x] The bare `mise run` exits 0 at the tip.
- [ ] Acceptance against the real baseline inventory — waits on PP-1027.

## Notes for Reviewers

- The intermediate commits below the final commit, "Adapt the coverage
  check to the baseline inventory model's venue and commit types",
  predate PP-1051's `NotRun` change (a not-run marker's `venue`, and the
  `CommitSha` type) and do not all pass against it; the tip is green.
  Review the branch as a whole, or treat that final commit as the
  adaptation to #326's review response.
- `gate_changes.py` (the ledger parser) and `observations.py` (what a
  counted run shows, including readings the CI timing tool did not
  report) carry most of the judgement's subtlety.
- The inventory's own source runs count for what the inventory took from
  them whatever their commit or qualification, so a set of source runs
  alone only judges the baseline against itself; gate-change authors are
  expected to name later runs.
