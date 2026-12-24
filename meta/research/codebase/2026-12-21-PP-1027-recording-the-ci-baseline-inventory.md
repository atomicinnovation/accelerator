---
type: "codebase-research"
id: "2026-12-21-PP-1027-recording-the-ci-baseline-inventory"
title: "Recording the CI baseline inventory end to end, and the gaps that remain"
date: "2026-12-21T13:56:03+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1027"
parent: "work-item:PP-1027"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed"]
topic: "Recording the CI baseline inventory end to end, and the gaps that remain"
tags: ["research", "codebase", "build-system", "ci", "ci-timing", "baseline-inventory", "measurement"]
revision: "8e28e08bc13a0a05211f4346e50f011451a36b28"
repository: "accelerator"
last_updated: "2026-12-21T13:56:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Recording the CI baseline inventory end to end, and the gaps that remain

**Date**: 2026-12-21T13:56:03+00:00
**Author**: Toby Clemson
**Git Commit**: 8e28e08bc13a0a05211f4346e50f011451a36b28 (on top of `main`
at `1522ed9b92`, the PP-1050 merge)
**Branch**: PP-1027 workspace (`workspaces/pp-1027`)
**Repository**: accelerator

## Research Question

For `meta/work/PP-1027-record-the-ci-baseline-inventory.md`: what does
recording the CI baseline inventory need, end to end, using the tooling
that exists (PP-1020's `measure:ci-run`, PP-1050's `main`-run
qualification) or is being built (PP-1051's model and
`measure:baseline-inventory` generator, read by PP-1049), and what gaps
remain?

## Summary

Recording is a mostly manual operator procedure wrapped around two tools.
One tool exists: `measure:ci-run`, which saves a run's copy and builds its
record. The other is still being built: `measure:baseline-inventory`,
which turns the copies and a hand-written choices file into the two
inventory files. The procedure, end to end:

1. **Wait for PP-1051 to merge.** It has finished Phases 1–4 of 8; Phase
   5 is uncommitted work in progress. The task
   `measure:baseline-inventory`, its regeneration code and the
   `mise.toml` registration do not exist yet.
2. **List the window.** List every attempt of every `Main` run from the
   first run on `2022045a`, the overlapping experiment, probe and harness
   runs with their spans, and the pull requests' titles, bodies, branches
   and commits. Also list the merge times of the PP-1014 children and the
   latest `runtime-pin-guard.yml` run. **No tool lists runs**, so all of
   this is hand-run `gh` reads that the operator must log with their
   request counts.
3. **Fetch every named run** with `mise run measure:ci-run --
   <run-id>/<attempt>`: the set, every run left out, and the
   `runtime-pin-guard.yml` run. This is needed because the generator
   reads every named run offline from one copies root, and the index
   holds a digest of every copy.
4. **Write `PP-1014-baseline-inventory-choices.json`** in PP-1051's
   `RecordedChoices` format (format version 1).
5. **Run `measure:baseline-inventory`.** It refuses any run in the set
   that does not qualify, any broken lane invariant and any contradicted
   ancestry. Then commit the three files under `meta/measurements/`, and
   confirm `--check` and `mise run`.

The evidence so far is good:

- PP-1050's four saved `main` copies all qualify when read offline with
  today's tool (re-read for this research, `API requests: 0`):
  `50686327383`, `50708091811`, `50710528049` and `50716900970`.
- In all four, `check-measure-harness` succeeded and every
  `macos-latest` job ran on 3 CPUs.
- Seven merges to `main` follow `2022045a`, and none of them is a
  PP-1014 improvement. No improvement other than [1] has status `done`,
  and PP-1033 [2] is still a draft. So the window is open, and 5
  qualifying `main` runs look reachable from runs that already happened.

The main gaps:

- **(a)** PP-1051's recorded-choices model cannot hold several facts
  PP-1027 requires:
  - each API read's end time and request count;
  - an overlapping run's attempt and span;
  - the time the listing was taken;
  - a "not merged" PP-1033 marker.
- **(b)** The tool's macOS 3-CPU rule judges only the judged jobs of a
  `main` run. PP-1027 says "every macOS job, judged or not".
- **(c)** Several things are unsupported and fall to the operator by
  hand: listing runs, enforcing the request budget, and gathering one
  copies root.
- **(d)** Provisional (awaiting-approval) `main` copies are replaced by
  any later online read, which changes their digests. Their pending
  approvals fail after 30 days.
- **(e)** Preservation of the copies (PP-1029) does not yet cover the
  baseline runs.

## Detailed Findings

### 1. What exists today: `measure:ci-run` (PP-1020)

- **Invocation:**
  `mise run measure:ci-run -- <run-id>[/<attempt>] [--offline] [--copies <root>] [--record <path>]`
  (`tasks/measure.py:3955-4024`, `tasks/README.md:970-974`).
  - The copy is written to `.accelerator-measure/ci/<run-id>/attempt-<n>/`
    (`tasks/shared/ci_timing/locations.py:8-17`), which is gitignored
    (`.gitignore:84`).
  - A non-default `--copies` root is read-only, and the tool never
    fetches into it (`tasks/shared/ci_timing/read_path.py:9-25`).
  - Stderr gets exactly `API requests: <n>`, on success and on refusal
    (`tasks/measure.py:3920-3929`).
  - It prints no start or end time and no rate-limit headroom.
- **Which runs it accepts** (`tasks/shared/ci_timing/run_copy.py:414-435`):
  - Completed attempts of any conclusion: success, failure, cancelled
    and the others.
  - `waiting` attempts, provisionally. Each job's log is fetched on its
    own, the manifest records `taken_awaiting_approval: true`, and the
    CLI prints `Provisional: …`.
  - An attempt that is `in_progress` or `queued`, or a waiting attempt
    with another job still running, is refused with
    `RunNotCompletedError`. So a run cannot be in the set, or left out,
    until it is settled.
- **Re-fetching:**
  - A completed copy is never re-requested (0 requests), so it is in
    effect immutable.
  - A provisional copy is re-requested on every online read. Once the
    run completes, or its job listing changes, the copy is replaced
    whole (`run_copy.py:402-435`). This is why PP-1050's plan says never
    to re-read the evidence copies online.
- **Other workflows:**
  - Nothing is specific to `Main`, and nothing checks which workflow a
    run belongs to (`record.workflow_path` is recorded but never
    checked).
  - A `runtime-pin-guard.yml` run reads as one job, `Guard vendored
    runtime pins`. Its CPU count is not reported, because the job has no
    `host:cpu-counts` step. It has no lanes, and no holder lookups,
    since its concurrency is set at workflow level
    (`.github/workflows/runtime-pin-guard.yml:15-22`).
  - It never qualifies (`NO_REQUIRED_CHECKS_GATE`). That is acceptable:
    PP-1051's D14 requires qualification only of runs in the set.
- **Request cost:**
  - A completed run with no extras costs 4 requests: the attempt, the
    jobs page, the logs zip and the workflow file.
  - A `main` run also pays holder lookups for jobs in a concurrency
    group (`prerelease`, `release`, `deploy-docs`). Each lists up to 30
    days of runs and fetches a jobs page per candidate
    (`concurrency_wait.py:52-69, 148-154, 175-197`).
  - A provisional read pays one request per job log.
  - PP-1050's evidence copies hold 29–32 API files each, so about 30
    requests per provisional `main` run.
  - There is no throttling, retry or rate-limit read anywhere in
    `tasks/shared/ci_timing/`.
- **Listing runs: absent.** No task lists the runs of a workflow in a
  window, a run's attempts, PR metadata or merge times. The only
  listing code is the internal holder lookup and
  `tasks/ci_experiment/runs.py:158-177`.

### 2. Qualification after PP-1050

`tasks/shared/ci_timing/qualification.py`:

- **Main runs.** A `push` run whose workflow has a `prerelease` job is
  judged as `MergeTarget` (`qualification.py:85-97`).
  - The judged jobs are `needs_closure(prerelease)` plus the needs of
    `CI passed`.
  - `approve-release`, `release`, `build-docs`, `deploy-docs`,
    `ci-passed` and `check-measure-harness` are not judged.
  - A run still waiting on `Approve release` therefore qualifies.
- **Every other run** (pull requests, schedule, dispatch) is judged as
  `WholeRun`. The run's conclusion must be `success`
  (`qualification.py:21-38`).
- **The macOS 3-CPU rule.** `_cpu_reason` applies only when
  `judgement.judges(job)` (`qualification.py:100-128`).
  - It covers only jobs whose OS is read as `macos`.
  - `macos-15-intel` is read as `macos-intel`
    (`tasks/shared/ci_timing/reading.py:50-64`) and is exempt. In the
    saved runs, the darwin-x64 smoke job runs on 4 CPUs.
- **The rule re-run on saved copies.** Run offline over the four
  read-only evidence copies in `~/.local/share/accelerator/ci-copies/`,
  with records written to a scratch path, today's tool gives each one
  `{"qualifying": true, "reasons": []}` and `API requests: 0`. The
  records saved in those copies still hold the pre-PP-1050 verdict
  ("an environment approval is still pending"). `record.json` is rebuilt
  on every read and is excluded from PP-1051's copy digest, so this does
  not matter.

| Run | Commit | Merge | `check-measure-harness` | macOS (`macos-latest`) CPUs |
|---|---|---|---|---|
| 50686327383/1 | `2022045a6b` | #314 PP-1045 | success (both OSes) | 3 on every job |
| 50708091811/1 | `49eb86db8a` | #317 PP-1047 | success | 3 |
| 50710528049/1 | `ef4a91340e` | #316 PP-1015 | success | 3 |
| 50716900970/1 | `5682cc351c` | #319 PP-1020 | success | 3 |

Merges to `main` since `2022045a`, as this workspace's `main` shows them:

- #314;
- #318 (`77fa354def`, PP-1045's post-merge check);
- #317;
- #316;
- #319;
- #320 (`6646e81300`, PP-1015);
- #321 (`1522ed9b92`, PP-1050).

None is an improvement. The `main` runs of #318, #320 and #321 have no
saved copy yet. They are the remaining `main` candidates seen locally;
`origin` may hold more.

### 3. What is being built: PP-1051's generator

Sources: the plan
`workspaces/pp-1051/meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
and its code (read-only).

- **Progress.** The plan's automated criteria for Phases 1–4 are ticked:
  - the shared module `tasks/shared/ci_timing/baseline_inventory.py`;
  - single-set figures behind a `compare-ci` golden;
  - the recorded choices, copy digests and ancestry;
  - jobs and baseline checks.

  Phase 5 (derived runs, tests, lanes and invariants) is uncommitted
  work in the pp-1051 working copy. Phases 6–8 have not started:
  figures, assembly and the index, and the task with its fixture, fences
  and README. `mise.toml` has no `measure:baseline-inventory` yet.
- **The task.** As planned (plan 2215-2292):

  ```
  mise run measure:baseline-inventory -- [--copies <root>] [--choices <file>] [--output <dir>] [--check]
  ```

  - Defaults: `.accelerator-measure/ci/`,
    `meta/measurements/PP-1014-baseline-inventory-choices.json` and
    `meta/measurements/`.
  - It reads every named run with `record_for(..., offline=True)` from
    one read-only `CopySource`, and its workflow text from the copy.
  - It computes the copy digests, confirms the ancestry, then assembles
    and renders both files.
  - `--check` raises `StaleBaselineInventoryError` on any difference.
- **Refusals the operator will meet:**
  - `UnqualifiedRunInSetError`, for any run in the set (D14);
  - `NoBaselineMainRunError`, when no `main` run in the set has a green
    `check-measure-harness`;
  - `NoPullRequestRunError`;
  - `LaneIdentitiesNotReportedError` and `LaneCountMismatchError` for a
    lane source run (D23);
  - `JobLanesNotReportedError` or `JobTasksNotReportedError` for any
    job that ran in any run of the set;
  - `AncestryContradictionError`;
  - `IncompleteRecordedChoicesError`;
  - `UnreadableRunnerOsError`.
- **Derived runs.** The task derives these itself:
  - the baseline `main` run: the latest `main` attempt in the set with a
    green `check-measure-harness`, latest by attempt time, which is
    `created_at` for attempt 1 and `attempt_started_at` otherwise (D15);
  - the check source runs;
  - the lane source runs.
- **Copy digest** (D16, `tasks/shared/baseline_inventory/copy_digest.py`):
  `sha256` over every file in the attempt directory except
  `record.json`. It therefore survives an offline re-read, and changes
  if a provisional copy is replaced.
- **The recorded choices**
  (`workspaces/pp-1051/tasks/shared/baseline_inventory/choices.py`) hold:
  - `repository`, `the_set` and `runs_left_out` (`run`, `window_rule`);
  - `runtime_pin_guard_run` and `cut_off`;
  - `first_improvement_merge` (`item`, `commit`, `merged_at`) or null;
  - `children_checked` (`items`, `checked_at`);
  - `api_reads` (`at`, `request`, `outcome`, `detail`);
  - `pull_request_evidence` (`run`, `evidence` as free text);
  - `contract_fixes` and `contract_bugs`;
  - `overlaps` (`run`, `overlapped_by: [{run_id, kind}]`);
  - `ancestry_markers` (`name`, `commit`, where the commit must be a
    full SHA);
  - `ancestry` (`run`, `recorded_at`, `contains: [{marker, contained}]`).

  Cross-checks: no run may be both in the set and left out; every named
  run must be accounted for; every run in the set needs ancestry; every
  marker must be known. In assembly, every pull-request run in the set
  needs evidence, and every run must be a `pull_request` or `push` run.
- **Ancestry** is checked through the shared `JjHistory` and
  `GitHistory`, which gain `has_commit` and `is_ancestor` (D17). When
  either commit is absent, as for a deleted PR branch in a jj workspace,
  the recorded value is used.

### 4. What PP-1049 needs from the recording

Source: the plan in `workspaces/pp-1049`, read-only.

- It reads only `PP-1014-baseline-inventory.json`, through PP-1051's
  module. It reads neither the index nor the choices.
- It trusts each source run's qualification as recorded, so PP-1027 must
  record with PP-1050's rule in force. It already is on `main`.
- **The `runtime-pin-guard.yml` run.** A check counts as running there
  only if its job completed. A cancelled run would leave its checks
  "missing" unless they carry a `NotRun` marker. So PP-1027 should pick
  a run whose job completed.
- **Its manual acceptance against the real baseline** needs:
  - the baseline runs' copies, from the recording workspace's
    `.accelerator-measure/ci/` or from PP-1029, or GitHub's logs within
    about 90 days;
  - a checkout holding the baseline commit.

  Its plan's command (plan L1859) names fewer runs than its work item
  does. That is PP-1049's to fix, not PP-1027's.
- PP-1049 changes no production code under `tasks/shared/ci_timing/`,
  so it cannot break regeneration.

### 5. The operator's procedure, mapped to the tooling

| PP-1027 requirement | Supported by | Gap |
|---|---|---|
| List every `Main` attempt from the first run on `2022045a` to the cut-off | nothing | Hand-run `gh api …/workflows/main.yml/runs?created=…`, plus each run's attempts. |
| Overlapping experiment, probe and harness runs, with spans | nothing | Hand-run listing of `ci-experiment/` branches and the workflows PP-1043, PP-1015 and PP-1034 added. The choices hold no span and no attempt (see Gaps). |
| PR no-improvement evidence (title, body, branch, commits; patterns) | nothing | Hand-run `gh pr view` and commit listing, and a case-insensitive search for `PP-NNNN` and `[n]`. The result is free text in `evidence`. |
| First improvement merge, children checked | nothing | The work items show no improvement except [1] is done. Merge times come from GitHub. |
| Fetch every named run | `measure:ci-run` | Every run left out must be fetched too, because the task reads each named copy. Runs still in progress cannot be fetched. |
| Log every API read with start, end and request count | the `API requests:` line only | The choices model has no end time and no count (see Gaps). There is no rate-limit read. |
| Qualification of the set | `qualification.py`, D14 refusal | The macOS-CPU scope differs (see Gaps). |
| Baseline `main` run has a green `check-measure-harness` | D13 derivation, `NoBaselineMainRunError` | None. All four saved `main` runs have it green. |
| Lanes meet PP-1045's contract in the lane source runs | D23 refusals | None, provided the lanes are clean. Any break is raised as a bug that blocks PP-1027. |
| `runtime-pin-guard.yml`: latest run before the baseline `main` run | the choices' `runtime_pin_guard_run` | The operator must predict which run the task will derive as baseline before choosing it. The task does not check "latest". |
| Runner labels in `main.yml` at the baseline commit equal those the runs ran on | records' `runner_labels` | Checked by hand. No tool compares them. |
| Copy digest for every named run | D16 | None. |
| Offline regeneration, byte for byte, with `API requests: 0` | `--check` | All copies must sit under one `--copies` root (see Gaps). |
| Budget: ≤1,000 requests in any 60 minutes | nothing in `ci_timing` | Scheduled by hand. The cap exists only in `tasks/ci_experiment/`. |

## Gaps and Risks

1. **PP-1051 is not merged.** The task does not exist yet (Phases 5–8
   remain), so PP-1027 cannot finish. Fetching and listing can start
   before it merges; the choices format is already fixed in Phase 3.
2. **The recorded-choices model cannot hold several facts PP-1027
   requires.** These all live in PP-1051 Phase 3 code, which is already
   committed:
   - `ApiRead` has a single `at`, with no end time and no request count.
     PP-1027's criterion needs "start and end times and request count",
     and a check that no 60-minute window holds more than 1,000. The
     facts could be squeezed into the free-text `detail`, but then no
     code can sum the windows.
   - `OverlappingRun` holds `run_id` and `kind` only. PP-1027 asks for
     overlapping runs "by `<run-id>/<attempt>`" with their spans "listed
     in the index".
   - There is no field for the time the operator listed the runs, which
     the index must record beside the cut-off.
   - There is no structured place for the patterns searched. They can go
     in the free-text `evidence`.
   - `LeftOutRun.window_rule` is a required string, even for a run left
     out only for the tool's reasons. A convention is needed, such as
     "does not qualify".
3. **PP-1033 has no merge commit.** `AncestryMarker.commit` must be a
   full SHA, so "does not contain PP-1033's merge" cannot be recorded
   while PP-1033 is unmerged. The likely answer: leave the marker out,
   and let the index say that PP-1033 had not merged by the cut-off. But
   then the index must state it, and nothing in the choices says so.
4. **The macOS 3-CPU rule's scope differs.** PP-1027 defines a
   qualifying run as one where "every macOS job in the run, judged or
   not, ran on a 3-CPU runner", and says a run with a 5-CPU macOS job
   "does not qualify". The tool, after PP-1050, applies the CPU rule
   only to judged jobs. In a `main` run, a 5-CPU `check-measure-harness
   (macos-latest)` therefore still qualifies, enters the set, and is
   never shown in the 5-CPU section. PP-1051 assumes that every
   qualifying run's macOS jobs are on 3 CPUs (D20). Separately, "macOS"
   in PP-1027 does not say whether it covers the Intel smoke job, which
   runs on 4 CPUs and which the tool reads as `macos-intel` and exempts.
   No saved run hits the first case yet.
5. **One copies root.** The task reads a single `--copies` root, but the
   copies live in two places:
   - PP-1050's four evidence copies, read-only (mode `0555`), in
     `~/.local/share/accelerator/ci-copies/`;
   - new fetches, which land in this workspace's `.accelerator-measure/ci/`
     (it does not exist yet).

   The operator must merge them into one root. Copying keeps digests the
   same, since `record.json` is excluded. `measure:ci-run` never writes
   into a non-default root, so it cannot fetch into the evidence root.
6. **Provisional `main` copies are fragile.** Every green `main` run
   waits on `Approve release`, so its copy is provisional.
   - An online re-read replaces the copy once the approval resolves,
     which changes the digest.
   - Pending approvals fail after 30 days, from about mid-January 2027
     for these runs.
   - Fetches must be made once and then only read offline. This matches
     PP-1027's "inconclusive" clause and PP-1050's advice.
   - If an approval resolves before a run is first fetched, the copy is
     a completed one. That job is then not "awaiting approval", and its
     `NotRun` reason differs. The result is still valid but mixed.
7. **The request budget is unenforced.** The tool has no throttling. A
   provisional `main` fetch costs about 30 requests, and holder lookups
   on `main` can add more.
   - Estimate for listing plus about 7 `main` runs, a few dozen
     pull-request runs and every left-out attempt: a few hundred to
     about a thousand requests.
   - The operator must spread the fetches over hours and record
     rate-limit use before and after the hand-run listing reads.
   - The budget is shared with PP-1029, PP-1046, PP-1043 and PP-1015's
     harness.
8. **The listing is fully manual.** Completeness (every attempt in the
   window accounted for) rests on hand-run `gh` reads. Nothing checks a
   mistyped run ID from another workflow. PP-1027 forbids adding code,
   so any helper script stays outside the repository.
9. **Preservation.** PP-1029 is still a draft and does not cover the
   baseline runs. The copies will live on one machine. Logs expire about
   90 days after each run, from late March 2027, and earlier for an
   older `runtime-pin-guard.yml` run.
10. **Timing.** Every improvement is blocked on PP-1027. Things that
    could reset or close the window:
    - a PP-1045 contract fix for a break in a lane source run, which
      resets it;
    - PP-1033 merging mid-window, which is allowed and is recorded per
      run.

    The organisation's Actions budget (cache read-only from about 22–28
    December) does not block recording.
11. **Minor.** The `--record` help text in `tasks/measure.py:3968-3970`
    says the record goes to "whichever root the copy was read from". The
    code always writes it under the default root.

## Code References

- `tasks/measure.py:3955-4024`: the `measure:ci-run` task, its flags,
  output and `Provisional:` line
- `tasks/measure.py:3920-3929`: `counted_refusals`, which prints
  `API requests: <n>`
- `tasks/shared/ci_timing/read_path.py:9-44`: fetch only into a writable
  root that is not offline; `record_for`
- `tasks/shared/ci_timing/run_copy.py:402-435`: the settle and refetch
  rules, replacing provisional copies and refusing unfinished runs
- `tasks/shared/ci_timing/qualification.py:85-128`: `MergeTarget` and
  `WholeRun`, with the CPU rule limited to judged jobs
- `tasks/shared/ci_timing/reading.py:50-64`: the runner label to OS
  mapping (`macos-intel`)
- `tasks/shared/ci_timing/concurrency_wait.py:52-197`: holder lookups,
  the source of extra requests on `main` runs
- `tasks/shared/ci_timing/locations.py:8-17`: the default copies root
- `.github/workflows/runtime-pin-guard.yml:1-22`: daily cron at
  `17 6 * * *`, `workflow_dispatch`, a single ubuntu job
- `.github/workflows/main.yml:926-935, 969-989, 1135-1181`: the Intel
  smoke matrix, `prerelease` and the `publish` and `release`
  environments
- `workspaces/pp-1051/tasks/shared/baseline_inventory/choices.py`: the
  `RecordedChoices` model (format version 1)
- `workspaces/pp-1051/tasks/shared/baseline_inventory/copy_digest.py`:
  the copy digest

## Architecture Insights

- The design separates **capture**, **choice** and **derivation**:
  - capture is `measure:ci-run`, whose copies are immutable once
    complete;
  - choice is the operator's `RecordedChoices` JSON, the only
    hand-written input;
  - derivation is `measure:baseline-inventory`, which is offline,
    byte-stable and refuses on invariant breaks.

  PP-1027 is purely the choice step plus running the other two. Every
  fact no copy carries must therefore be expressible in the choices
  model, which is why gap 2 matters.
- Qualification is computed by the record builder, never by the
  generator. A rule change such as PP-1050 needs no re-fetch: an offline
  re-read updates `record.json`, and the copy digest ignores it.
- Provisional copies are the one mutable case, and `main` runs are
  always provisional at first fetch while every merge waits on release
  approval.

## Historical Context

- `meta/work/PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release.md`:
  done. It says PP-1027 records from saved copies read offline, and
  warns that approvals expire after 30 days.
- `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`:
  the evidence-preservation script and its `SHA256SUMS`. It says never
  to read the evidence copies online.
- `meta/work/PP-1020-build-the-ci-timing-tool.md`: per-fetch request
  costs. The inventory is the artefact that lasts.
- `meta/work/PP-1029-preserve-the-reference-runs-logs.md`: draft. It
  does not mention the baseline runs.
- `meta/reviews/work/PP-1027-record-the-ci-baseline-inventory-review-1.md`:
  10 passes, final verdict COMMENT. The minors left open include no
  time-box on waiting, "run" used for "attempt", and PP-1029's edge.
- `meta/measurements/PP-1014-experiment-ledger.md`: has no entries. Its
  "Gate change" template names baseline tests, but the ledger has no
  link to the inventory.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`: the
  epic's research. Its "gate inventory" idea is the inventory's
  ancestor.
- `workspaces/pp-1051/meta/research/codebase/2026-12-21-PP-1051-baseline-inventory-model-and-generator.md`:
  the generator's research.

## Open Questions

1. Should PP-1051, still in progress, extend `RecordedChoices` (bumping
   to format version 2 before anything is committed) so it can hold:
   - each API read's start, end and request count;
   - an overlapping run's attempt and span;
   - the listing time;
   - an unmerged-marker state for PP-1033?

   Or should PP-1027 be loosened so that free text in `detail` and
   `evidence` suffices?
2. Which macOS-CPU rule governs the set? PP-1027's "every macOS job,
   judged or not", or the tool's judged-jobs-only rule after PP-1050?
   And does "macOS" include the `macos-15-intel` smoke job on 4 CPUs?
   If PP-1027's text stands, either the tool or PP-1051 must exclude a
   `main` run with an unjudged 5-CPU macOS job. If the tool's rule
   stands, PP-1027's definition needs rewording.
3. Should the four PP-1050 evidence copies in
   `~/.local/share/accelerator/ci-copies/` be the baseline's `main`
   copies, copied into the recording root? Their digests were fixed
   while the runs were pending. Or should the operator re-fetch them,
   which, once approvals resolve, gives different but complete copies?
