---
type: "plan-validation"
id: "2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory-validation"
title: "Validation Report: Check Coverage Against the Baseline Inventory Implementation Plan"
date: "2026-12-22T02:07:18+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory"
tags: ["build-system", "ci", "measurement", "baseline-inventory", "coverage"]
last_updated: "2026-12-23T00:07:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Check Coverage Against the Baseline Inventory Implementation Plan

### Implementation Status

✓ Phase 1: The machine-readable "Gate change" template - Fully implemented
✓ Phase 2: Package foundations, the ledger parser and named commits - Fully implemented
✓ Phase 3: How each run stands and what it shows - Fully implemented
✓ Phase 4: Baseline references and named commits - Fully implemented
✓ Phase 5: Lane counts - Fully implemented
✓ Phase 6: Baseline checks - Fully implemented
✓ Phase 7: The report, the mapping and the JSON document - Fully implemented
✓ Phase 8: The task, saved-copy tests, fences and the README - Fully implemented.
The acceptance run against the real inventory, which waited on PP-1027,
passed on 2026-12-23 once PP-1027 committed it. The bare `mise run`,
which waited on PR #323, exits 0.

The result was `partial` on 2026-12-22 only because of that criterion.
With it met, the result is `pass`.

### Automated Verification Results

✓ The phase test filters pass:
`mise run test:unit:tasks --filter "baseline_coverage or test_mise or
test_workflows or MeasureNamespaceDocs or CheckCoverageTask or
test_experiment_ledger or ci_timing"` gives 1881 passed.

✓ `mise run check` exits 0.

✓ `uv run invoke --help measure.check-coverage` lists all twelve flags.

✓ Every dependency of `default` except the docs audit passed together in
one invocation and exited 0 in 750 s:

```
mise run build:frontend ::: build:server:dev ::: format:fix ::: lint:check ::: types:check ::: deny:check ::: pup:check ::: public-api:check ::: notices:check ::: docs:build ::: docs:generate:check ::: test
```

- No known flaky test failed.
- `format:fix` changed nothing.

✓ Against PP-1027's committed inventory, format 2, on 2026-12-23,
offline, with every HTTP proxy pointed at a closed port and dummy
tokens:
`mise run measure:check-coverage -- --run 50716900970/1 --run 51046993132/7 --run 50624496037/1 --offline --copies ~/.local/share/accelerator/pp-1014-baseline/copies`
reports `Coverage: holds` and `API requests: 0` and exits 0. The three
runs are the baseline `main` run, the pull-request check source run and
the `runtime-pin-guard.yml` run, every source run the inventory names.
No reference, check or lane count is missing or fallen, and the
`release:` checks are listed as not run at the baseline.

✓ The bare `mise run` exits 0, in 700.6 s on 2026-12-22. The stack was
rebased onto PP-1051's branch, which holds the `main` with PP-1053's
parse5 fix, so `docs:audit:check` now passes.

- No test failed, known flaky ones included.
- No file changed, the visualiser fixtures included.

### Code Review Findings

#### Matches Plan:

- The ledger template has seven fields, each list field with its syntax and
  one example.
- The template test pins the template. The examples parse through PP-1051's
  text forms and through the whole gate-change parser.
- The package layout matches the plan:
  - `tasks/shared/baseline_coverage/` holds errors, places, gate changes,
    named commits, the history port, `RefusingHistory`, the wiring, runs,
    observations, accounting, references, lane counts, checks, coverage,
    the report and the document.
- `test_imports.py` holds the import rules.
- The rules match the plan's Decisions:
  - D3 classification and D4 counting, including the source runs.
  - D5 observations, with `sole_leg_count`.
  - D6 the CI-change rule, by the first-parent diff.
  - D8 full-SHA named commits.
  - D9 unreadable runs listed as findings.
  - D10 `--checkout`.
  - D11 exit status.
- The task's signature, help text and body match the plan. The `mise.toml`
  entry is verbatim.
- The fences are in place:
  - `test_mise.py` and `test_workflows.py`.
  - `TestMeasureNamespaceDocs::test_the_coverage_check_is_documented`.
- Every "Enforced at" quote and "Pinned by" test id in the Decision Log, D1
  to D51, resolves verbatim.

#### Deviations from Plan:

- D2, D4, D7, D15 to D18, D20, D21, D22, D25 to D27, D31, D35 to D37, and
  D40 to D51 were recorded during implementation. They include:
  - the task tests in their own module (D50);
  - golden reports as fixture files (D47);
  - the text report rendered from the JSON document (D41).
- Three departures were found in this validation and recorded as new
  entries:
  - **D52**: `sole_leg_count` raises `ValueError` for several legs that
    all report their identities. Its only caller never asks, because such
    a lane is counted by its references.
  - **D53**: a lane source run also counts for its pipeline's checks.
    PP-1051 lists every lane source among `runs`, and D4 counts every run
    in `runs` for its pipeline's checks. Phase 3's "for its lanes only"
    wording conflicted with D4, and D4 holds.
  - **D54**: a `--run` that does not parse is listed under "Runs not
    read" rather than refused. It still exits 1. It is now pinned by
    `test_a_run_that_does_not_parse_is_not_read`.
- Some small public helpers exist that the plan does not name. None of them
  changes behaviour:
  - `place_named`, `scheduled_workflow_named`, `NotAPlaceError`;
  - `PipelineRun.place` and `ScheduledRun.place`, `jobs_not_completed`;
  - `ReadingNotReported.described`, `no_counted_run_of`;
  - `ledger_templates.FIELD` and `ITEM`.

#### Fixes made in validation:

- `tasks/README.md`: the refusal list now names a malformed `--renamed` and
  a checkout whose history cannot be read. It also says where an
  unparseable `--run` goes.
- `test_gate_changes.py`: a new test,
  `test_the_lane_queries_give_every_entrys_items_in_a_shared_pipeline`,
  covers the plan's "each give both entries' items" for
  `lane_removals_of` and `replacements_into`. It was previously tested only
  across pipelines.
- `test_checks.py`: the check source run case now asserts that the run
  shows no lane, the "no reference or lane count is" half of the work
  item's criterion.
- The plan records the full run, the README command verification, D52 to
  D54, and which criterion waits on PP-1027.

#### Potential Issues:

- If a run's commit is absent from a blobless partial clone, `git rev-list
  --ignore-missing` lazily fetches it from the promisor remote. In such a
  checkout, `has_commit` can therefore make a network request and answer
  true. A full clone or a jj workspace behaves as designed.
- The README's jj recipe has a side effect on its first run. `jj git
  import` brings every newly fetched ref into jj's view, the tags the
  fetch brought among them. This is harmless, but it adds many refs.

### Manual Testing Required:

1. README fetch commands: verified.
   - [x] jj form, run verbatim in a throwaway non-colocated `jj git clone`.
     PR #280's head `8fc9e4b963969d7421e9a0125888b048d75c510e` is held by no
     branch.
     - It was absent before.
     - It was still absent after the `git --git-dir="$(jj git root)" fetch`
       alone.
     - `jj log -r 'present(…)'` showed it after `jj git import`.
   - [x] git form, in a throwaway full `git clone`. The commit was absent
     before the fetch and held after.
   - [x] In this workspace, only the read-only forms were run: `jj git root`
     and `jj --ignore-working-copy log -r 'present(…)'`. Both clones were
     deleted.
2. Acceptance against the real inventory, owned by PP-1027:
   - [x] Once PP-1027 has committed the real baseline inventory, run
     `mise run measure:check-coverage` over the baseline `main` run, every
     other lane source run, each check source run, every other run in
     `runs` and the `runtime-pin-guard.yml` run, with no path arguments.
     Expect no missing reference, check or fallen lane, each not-run
     check listed as not run at the baseline, and exit 0.
   - This criterion is the work item's first acceptance criterion and the
     plan's Phase 8 third manual item. Run on 2026-12-23 offline from
     the operator's sealed copies, it reported `Coverage: holds` and
     `API requests: 0` and exited 0. Every other criterion is shown over
     fixtures.
3. Full run, which waited on PP-1053 (PR #323):
   - [x] After PR #323 merged, the bare `mise run` exited 0 on the
     rebased stack.

### Recommendations:

- Optionally note in the README that `has_commit` is unreliable in a
  blobless partial clone.
