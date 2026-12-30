---
type: "pr-description"
id: "395"
title: "[PP-1133] Run the macOS integration and E2E tests only on main"
date: "2026-12-30T16:59:17+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1133"
parent: "work-item:PP-1133"
relates_to: ["work-item:PP-1014"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/395"
pr_number: 395
tags: ["ci", "macos", "github-actions"]
revision: "e5591026dc19b5f7df9a606ee75d0a18beee083a"
repository: "accelerator"
last_updated: "2026-12-30T16:59:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1133] Run the macOS integration and E2E tests only on main

## Summary

A pull request now needs one macOS machine instead of three: the macOS jobs of
`test-integration` and `test-e2e` run only on a push to `main`. GitHub-hosted
macOS machines are scarce. In about four hours on 30 December 2026, 34 of our
62 macOS jobs got no machine, and every merge waited for three of them.

| Job | Pull request | Push to `main` |
| --- | --- | --- |
| `test-unit` | Linux and macOS | Linux and macOS |
| `test-integration` | Linux | Linux and macOS |
| `test-e2e` | Linux | Linux and macOS |

**What is given up.** A fault that only the macOS integration or E2E tests show
is found after the merge. `main` then fails, and no prerelease comes out until
the fault is corrected. The maintainer accepted this on 30 December 2026.

**How to undo it.** Revert the one commit "Run the macOS integration and E2E
tests only on main". It is undone if `main` fails twice because of it. The last
stage of PP-1129, the maintainer's own macOS runner, also puts the jobs back.

## Changes

- `.github/workflows/main.yml`: the two matrices exclude `macos-latest` when
  the event is `pull_request`. Any other event runs both systems. No other job
  changes, and no release job is touched.
- `tests/unit/tasks/test_workflows.py`: a test holds the exact systems of the
  three test jobs for each event. Another holds that `prerelease` and
  `ci-passed` need all three jobs, and that none may be skipped or fail
  quietly.
- `tasks/ci_experiment/generator.py`: the experiment harness refused a job
  whose matrix has an `exclude`. It now accepts one, so it can still repeat
  both jobs on macOS.
- `tasks/shared/baseline_coverage/`: the coverage check no longer expects a
  replacement test in a pipeline whose lane a gate change removed from every
  run. Without this, it reported 12 renamed macOS tests as missing.
- `meta/measurements/PP-1014-experiment-ledger.md`: a gate change records the
  15 macOS lanes and 6 macOS checks that leave pull requests.
- `tasks/README.md`: the table above, the cost, and what a qualifying
  pull-request run no longer proves.

## Context

- Work item: `meta/work/PP-1133-run-the-macos-integration-and-e2e-tests-only-on-main.md`

How the two gates behave:

| Case | `ci-passed` | `prerelease` |
| --- | --- | --- |
| Pull request, every job succeeds | succeeds; the macOS jobs do not exist, so it does not wait for them | does not run |
| Pull request, any job fails, is cancelled or is skipped | fails | does not run |
| Push to `main`, all six test jobs succeed | needs all six | needs all six |
| Push to `main`, a macOS or Linux test job fails | fails | does not run |

## Testing

- [x] The new workflow test failed for both jobs before the change, and passes
      after it.
- [x] `mise run fix && mise run check`, which includes `actionlint`.
- [x] The bare `mise run`.
- [x] The coverage check, on `main` run 52694712179 and pull-request run
      52755491610 with its two macOS jobs taken out: no missing test and no
      fallen lane. That matches the result with the jobs left in.
- [x] This pull request's own check list has a macOS job for the unit tests
      only.
- [ ] The first run on `main` after the merge has all six test jobs.

## Notes for Reviewers

- The exclusion uses the value `none` for other events. No system has that
  name, so nothing is excluded. Only a real push to `main` can show this.
- A pull-request run without the two jobs still qualifies in
  `measure:ci-run`. Its time to `CI passed` is not comparable with that of an
  earlier pull-request run.
- `main` still needs all its macOS machines, so a prerelease can still wait.
