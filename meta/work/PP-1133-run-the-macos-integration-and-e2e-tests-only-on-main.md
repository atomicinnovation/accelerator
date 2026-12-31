---
type: "work-item"
id: "PP-1133"
external_id: "PP-1133"
aliases: ["draft-57bm1b"]
title: "Run the macOS integration and E2E tests only on main"
date: "2026-12-30T16:14:13+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-1014"]
tags: ["ci", "macos", "github-actions"]
last_updated: "2026-12-31T15:59:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1133: Run the macOS integration and E2E tests only on main

**Kind**: Task
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

The macOS jobs of `test-integration` and `test-e2e` run only for a push to
`main`, not for a pull request. This cuts the macOS machines that a pull
request needs from three to one, so that merges stop waiting for machines that
GitHub cannot supply. It lasts until the last stage of PP-1129, the
maintainer's own macOS runner, puts the jobs back.

## Context

GitHub-hosted macOS machines are scarce. In about four hours on 30 December
2026, 34 of our 62 macOS jobs got no machine. Each pull request needs three
macOS jobs before `CI passed` can report, so every merge is held up.

**Decision.** On 30 December 2026 the maintainer, Toby Clemson, decided (D53,
option A) that these two macOS jobs run only on `main` until PP-1129 works.

**Cost, which he accepted.** A fault that only macOS integration or E2E tests
show is found after the merge. `main` then fails, and no prerelease comes out
until the fault is corrected.

**Limit.** If `main` fails twice because of this change, the maintainer has it
undone. A failure counts when a macOS integration or E2E test finds a fault
that a pull request would have shown. A job that gets no machine does not
count.

| Job | Pull request | Push to `main` |
| --- | --- | --- |
| `test-unit` | Linux and macOS | Linux and macOS |
| `test-integration` | Linux | Linux and macOS |
| `test-e2e` | Linux | Linux and macOS |

## Requirements

- In `.github/workflows/main.yml`, leave the macOS job out of
  `test-integration` and `test-e2e` for a `pull_request` event. The job must
  not exist in the run, rather than exist and be skipped.
- Any other event runs both systems. Today the only other event is a push to
  `main`.
- Keep every Linux job, and keep `test-unit` on both systems.
- Leave `ci-passed`, `prerelease` and every release job as they are.
- Record the macOS lanes and checks that leave pull requests as a gate change
  in the PP-1014 experiment ledger, so that the coverage check accounts for
  them.
- Describe the split in `tasks/README.md`.

**Out of scope**: the maintainer's own runner (PP-1129), and any change to
what the tests cover.

**Plan.**

1. Add tests to `tests/unit/tasks/test_workflows.py` for the systems each event
   runs, and see them fail.
2. Exclude `macos-latest` from the two matrices for pull requests.
3. Check the readers of the workflow: the timing record, the coverage
   inventory, the experiment harness and `actionlint`.
4. Add the ledger entry and the README text.

**How to undo it.** The workflow, test, ledger and README changes are one
commit. Reverting that commit puts both jobs back on pull requests. The last
stage of PP-1129 also puts them back, on the maintainer's runner.

## Acceptance Criteria

- [x] Given a pull request, when CI starts, then `test-unit` is the only one
      of the three test jobs with a macOS job, and the check list holds no
      macOS entry for `test-integration` or `test-e2e`.
- [x] Given a pull request on which every job that exists succeeds, when
      `CI passed` runs, then `CI passed` succeeds. When any of those jobs
      fails, `CI passed` fails.
      *Evidence (2026-12-31):* in pull-request run 52825131176, without the two
      macOS jobs, every job that ran passed and `CI passed` (163535098653)
      succeeded. In run 52852792303 only the Linux unit job (163614948706)
      failed, and `CI passed` (163638231284) failed. That branch changes the
      workflow, but not the `ci-passed` job.
- [x] Given a push to `main`, when CI starts, then `test-unit`,
      `test-integration` and `test-e2e` each run on Linux and macOS. The
      first run on `main` after the merge confirms this.
      *Evidence (2026-12-31):* the first run, 52808154059, started all six jobs.
      Five passed, and the macOS integration job (163462750954) was cancelled
      because it got no runner. In the next run, 52815306960, all six passed:
      163487094468 and 163487094495 (unit), 163487094623 and 163487094344
      (integration), 163487094467 and 163487094738 (E2E), Linux first.
- [x] Given a push to `main` on which one of those six jobs fails, then
      `prerelease` does not run, because it still needs all three jobs. The
      workflow test is the evidence; no failure is caused on purpose.
      *Evidence (2026-12-31):*
      `test_the_prerelease_and_the_gate_wait_on_every_test_job` in
      `tests/unit/tasks/test_workflows.py` passes for each of the three jobs.
      In run 52808154059, where the macOS integration job did not succeed,
      `prerelease` was skipped.
- [x] A test in `tests/unit/tasks/test_workflows.py` holds the exact systems of
      each of the three jobs for a pull request and for a push to `main`, as in
      the table, and holds that `prerelease` needs all three.
- [x] Given a pull-request run without the two macOS jobs, when
      `measure:check-coverage` reads it, then it reports no fallen macOS lane
      with the ledger entry, and reports those lanes as fallen without it.
- [x] `tasks/README.md` says which systems each of the three jobs runs on for a
      pull request and for a push to `main`, and until when.

## Open Questions

None.

## Dependencies

- Blocked by: none
- Blocks: none
- Related: PP-1129, the maintainer's own macOS runner. Its last stage puts
  these jobs back on pull requests.
- Related: PP-1014. Its coverage check compares each run with the tests CI ran
  at the baseline, so its ledger must record these jobs as a gate change.
- External: GitHub-hosted macOS machines. A pull request still needs one, and a
  push to `main` still needs them all, so a shortage can still delay both.

## Assumptions

- The required check on `main` stays `CI passed` alone, so a macOS job that
  does not exist blocks no pull request.

## Drafting Notes

- D53 is the maintainer's decision number. The decision is stated here in full.
- PP-1129 is named in the text and not as a typed link, because its file is
  not on `main` yet.

## References

- `.github/workflows/main.yml`
- `meta/measurements/PP-1014-experiment-ledger.md`
