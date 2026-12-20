---
type: "work-item"
id: "PP-1045"
external_id: "PP-1045"
aliases: ["draft-7ygd21"]
title: "Make every CI job report its CPU count and every test lane name its tests"
date: "2026-12-20T17:22:08+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "task"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1020", "work-item:PP-1027"]
relates_to: ["work-item:PP-1015", "codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1039"]
source: "work-item:PP-1020"
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-20T17:22:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1045: Make every CI job report its CPU count and every test lane name its tests

**Kind**: Task
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

Make every job in the CI workflows print its CPU count in one agreed line,
pinned by a workflow invariant, and make every test lane name each test it
executes in its log. The CPU-count line is the only workflow change the CI
timing tool (PP-1020) needs; other epic items edit `main.yml` for their own
reasons. The test-reporter changes are made in tasks, not in the
workflow. It merges first, so that runs that can be
stratified by runner size, and whose lanes can be inventoried by test,
build up while PP-1020 is built and before PP-1027 records the baseline
inventory.

## Context

Child of PP-1014, group "Tooling and preconditions", split out of PP-1020
so that its time-sensitive part can merge and be tracked on its own.

macOS runners come with 3 or 5 CPUs, and the split is bimodal, so the
epic's comparisons are made within one OS and runner-size stratum. Today
only `test-unit` and `test-integration` run `host:cpu-counts`, so only
those jobs can be placed in a stratum. Runs made before this change can
never be stratified for the other jobs.

A lane is one `mise run test:*` leaf on one OS. The baseline inventory
(PP-1027) records every test by identity, and PP-1020 records each lane's
test identities and count. pytest lanes run with `-v`, and nextest and
`cargo test` name each test by default, but Playwright's CI reporter is
`dot` and Vitest's default reporter does not name passing tests. The
Playwright lanes are `test:e2e:visualiser` and
`test:e2e:visualiser:docker`; the Vitest lane is `test:unit:frontend`.

## Requirements

- **The CPU-count line** is the line `host:cpu-counts` prints for logical
  CPUs: `logical CPUs (psutil): <n>`. PP-1020's reader matches it with the
  pattern `logical CPUs \(psutil\): (\d+)` anywhere in a log line, after
  GitHub's timestamp and any mise task prefix. This is the contract
  between this task, the invariant and PP-1020. It assumes GitHub-hosted
  runners, which give each job its own VM, so the online logical count is
  the job's count.
- Every job in `.github/workflows/main.yml` prints the line. Jobs that set
  up the toolchain run `mise run host:cpu-counts` in **the CPU-count
  step**, placed before any step that runs a `mise run` task other than
  `host:cpu-counts`. Jobs
  that do not (`ci-passed`, `approve-release`,
  `deploy-docs`) print the same line as their first step with
  `echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"`, which gives
  the same logical count on GitHub-hosted runners.
- A workflow invariant in `tests/unit/tasks/test_workflows.py` fails if any
  job in `main.yml`, or in any workflow with a push trigger on
  `ci-experiment/**` (PP-1015's experiment workflows), lacks a CPU-count
  step in one of those two forms, placed before any step that runs another
  `mise run` task.
- **Test identities.** Every `test:*` leaf CI runs names each test it
  executes in its log, once, under a name unique within the leaf: a pytest
  node ID, a nextest or `cargo test` test path, or a Playwright or Vitest
  file and title path. Names are unique per test, attempts collapsed: every
  attempt of a retried test carries the same name and counts as one test.
  In a libtest lane, a test is identified by its pass (the `libtest pass:
  <feature-set>` line before it) and its test path. A leaf that runs a
  single check rather than a test runner counts as one test, named by the
  mise task line its log already carries; it needs no change.
- Only the Playwright and Vitest lanes are expected to change. Any other
  lane found not to comply during verification is split into a follow-up
  item rather than fixed here.
- The Playwright and Vitest lanes change their task's reporter to one that
  does this and prints a summary count. The change is made in the tasks,
  not in the workflow, so CI and `default` print the same.
- No test, check or gate is removed or skipped: every lane runs the same
  tests and the workflow's jobs and required checks are unchanged apart
  from the added CPU-count steps.
- The CPU-count change and the reporter changes may merge as separate pull
  requests.

## Acceptance Criteria

- [ ] The workflow invariant passes on `main.yml` and on every workflow
      with a `ci-experiment/**` push trigger. It fails on a fixture
      workflow in which one job lacks the CPU-count step, on one in which
      the CPU-count step comes after a step that runs another `mise run`
      task, and on a fixture with a `ci-experiment/**` push trigger and a
      job without a CPU-count step.
- [ ] A line printed by `mise run host:cpu-counts` and a line printed by
      the shell form each match the contract pattern, and give the same
      count on a Linux and on a macOS GitHub-hosted runner.
- [ ] Given a pull-request run and a `main` run after the CPU-count change
      merges, then every job that started and reached its CPU-count step
      prints the line, including jobs that later failed. Jobs those runs
      do not start (`approve-release`, `release`, `build-docs`,
      `deploy-docs`) are covered by the invariant, so closing this task
      does not wait on a release.
- [ ] Given a CI run after the reporter changes merge, then the log of
      every `test:*` leaf it ran names each test it executed under a name
      unique within the leaf, every attempt of a retried test under the
      same name and counted once, and the number named equals the number
      the runner's summary reports as run: tests that ran to an outcome
      (passed, flaky, failed, timed out or interrupted), with skipped,
      ignored, todo and did-not-run tests left out of both.
- [ ] Given the Playwright and Vitest lanes run locally through `default`,
      then they name each test by the same rule as on CI.
- [ ] Given CI runs of each change's parent commit and its own commit,
      covering every lane on every OS, each lane's runner summary counts of
      tests run and skipped are identical, and each single-check leaf still
      runs once (the parent commit is re-run if it has no run), and
      `main.yml`'s set of jobs and the `ci-passed` job's `needs` differ
      only by the added CPU-count steps.
- [ ] `mise run` exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: none.
- Blocks: PP-1020, which can be built in parallel but merges after this
  task, since its reader relies on the CPU-count line and on lanes naming
  their tests; PP-1027, which records the baseline inventory only after
  both changes merge.
- PP-1015: if this task merges first, PP-1015's experiment workflows must
  include the CPU-count step to pass the invariant; if PP-1015 merges
  first, this task adds the step to them. PP-1015's refinement should
  record the line, and the push trigger on `ci-experiment/**` by which the
  invariant finds its workflows, as requirements.
- Every later item that adds a job to `main.yml` or an experiment workflow
  inherits the invariant and includes the CPU-count step.
- PP-1039 also adds `host:cpu-counts` to a job and refers to PP-1020 as
  the item that adds CPU counts to every job. That work is this task's
  now, and PP-1039's refinement should retarget the reference. PP-1039
  and PP-1033 also edit `main.yml` and may merge first; this change
  rebases onto them.
- PP-961: `default` keeps mirroring CI. The CPU-count line adds no gate,
  and the reporter changes are made in the tasks.

## Assumptions

- Playwright (for example its `list` reporter) and Vitest (for example
  its `verbose` reporter) can name every test and print a summary count
  without a workflow change, such as an uploaded report.

## Technical Notes

- `host:cpu-counts` lives in `tasks/host.py` and prints four counts; only
  the logical CPUs line is the contract.
- The Playwright reporter is set in the `test:e2e:visualiser` and
  `test:e2e:visualiser:docker` tasks (`tasks/test/e2e.py`), and the Vitest
  reporter in `test:unit:frontend` (`tasks/test/unit.py`).

## Drafting Notes

- Split out of PP-1020 at the coordinator's decision (option C), so that
  the precursor changes have their own status and PP-1027 depends on them
  directly.
- Kept the CPU-count change and the reporter changes in one task, since
  both must merge before the baseline and both change only what CI prints;
  each has its own criteria, so progress on either shows.
- Kept the `logical CPUs (psutil)` label on the shell form so that one
  pattern reads every job.
- Counted a single-check leaf as one test named by its leaf, so that every
  lane has identities for PP-1027's inventory.
- Running the Vitest `verbose` reporter showed four `it.each` tables whose
  titles had no case placeholder, so 20 tests printed only 4 names. At the
  coordinator's decision the titles gained `%s`, as their sibling in
  `verdict-variant.test.ts` already had, so every Vitest test has its own
  name; the identity rule was kept, and the same 2697 tests run.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Related: PP-1020 (`meta/work/PP-1020-build-the-ci-timing-tool.md`),
  PP-1027, PP-1015, PP-1039, PP-1033, PP-961
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- Code: `.github/workflows/main.yml`, `tests/unit/tasks/test_workflows.py`,
  `tasks/host.py`, `tasks/test/e2e.py`, `tasks/test/unit.py`
