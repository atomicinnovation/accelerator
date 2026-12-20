---
type: "pr-description"
id: "314"
title: "[PP-1045] Report each CI job's CPU count and name every test in each lane"
date: "2026-12-20T19:54:36+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1045"
parent: "work-item:PP-1045"
relates_to: ["work-item:PP-1020", "work-item:PP-1046"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/314"
pr_number: 314
tags: ["build-system", "ci", "measurement"]
revision: "4a81eb539ef2b146ef53e8e21473836daafba62a"
repository: "accelerator"
last_updated: "2026-12-20T22:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1045] Report each CI job's CPU count and name every test in each lane

## Summary

PP-1020's CI timing tool needs two things from every CI log: the CPU count
of the runner each job ran on, and a name for every test each lane ran. This
PR makes every job in `main.yml` print `logical CPUs (psutil): <n>` before
it runs any other mise task, and makes every `test:*` lane name each test
it runs. Every lane still runs exactly the tests it runs today. Nothing is
removed or skipped, and no retry setting changes.

## Changes

- **The log-line contract is defined once.** The new module
  `tasks/shared/ci_log_contract.py` holds the logical-CPUs label and its
  line pattern, and the `libtest pass` label and its heading pattern.
  `tasks/host.py`, the lane runners, the test-support invariant and, later,
  PP-1020's reader all import it.
- **Every job reports its CPU count.** Each job in
  `.github/workflows/main.yml` gains a `Report the runner's CPU counts` step.
  The 16 jobs that set up mise run `mise run host:cpu-counts` straight after
  mise-action. `ci-passed`, `approve-release` and `deploy-docs` run
  `echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"` with
  `shell: bash` as their first step. These steps are unconditional on
  purpose: a failed job is better than a silently missing line. No job,
  `needs`, `if` or permission changes. `host:cpu-counts` prints the
  `psutil` counts before it asks Node for its parallelism, so a Node failure
  cannot keep the contract line out of the log.
- **`host:cpu-counts` no longer depends on `deps:install:python`.** It needs
  only `psutil` and `invoke`, which mise's postinstall hook already installs,
  so the report adds no `uv sync --all-groups` to any job. A test pins that
  the postinstall syncs the `build` group and that the group provides both.
- **A workflow invariant pins this.** It covers `main.yml` and any workflow
  that a push to a `ci-experiment/` branch would run, whether its push
  trigger is bare, globbed or uses `branches-ignore`.
  `tests/unit/tasks/cpu_count_report_rules.py` models the rules and
  `test_cpu_count_report_workflow.py` enforces them: the step must exist, use
  the right form and name, and come before every step that runs another mise
  task. In a job that sets up mise, the host form must be the first step after
  mise-action. Mutation tests and trigger-shape tests prove that the invariant
  catches violations. `test_host_cpu_counts.py` checks that
  both forms print the same count as `psutil.cpu_count()` on the OS running
  the test.
- **The Vitest and Playwright lanes name each test.** `test:unit:frontend`
  now runs with `--reporter=verbose`. The host and docker Playwright lanes run
  with `--reporter=list`. Any filter selection is still passed last
  (`tasks/test/filters.py`, `unit.py`, `e2e.py`).
- **Each libtest pass is named.** Every `cargo test` pass in a libtest lane
  first prints `libtest pass: <feature-set>`: both `test:unit:visualiser`
  passes (`dev-frontend`, `embed-dist`), `test:integration:visualiser` and
  `test:integration:visualiser-os-watcher`. A test path compiled into both
  unit passes can therefore be told apart by its pass. A test derives each
  pass's feature set from its command and from `Cargo.toml`'s defaults. The
  heading is flushed before cargo starts, so it precedes cargo's own stderr
  in a piped log.
- **Zero-tests detection is tested against real reporter output.** Trimmed
  captures of the new reporters' output, each with a `.version` file naming
  the tool version that produced it, live under
  `tests/unit/tasks/fixtures/test-reporters/`. The existing detection tests
  now also run against these captures. Separate tests fail when Vitest or
  Playwright is bumped without recapturing.
- **Four Vitest `it.each` titles gain `%s`** (`result-variant.test.ts`,
  `ResultBadge`, `StatusBadge`, `VerdictBadge`). Without a case placeholder,
  the 20 cases in these tables printed under only 4 names. See the Phase 2
  observations below. `scripts/parametrised-titles.test.ts` now fails the
  frontend suite if any `it.each`, `test.each` or `describe.each` title in
  the frontend's test source names no case.

## Context

- Work item: `meta/work/PP-1045-make-every-ci-job-report-its-cpu-count-and-every-test-lane.md`
- Research: `meta/research/codebase/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md`
- Plan (decisions D1–D10): `meta/plans/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md`
- Plan review: `meta/reviews/plans/2026-12-20-PP-1045-ci-cpu-count-and-test-identities-review-1.md`
- Validation (result `partial` until the post-merge `main` check holds):
  `meta/validations/2026-12-20-PP-1045-ci-cpu-count-and-test-identities-validation.md`

**Work-item commits for PP-1020 and PP-1046 are included.** PP-1045 and
PP-1046 were split out of PP-1020 on this branch. The first three commits
complete the PP-1020 work item, review it, and promote the split-out drafts
to PP-1045 and PP-1046. They also update the dependencies of the sibling
items under PP-1014 and refresh the Linear sync state. PP-1020's own PR will
be stacked on this one.

### Phase 2 observations

These are the empirical runs made before any lane was changed. All runs were
piped and had `CI=1` set, as on GitHub Actions.

| Run | Result |
|---|---|
| Vitest baseline (`mise run test:unit:frontend`) | `Tests 2697 passed (2697)`, 126 files |
| Vitest `--reporter=verbose` | One line per test, no ANSI codes locally (CI keeps colour codes; see Phase 5). All 2697 tests named, matching the summary. After the title fix below, all 2697 names are distinct. |
| Vitest `-t zzz-no-such-test` | Exits 0 with 2697 ` ↓` lines and `Tests  2697 skipped (2697)`. `vitest_tests_run` reads 0. |
| Playwright host, `dot` reporter | 356 tests: 355 passed, 1 skipped |
| Playwright host `--reporter=list` | One line per result: 355 `✓` plus 1 skipped `-`, all 356 distinct. No `\r` or ANSI redraws. Same summary as `dot`. |
| Playwright `--grep zzz-no-such-test` | Exits 1 with `Error: No tests found` on stdout. Stderr is empty. |
| Playwright docker baseline | 225 passed |
| `test:integration:visualiser` | 20 test binaries and 146 tests, all distinct. No test path appears under two binaries. |
| `test:unit:design-automation` (TAP) | 118 top-level points, all unique |
| `test:integration:design-automation` (TAP) | 39 top-level points, all unique |

The line format of each reporter. The Vitest line is copied exactly from the
capture. The Playwright line shows the format the run recorded, with
placeholders in place of real values.

```
 ✓ src/components/StatusBadge/StatusBadge.test.tsx > StatusBadge > neutral fallback > non-string value null → neutral 0ms
  ✓  N [project] › file:line:col › suite › title (time)
libtest pass: dev-frontend
```

- **Vitest names.** Four `it.each` tables had titles without a case
  placeholder, so the verbose run named 2697 tests but only 2681 distinct
  names. We kept the identity rule ("names are unique per test, attempts
  collapsed") and added `%s` to those titles, as the sibling table in
  `verdict-variant.test.ts` already does. The same 2697 tests run, and all
  2697 names are now distinct.
- **No follow-up needed.** Both node TAP lanes already give every top-level
  point a unique name.
- **Zero-tests detection is pinned against real captures.** These are Vitest
  5.1.0 verbose runs (some ran, nothing ran) and the Playwright 1.59.1
  list-reporter stdout/stderr for a `--grep` that matched nothing.
- **Identity rules.** These are recorded in the PP-1045 work item. A test is
  identified once, with all its attempts collapsed. In a libtest lane, a test
  is identified by its pass and its test path. The CPU-count contract assumes
  GitHub-hosted runners, with one VM per job.

## Testing

- [x] Each phase was built red-green under `test:unit:tasks`, with
  `mise run build-system:check` passing.
- [x] `mise run` exits 0 end to end (`Finished in 488.75s`). An earlier run
  failed only on the debug-binary race in `test:integration:eval-fixtures`,
  which also happens on `main`. After the review response it exits 0 again
  (`Finished in 439.49s`).
- [x] In that run's log, `test:unit:frontend` names 2697 tests, all distinct,
  matching its summary. `test:e2e:visualiser` names 355 passed tests, with
  1 skipped. The `libtest pass:` headings appear before each visualiser
  pass.
- [x] **Phase 5: CI verification**, on this PR's `Main` run `50676436259`
  against the baseline run `50650976209` (`387bbee8`; the branch's parent
  is a `[skip ci]` version bump with no run).
  - [x] All 16 started jobs log exactly one `logical CPUs (psutil): <n>`
    line: 15 in the host form (Linux `4`, macOS `3`) and `ci-passed` in the
    shell form (Linux `4`).
  - [x] On all 44 lane instances, the count of named tests equals the
    summary's run count, with attempts collapsed. In CI, Vitest names 2723
    tests: the 2697 above plus the 26 of `scripts/parametrised-titles.test.ts`,
    which this PR adds.
  - [x] Each lane's run and skip counts match the baseline, except
    `test:unit:tasks` (6805 → 6880) and `test:unit:frontend`
    (2697 → 2723), each accounted for exactly by the tests this PR removes
    and adds.
  - [ ] After merge, the same checks hold on the first `main` run, including
    the jobs that only run on push. The coordinator runs this check.
- Two caveats for anyone reading CI logs: CI keeps ANSI colour codes on
  Vitest and Playwright lines, so strip them first; and mise can split a
  multi-byte glyph into U+FFFD, so don't key on `✓` alone.

## Notes for Reviewers

- The new report step also sits on the release and deploy path
  (`approve-release`, `deploy-docs`). This is deliberate (D4).
- The invariant does not cover `container:` jobs or reusable-workflow
  (`uses:`) jobs. Experiment workflows must declare their steps inline.
  `runtime-pin-guard.yml` is out of scope because it runs only on schedule or
  dispatch.
- The plan's `test_script_arguments` was renamed to
  `npm_test_script_arguments` (D9) because pytest would otherwise collect it
  as a test.
- The work item is closed. The plan stays open until the post-merge `main`
  check holds.
