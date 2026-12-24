---
type: "pr-description"
id: "326"
title: "[PP-1051] Build the shared baseline inventory model and its offline generator"
date: "2026-12-22T09:44:53+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1051"
parent: "work-item:PP-1051"
relates_to: ["work-item:PP-1014", "work-item:PP-1027", "work-item:PP-1049", "work-item:PP-1020"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/326"
pr_number: 326
tags: ["build-system", "ci", "measurement"]
revision: "baf6c193f52de703cb85b1e8460c45a242a27b30"
repository: "accelerator"
last_updated: "2026-12-22T09:44:53+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1051] Build the shared baseline inventory model and its offline generator

## Summary

PP-1014 judges every CI speed-up against a baseline inventory. The
inventory lists every test and check by identity, the platforms each runs
on, the per-lane test counts and the timing figures. This PR adds the one
shared model of that inventory and an operator-run, offline generator that
builds it, byte for byte, from saved CI run copies and the operator's
recorded choices. The real inventory is not recorded here. PP-1027 records
it later with this generator, and PP-1049 reads it through the same model,
so the writer and the reader cannot drift apart.

## Changes

- **Shared inventory model**
  (`tasks/shared/ci_timing/baseline_inventory.py`). Defines the
  inventory: runs, baseline tests, per-OS test references, lanes and their
  baseline counts, lane and check source runs, and baseline checks keyed
  by OS plus a mise task or a step command. It writes and reads
  `PP-1014-baseline-inventory.json` with a format version. Test references
  and check keys have one-line, escaped text forms that parse back exactly,
  even when an identity holds spaces, quotes, `›`, tabs or newlines. The
  model refuses an inventory that breaks its invariants, each with a named
  error: a count that differs from its references or the runner's count,
  duplicate references, references that do not sum to the counts, or
  identities the record does not report.
- **Generator package** (`tasks/shared/baseline_inventory/`):
  - `choices`: the recorded choices file, with format version 1.
  - `copy_digest`: a digest of every saved copy.
  - `ancestry`: checks each recorded ancestry against history when both
    commits are in the checkout, and uses the recorded value otherwise.
  - `workflow_jobs`, `jobs_not_run`, `job_listings`, `checks`: each
    pipeline's jobs and steps, the jobs and steps that did not run with
    the reason, and the `runtime-pin-guard.yml` run.
  - `derived_runs`, `tests_and_lanes`: the baseline `main` run, the check
    source runs and the lane source runs.
  - `figures`: per-pipeline figures.
  - `assembly`, `index_document`, `regeneration`: assemble both files and
    render `PP-1014-baseline-inventory.md`.
- **`measure:baseline-inventory` task** (`tasks/measure.py`,
  `mise.toml`). It reads copies read-only from `.accelerator-measure/ci/`
  and refuses any missing run rather than fetching it, so it always reports
  `API requests: 0`. It writes both files to `meta/measurements/`, or with
  `--check` it writes nothing and exits 1 naming the first file that
  differs. Like the rest of `measure:*` it is fenced out of `check`,
  `default` and every workflow. `test_mise.py` and `test_workflows.py` now
  guard it, and `tasks/README.md` documents it under "Baseline inventory".
- **Committed synthetic fixture**
  (`tests/unit/tasks/fixtures/baseline-inventory/`). It holds saved copies
  of runs 100–107, written by `inventory_fixture.py`, plus their recorded
  choices, the expected `.json` and `.md`, and `format-digests.toml`. A
  unit test regenerates the expected files byte for byte. The digests pin
  each format version, so a change to the JSON or the index has to bump its
  version.
- **Single-set figures from the comparison code**
  (`tasks/shared/ci_timing/comparison.py`). The comparison now also gives
  the spreads of one set of runs (`SetFigures`, `SetLeftOut`), so no figure
  is computed twice. A `compare-ci` golden
  (`tests/unit/tasks/fixtures/ci-timing/compare-ci-golden/`) was committed
  before the refactor and has not changed since, which pins
  `measure:compare-ci`'s output.
- **Shared history adapters**
  (`tasks/shared/build_measurement/history.py`). The jj and git adapters
  gain `has_commit` and `is_ancestor`, so the ancestry check works the same
  under either VCS.
- **macOS sections off 3 CPUs** (D66). Any `macos-latest` job that ran on
  other than 3 CPUs, in any run of the inventory (in the set or left out),
  is listed in a section for its CPU count. It is never mixed into the
  3-CPU stratum. The Intel class keeps its own section.
- Small supporting changes in `ci_timing`: `operating_system_of` and
  `job_instances` are now public, `WorkflowStep.command` is exposed, and
  new refusal errors are added.

## Context

- Work item: `meta/work/PP-1051-build-the-baseline-inventory-model-and-generator.md`
- Plan: `meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
- Validation: `meta/validations/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator-validation.md`
- Epic: PP-1014. Builds on PP-1020's CI timing tool (#319).

The stack also holds some earlier planning commits for the PP-1027 and
PP-1049 work items. They were made on this stack before PP-1051 was split
out of PP-1027. They change only `meta/work/`, `meta/reviews/` and the
Linear sync state, not code.

## Testing

- [x] `mise run test:unit:tasks --filter "baseline_inventory or ci_timing or test_measure or test_mise or test_workflows or history"`:
  3798 passed, 1 skipped
- [x] `mise run build-system:check` exits 0
- [x] `mise run measure:baseline-inventory -- --copies … --choices … --output … --check`
  on the committed fixture passes and prints `API requests: 0`
- [x] The bare `mise run` exited 0 end to end during validation, after the
  D66 fix
- [x] Edge cases have their own fixtures and tests: lanes the baseline
  `main` run did not run (from a later `main` run, and pull-request-only),
  jobs and steps not run with their reasons, a failed job saved as a failed
  run, ancestry for commits absent from the checkout, text forms of awkward
  identities, and every invariant refusal

## Notes for Reviewers

- Nothing is written under `meta/measurements/`. PP-1027 records the real
  inventory and choices later with this generator.
- **PP-1049's PR will stack on this one.**
- Start with the model in `baseline_inventory.py`. It is the contract that
  PP-1049 reads.
- The diff in `comparison.py` is a behaviour-preserving refactor, pinned by
  the `compare-ci` golden.
- Index format 1's digest was re-pinned in place rather than bumped (D64).
  Only the fixture data changed, and format 1 has never been released.
