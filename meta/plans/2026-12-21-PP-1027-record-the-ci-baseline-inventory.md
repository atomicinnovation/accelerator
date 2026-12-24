---
type: "plan"
id: "2026-12-21-PP-1027-record-the-ci-baseline-inventory"
title: "Record the CI Baseline Inventory Implementation Plan"
date: "2026-12-21T14:03:47+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1027"
parent: "work-item:PP-1027"
derived_from: ["codebase-research:2026-12-21-PP-1027-recording-the-ci-baseline-inventory"]
relates_to: ["work-item:PP-1051", "work-item:PP-1049", "work-item:PP-1050", "work-item:PP-1029", "work-item:PP-1020"]
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
revision: "3d0277a616c468098e86f88ccec994e711e8dd86"
repository: "accelerator"
last_updated: "2026-12-23T00:00:15+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record the CI Baseline Inventory Implementation Plan

## Overview

PP-1027 records the PP-1014 baseline inventory. It chooses and fetches
the runs, writes the operator's recorded choices, runs PP-1051's
`measure:baseline-inventory` over the saved copies, and commits the
inventory, its index and the recorded choices under
`meta/measurements/`.

The research found that, with PP-1051's generator as planned, the
recording cannot meet the work item:

- Its recorded choices hold several required facts only as free text,
  or not at all.
- The tool's macOS rule is looser than the work item's.
- Nothing checks the listing, the window, the request budget or the
  choice of scheduled run.

The coordinator settled those questions (Decision Log D1 to D3), so
this plan does three kinds of work:

1. **Operator work that can start now.** Amend the work items. Gather
   one copies root holding PP-1050's four evidence copies. List the
   window. Save the listing and pull-request evidence verbatim. Fetch
   every named run once. All of this runs through one fail-closed
   operator script.
2. **Code that waits for PP-1051 to merge.** A format version 2 of the
   recorded choices, and generator checks that refuse anything the
   inventory cannot vouch for. Then the real recording and the commit.
3. **Storing each test once.** The recorded inventory came to 23.5 MB,
   93% of it per-OS references that repeat each test's leaf, name and
   source run. The user decided on 2026-12-22 that, before the PR,
   PP-1027 stores each test once and derives its references, in an
   inventory format version 2 split into one test file per leaf
   (Phase 8, Decision Log D62–D68).

## Current State Analysis

- `measure:ci-run` (PP-1020) saves a run's copy under
  `.accelerator-measure/ci/<run-id>/attempt-<n>/` and builds its record
  (`tasks/measure.py:3957-4024`). A non-default `--copies` root is read
  only (`tasks/shared/ci_timing/read_path.py:19-25`). The task writes
  `API requests: <n>` to stderr, on success and on failure
  (`tasks/measure.py:3929`), and prints no times.
- A provisional copy, taken while `Approve release` waits, is replaced
  whole by any later online read once the run settles
  (`tasks/shared/ci_timing/run_copy.py:402-435`). Every green `main` run
  waits on that approval, so every `main` copy is provisional when it is
  fetched.
- PP-1050 qualifies a `main` run on its prerelease's needs closure
  (`tasks/shared/ci_timing/qualification.py:85-97`). Its CPU rule,
  `_cpu_reason` (`qualification.py:100-110`), applies only to judged
  jobs whose OS reads `macos` (`qualification.py:112-128`,
  `reading.py:53-64`). `macos-15-intel` reads as `macos-intel` and is
  exempt.
- PP-1050's four evidence copies, `50686327383`, `50708091811`,
  `50710528049` and `50716900970`, sit read-only (`0555`/`0444`) in
  `~/.local/share/accelerator/ci-copies/`. Beside them is a `SHA256SUMS`
  of 129 lines covering every file but `record.json`. Each copy
  qualifies offline under today's tool, has a green
  `check-measure-harness`, and ran every `macos-latest` job on 3 CPUs.
  Each copy's `copy.json` records `taken_awaiting_approval: true`.
- PP-1051 (in `workspaces/pp-1051`, not merged) has committed its
  Phases 1–4: the shared module, single-set figures, the recorded
  choices (`tasks/shared/baseline_inventory/choices.py`, format
  version 1), copy digests, ancestry, jobs and checks. Its Phase 5 is in
  progress. Its Phases 6–8 (figures, assembly and the index, the task
  and its fixture) are not started.
- PP-1051's `RecordedChoices` v1 lacks the following:
  - an API read's end time and request count;
  - an overlapping run's attempt and span;
  - the listing time;
  - an unmerged ancestry marker;
  - structured pull-request patterns.

  `LeftOutRun.window_rule` is required free text, even for a run left
  out only for the tool's reasons. PP-1051's `_refuse_unqualified_runs`
  (`derived_runs.py:55-68`) tells the operator to move such a run to
  `runs_left_out` "with the window rule it breaks".
- No tool lists runs, checks a run's workflow, checks the window or
  checks the request budget.
- PP-1049's work item in `workspaces/pp-1049` already holds the updates
  that PP-1027's Dependencies section asks of it: the lane and check
  source runs, the `runtime-pin-guard.yml` run, not-run markers, and
  PP-1050. PP-1029's work item does not yet mention the baseline runs.

## Desired End State

- `meta/measurements/` holds `PP-1014-baseline-inventory.md`,
  `PP-1014-baseline-inventory.json` (inventory format version 2), one
  test file per leaf under `PP-1014-baseline-inventory/tests/`, and
  `PP-1014-baseline-inventory-choices.json` (choices format version 2),
  exactly as `measure:baseline-inventory` wrote them. Each baseline test
  is stored once; its per-OS references are derived from the lane
  sources (Phase 8).
- PP-1049's `measure:check-coverage` gives the same report and JSON
  document over the format 2 inventory as over format 1.
- `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check`
  exits 0 offline and prints `API requests: 0`.
- The generator refuses, with a named error, any recorded choices
  document or copies root that breaks a rule this plan lists under
  "Checks the generator makes".
- The copies root is read-only on disk and has a `SHA256SUMS`. The
  operator's Time Machine backups hold a second copy of it. PP-1029's
  work item names the root in its scope.
- `mise run` exits 0.

### Key Discoveries

- Copy digests exclude `record.json`
  (`workspaces/pp-1051/tasks/shared/baseline_inventory/copy_digest.py:4`),
  so copying a copy, or re-reading it offline, keeps its digest.
- `CopySource.saved_attempts` looks only under `<root>/<run-id>/` for
  `attempt-<n>/copy.json` (`tasks/shared/ci_timing/copy_source.py:24-35`).
  Evidence directories beside the run directories in the same root do
  not disturb it. A copy placed at `<root>/<run-id>/copy.json`, with no
  attempt level, is invisible to it.
- `CiRunRecord` carries `workflow_path`, `head_sha`, `event`,
  `created_at` and `attempt_started_at`
  (`tasks/shared/ci_timing/record.py:310-326`). `JobRecord` carries
  `os`, `runner_labels` and `cpu_count` (`record.py:230-256`), but no
  job completion time. That comes from the copy's jobs page, through
  `RunCopy.open(...).jobs`, whose `ApiJob` carries `created_at` and
  `completed_at` (`api_resources.py:117-141`). `RunAttempt`
  (`api_resources.py:40-74`) parses a workflow run only from bytes, so
  the saved listings are read with a model of their own (Phase 6).
- PP-1051's `WorkflowJobSpec` resolves `runs-on: ${{ matrix.os }}` per
  instance (`workflow_jobs.py:63-68`). Most of `main.yml`'s macOS jobs
  take their label that way (`.github/workflows/main.yml:25-26`,
  `110-111`, `739`, `926`). One job uses a compound expression
  (`main.yml:210`).
- PP-1051's index renders the recorded choices (its plan, Phase 7). Its
  `format-digests.toml` pins the fixture index's digest for each
  `INDEX_FORMAT_VERSION` (its plan, Phase 8). Any change to a merged
  index format bumps that version and adds an entry; an index format
  that has not merged is re-pinned in place (Decision Log D46, D68).
- PP-1051's design decisions and its Decision Log use separate
  numbering. This plan therefore cites them by title: "Which runs must
  qualify", "The macOS sections off 3 CPUs", "Cross-check the recorded
  choices in their model", "Trust a recorded ancestry when either
  commit is absent", and "A run is the baseline only when it lists a
  harness job and every instance succeeded".
- The evidence copies' modification times are the moments PP-1050's
  script copied them, immediately after each fetch: `09:41:04`,
  `09:41:44`, `09:42:22` and `09:43:02` UTC on 2026-12-21. The copies
  hold 29, 32, 32 and 32 saved responses. Each copy's `copy.json`
  (`CopyManifest`, `run_copy.py`) lists those responses in `files`, so
  the generator can count them offline.
- `gh api` (2.89.0, `gh api --help`) has no `--output` flag. Its answer
  goes to stdout. `--paginate --slurp` wraps every page, even a single
  object, in an array, so a single pull request is read without them.
- GitHub returns at most 1,000 runs for a run listing filtered by
  `created`, whatever its `total_count` says. A listing is kept under
  that cap by splitting its `created` range into dated slices.
- PP-1051's `WorkflowJobSpec` resolves an instance's labels only in its
  private `_labels(combination)`, used by `os_of`
  (`workspaces/pp-1051/tasks/shared/baseline_inventory/workflow_jobs.py`).
- PP-1051's refusals end their messages with a remedy in prose only, and
  its `counted_refusals()` maps them for its task tests.

## What We're NOT Doing

- Changing PP-1051's in-flight plan or its workspace. The v2 change
  lands in PP-1027's branch after PP-1051 merges.
- Changing the CI timing tool's qualification. The tool's judged-jobs
  rule stays as PP-1050 left it. The stricter macOS rule lives in the
  inventory path only. Through Phase 7, the single change under
  `tasks/shared/ci_timing/` is renaming `_cpu_reason` to the public
  `macos_cpu_reason`, with no change in behaviour (Decision Log D14).
  Phase 8 changes the inventory's stored form in
  `tasks/shared/ci_timing/baseline_inventory.py` (Decision Log
  D62–D68), and adds `UnwritableBaselineInventoryError` to
  `errors.py`, and nothing else there.
- Fetching the four evidence runs online, re-reading them online, or
  modifying `~/.local/share/accelerator/ci-copies/`.
- Approving, rejecting or cancelling a release approval, or running a
  release job.
- A tool that lists runs. The listing is an operator script whose saved
  output the generator checks (Decision Log D6).
- PP-1049's check, or editing PP-1049's work item here. Its updates are
  in its own branch.
- Preserving copies beyond the operator's machine and its backups.
  PP-1029 does that.
- Fixing the `--record` help text of `measure:ci-run`
  (`tasks/measure.py:3966-3970`). It is a follow-up (Decision Log D12).
- Reading inventory format 1 once format 2 lands, compressing the
  inventory, or changing the shape of its runs, lanes, pipelines or
  checks (Decision Log D65).
- Changing PP-1049's production code, its report or its JSON document.
  Phase 8 adapts only its test builders.

## Implementation Approach

### Which phases wait for PP-1051

| Phase | Waits for PP-1051 to merge |
|---|---|
| 1. Amend the work items | no |
| 2. Gather the copies root with the evidence copies | no |
| 3. List the window, save the evidence and fetch every named run | no |
| 4. Recorded choices format version 2 | yes |
| 5. Baseline qualification, window, workflow and runner-label checks | yes |
| 6. Listing, pull-request, window-rule, read-log and budget checks | yes |
| 7. Record and commit the inventory | yes (and Phases 1–6) |
| 8. Store each test once, one file per lane | yes (and Phase 7, and PP-1049) |

Phases 4–6 change `tasks/shared/baseline_inventory/` and PP-1051's
fixture. Both exist only once PP-1051 merges. Each phase is a
self-contained change that leaves `mise run` green, including its
`tasks/README.md` update, so each can merge on its own.

Phase 4 begins by reconciling this plan with PP-1051 as merged. Every
seam named here is checked against the merged code: `inventory_files`,
`derive_runs`, `confirm_ancestry` and the run commits it is given, the
assembly and index modules, `WorkflowJobSpec`, `counted_refusals()`,
`format-digests.toml`, `InventoryInputs` and the test builders. Any
rename is carried into Phases 4–6 before the first red test. The
reconciliation also copies lines of the read log into
`tests/unit/tasks/fixtures/baseline-inventory/read-log-sample.jsonl`:
the real log's, if Phase 3 has run, otherwise the Phase 2 rehearsal's
kept log, with one line of every request form. Phase 7 replaces it with
real lines and checks it (Phase 7, "The contract fixture").

If a PP-1045 contract fix resets the window (work item, "The runs"),
the operator repeats Phases 2 and 3 into a new baseline directory, set
through `BASELINE` and named for the fix's merge date. Before any new
read, `carry_read_log <old baseline>` starts the new read log with the
old log's lines, so the budget still counts every read made for the
inventory. Each carried line keeps its span and count; its request is
prefixed `earlier window: ` and its `fetched` moves into `detail`,
because its copy is not in the new root. Nothing in the old root is
modified.

### Locations

```
BASELINE=${BASELINE:-~/.local/share/accelerator/pp-1014-baseline}
COPIES=$BASELINE/copies                       # the one copies root the generator reads
$COPIES/<run-id>/attempt-<n>/                 # run copies, PP-1020's copy.json layout
$COPIES/listings/<name>.json                  # saved listing pages, verbatim
$COPIES/pull-requests/<n>/pull.json           # saved pull request, verbatim
$COPIES/pull-requests/<n>/commits.json        # saved commit pages, verbatim
$COPIES/contending-runs/<run-id>/attempt-<n>/jobs.json
$COPIES/reads/api-reads.jsonl                 # the read log, one ApiRead per line
$BASELINE/SHA256SUMS                          # every file in $COPIES but record.json
$BASELINE/evidence-SHA256SUMS                 # PP-1050's SHA256SUMS, copied
$BASELINE/scratch/                            # records and last outputs; never read by the generator
$BASELINE/scratch/rehearsal/                  # the Phase 2 rehearsal: stub gh and mise, answers, rehearse.sh
$BASELINE/pp-1014-baseline.sh                 # the operator script below
```

The evidence layout's relative paths, and the `request` text each read
of a saved file carries, are defined once, in `saved_evidence.py`.
Phase 4 creates it with the `contending-runs/` path. Phase 6 adds the
listing, pull-request and read-log paths. The test builders and the
operator script use the same names. The request texts are:

| Saved file | `request` of its read |
|---|---|
| `listings/<name>.json` | `listing <name> <API path>` |
| `pull-requests/<n>/pull.json` | `pull request <n>` |
| `pull-requests/<n>/commits.json` | `pull request <n> commits` |
| `contending-runs/<id>/attempt-<n>/jobs.json` | `jobs of <id>/<n>` |
| `<id>/attempt-<n>/` | `measure:ci-run <id>/<n>`, with `fetched` `<id>/<n>` |

A listing's API path carries its `created=<from>..<to>` range, so the
generator reads each listing's scope and dates from its read.
`ListingRequest` both renders and parses this text, and its tests
round-trip it. Phase 4's reconciliation runs the real read log's lines
through `ApiRead` and commits a sample of their request texts as a
contract fixture, which the Phase 6 parser tests read, so the script's
output and the parser are pinned to each other.

New fetches land in the workspace's `.accelerator-measure/ci/`, the only
root `measure:ci-run` writes to. Each is copied into `$COPIES`
immediately after its one fetch, and is never read online again.

### Checks the generator makes

Each refusal derives from `BaselineInventoryRefusedError`, a
`CiTimingRefusedError`, and carries its remedy kind as a class
attribute, `remedy: ClassVar[RemedyKind]`. `__init_subclass__` refuses
a refusal class that does not set its own. Its message names the run,
file or read, and ends `; <remedy>`, the prose remedy. The exception's
`__str__` alone appends the kind, as ` (remedy: <kind>)`, and the task
prints `str(error)` unchanged. The kinds:

- **choices**: correct the recorded choices.
- **evidence**: gather what the generator reads but lacks. That is the
  repository's `main` history (fetch `main`), or a saved file or copy,
  made through Phase 3, "Reopening the root". A file that is saved but
  stale, and whose request can never be read again in the same root, is
  gathered in a new baseline directory, as a window reset is (see
  "Which phases wait for PP-1051").
- **regenerate**: run the task without `--check` and commit its output.
- **stop**: raise a bug, or report to the coordinator; recording waits.

Where the generator derives the value the choices should hold, the
message prints it in JSON, ready to paste.

`regeneration.py` works in this order:

1. **parse**: `read_choices`.
2. `saved_evidence.read_saved_evidence(root, choices)` loads everything
   the root holds beside the run copies into one `SavedEvidence` value:
   the copies present and their manifests, the listings, every saved
   pull request, the contending runs' jobs pages and the read log. It
   owns the root's naming rule: a directory named by a run id is a run
   copy, and `listings/`, `pull-requests/`, `contending-runs/` and
   `reads/` are evidence. No check reads a file.
3. **inputs**: `verification.refuse_unvouched_inputs(choices, evidence)`,
   the checks that need only the choices and the saved evidence. Every
   inputs-stage check takes those two values, so this stage too is
   wired as one list. `refuse_unfounded_copy_manifest_reads` and
   `refuse_unlogged_evidence` come before every check that uses a
   file's read, so those checks may assume each saved file has exactly
   one succeeded read. Until then `SavedEvidence` holds a file's read as
   optional, unset when no read or two reads name it.
4. **records**: `CopiedRuns.read(root, choices, repository)` builds a
   record for every named run: the set, the runs left out and the
   scheduled run. Beside each set run's record it reads that run's jobs
   page, and it reads the workflow text of each set run and of the
   scheduled run. Over the records alone it then runs
   `refuse_foreign_workflow_runs` and PP-1051's
   `_refuse_runs_of_no_pipeline`, moved here from `assembly.py`, so a
   run of another workflow or event is refused before `derive_runs`
   asks its pipeline. It then calls `derive_runs` and
   `confirm_ancestry`, in that order, so every later stage sees derived
   runs and confirmed ancestry. Any `ci_timing` refusal raised while
   reading a copy or building its record (`NoSavedCopyError`,
   `UnreadableRunCopyError`, `IncompleteRunCopyError`,
   `UnknownApiValueError`, `UnmappedJobError` among them) is re-raised
   as `UnreadableNamedRunError`, naming the run. Only each run's copy
   read and record build are wrapped, so a
   `BaselineInventoryRefusedError` raised later in `CopiedRuns.read`
   keeps its own kind. The value holds the
   records, the set runs' `ApiJob`s, the workflow texts, the derived
   runs and the ancestry port.
5. `BaselineWindow.of(choices, copied_runs)` derives the window once:
   its start (the opening run's attempt time), the cut-off, the first
   improvement merge and `horizon_end`, the latest `completed_at` among
   the set's jobs. `horizon_end` is the one name for that time. The
   window answers whether an attempt time falls in it, and which dates
   each listing scope must cover.
6. **runs**: `verification.refuse_unvouched_runs(choices, evidence, copied_runs, window)`.
   Every runs-stage check takes those four values, in that order, so
   `verification.py` wires each as one entry of a list.
7. Assembly takes the same values through `InventoryInputs`, which gains
   `evidence`, `copied_runs` and `window`. `assemble` takes the derived
   runs from `copied_runs` rather than calling `derive_runs` again, and
   stays pure.

`UnreadableRunnerOsError`, which PP-1051's `checks.py` can raise from
`os_of` during assembly, is caught where assembly is called and
re-raised as `UnreadableJobOsError` (**stop**): the workflow gives an
unrun job no readable OS. So every refusal the task prints is a
`BaselineInventoryRefusedError` and carries a kind.

Every row but the reader rows has its own error. Each row's task case
asserts its error and remedy kind. A reader row's case also asserts the
path of the file the message names.

| Rule | Check | Error | Remedy | Stage | Phase |
|---|---|---|---|---|---|
| Choices are format version 2 and well formed; every pydantic error is listed | `parse_choices` | `UnreadableRecordedChoicesError` | choices | parse | 4 |
| Every succeeded `ApiRead`'s run is in some list; an unmerged marker is never recorded as contained; every run in the set records every marker; the window's opening run and marker are listed and the marker is merged; every run left out for `before-opening-marker` records the opening marker; every contract fix's commit is a merged marker's commit | `RecordedChoices` validator | `IncompleteRecordedChoicesError` | choices | parse | 4 |
| Every recorded contending run has a readable saved jobs page | `read_saved_evidence` | `UnreadableSavedEvidenceError` | evidence | load | 4 |
| Every run named has a readable copy | `CopiedRuns.read` | `UnreadableNamedRunError` | evidence | records | 4 |
| Every unrun job of the baseline and scheduled workflows has an OS its `runs-on` gives | PP-1051's `checks.py`, through `os_of` | `UnreadableJobOsError` | stop | assembly | 4 |
| Children and an unmerged marker were checked at or after the cut-off | `refuse_stale_checks` | `StaleCheckError` | evidence | inputs | 5 |
| The opening marker is the latest contract fix, if any | `refuse_superseded_opening_marker` | `SupersededOpeningMarkerError` | choices | inputs | 5 |
| Every run in the set qualifies, and ran every `macos` job that ran on 3 CPUs | `refuse_unqualified_runs_in_the_set` | `UnqualifiedRunInSetError` | choices | runs | 5 |
| A run left out as `does-not-qualify` does not qualify for the baseline | `refuse_qualifying_runs_left_out` | `QualifyingRunLeftOutError` | choices | runs | 5 |
| Every run in the set, and every run left out other than as `superseded-scheduled-run`, is a `main.yml` run, and the scheduled run and every run left out as `superseded-scheduled-run` are `runtime-pin-guard.yml` runs | `refuse_foreign_workflow_runs` | `ForeignWorkflowRunError` | choices | records | 5 |
| Every run in the set contains the opening marker and started before the first improvement merge | `refuse_runs_outside_the_window` | `RunOutsideWindowError` | choices | runs | 5 |
| The cut-off is the latest attempt time in the set | `refuse_misrecorded_cut_off` | `MisrecordedCutOffError` | choices | runs | 5 |
| Every job instance's `runs-on` resolves to labels | `refuse_changed_runner_labels`, through `labels_of` | `UnresolvableRunnerLabelsError` | stop | runs | 5 |
| The baseline workflow's resolved runner labels equal each set run's workflow's labels, and each set run's recorded job labels | `refuse_changed_runner_labels` | `RunnerLabelsChangedError` | stop | runs | 5 |
| Every listing named, the read log, every saved pull request, and the pull request of every pull-request run and every improvement named are present and readable | `read_saved_evidence` | `UnreadableSavedEvidenceError` | evidence | load | 6 |
| A `copy-manifest` read names a copy with no logged fetch, at most once, and counts its saved responses plus 2 | `refuse_unfounded_copy_manifest_reads` | `UnfoundedCopyManifestReadError` | choices | inputs | 6 |
| Every copy and saved file has exactly one succeeded read naming it | `refuse_unlogged_evidence` | `UnloggedEvidenceError` | stop | inputs | 6 |
| The saved pull request of every improvement that records one was read at or after the cut-off | `refuse_stale_improvement_pull_requests` | `StaleImprovementPullRequestError` | evidence | inputs | 6 |
| `first_improvement_merge` is the earliest merge among the saved pull requests of the improvements other than [1] and [2], and each marker named for an improvement has the standing, commit and `merged_at` of its saved pull request | `refuse_misrecorded_improvement_merges` | `MisrecordedImprovementMergeError` | choices | inputs | 6 |
| Every listing holds every run its `total_count` says, and at most 1,000 | `refuse_incomplete_listings` | `IncompleteListingError` | evidence | inputs | 6 |
| `listing.taken_at` is the latest end among the listing files' reads | `refuse_misrecorded_listing_time` | `MisrecordedListingTimeError` | choices | inputs | 6 |
| `api_reads` holds every line of the read log, unchanged, plus the D8 reads | `refuse_unrecorded_api_reads` | `UnrecordedApiReadError` | choices | inputs | 6 |
| No hour, of any 60 minutes, holds more than 1,000 requests | `refuse_api_request_limit_breach` | `ApiRequestLimitBreachedError` | stop | inputs | 6 |
| Each listing's runs lie in its read's scope and `created` range, and each scope's ranges cover its required dates with no gap | `refuse_uncovered_listing_ranges` | `UncoveredListingRangeError` | evidence | runs | 6 |
| Every listing file was read after the set's latest job completion | `refuse_stale_listings` | `StaleListingError` | evidence | runs | 6 |
| Every listed `Main` attempt the window requires has a copy | `refuse_unfetched_listed_runs` | `UnfetchedListedRunError` | evidence | runs | 6 |
| Every listed `Main` attempt in the window that has a copy is in some list | `refuse_unaccounted_listed_runs` | `UnaccountedListedRunError` | choices | runs | 6 |
| No listed push run of `main.yml` created before the opening run contains the marker | `refuse_earlier_opening_runs` | `EarlierOpeningRunError` | choices | runs | 6 |
| The scheduled run is the latest listed `runtime-pin-guard.yml` run created before the baseline `main` run (the latest has a copy) | `refuse_superseded_runtime_pin_guard_run` | `SupersededRuntimePinGuardRunError` | choices | runs | 6 |
| The latest `runtime-pin-guard.yml` run created before the baseline `main` run has a copy | `refuse_superseded_runtime_pin_guard_run` | `UnfetchedRuntimePinGuardRunError` | evidence | runs | 6 |
| Every run left out as `superseded-scheduled-run` is a listed `runtime-pin-guard.yml` run other than the scheduled run | `refuse_unconfirmed_superseded_scheduled_runs` | `UnconfirmedSupersededScheduledRunError` | choices | runs | 6 |
| Every pull-request run in the set, or left out for `pull-request-names-an-improvement`, has `pull_request_evidence`, whose number its listing gives when the listing gives any, and whose saved head branch is the run's | `refuse_unattributed_pull_request_runs` | `UnattributedPullRequestRunError` | choices | runs | 6 |
| Every pull-request run in the set has a head commit its saved pull request's commits hold | `refuse_unverifiable_pull_request_heads` | `UnverifiablePullRequestHeadError` | choices | runs | 6 |
| A run left out as `unverifiable-pull-request-head` has a head commit its saved pull request's commits do not hold | `refuse_unverifiable_pull_request_heads` | `UnconfirmedUnverifiableHeadError` | choices | runs | 6 |
| No saved pull request, branch or commit message of a run in the set names an improvement | `refuse_improvements_named_in_pull_requests` | `ImprovementNamedInPullRequestError` | choices | runs | 6 |
| Every attempt, from 1 to the listed latest, of every listed experiment, probe or harness run meeting the overlap horizon has a saved jobs page | `refuse_unsaved_contending_runs` | `UnsavedContendingRunError` | evidence | runs | 6 |
| Every such attempt with a saved jobs page is recorded in `contending_runs` | `refuse_unrecorded_contending_runs` | `UnrecordedContendingRunError` | choices | runs | 6 |
| A run left out for a window rule breaks that rule, for each of the five rules | `refuse_unconfirmed_window_rules` | `UnconfirmedWindowRuleError` | choices | runs | 6 |

`refuse_unaccounted_listed_runs` is the one row whose task case
cannot reach its own check. A copy needs a logged read in `api_reads`,
and the `RecordedChoices` validator refuses a succeeded read of a run in
no list, so its case asserts that `IncompleteRecordedChoicesError`
refuses the same input first. Its unit tests drive the check.

A **stop** refusal is a gap no edit can close. A set run whose pull
request names an improvement is not one: the work item leaves it out,
so its fix is to move it to `runs_left_out` for
`pull-request-names-an-improvement`, a **choices** remedy.
`StaleCheckError` is **evidence**, because checking the children again
can mean saving a newly opened pull request.

PP-1051's own refusals take a kind as well. Its choices, ancestry
contradiction, baseline-run and pull-request-run refusals are
**choices**. Its `_refuse_pull_requests_with_no_evidence` is retired in
Phase 6, because `refuse_unattributed_pull_request_runs` covers the
same rule. `UnreadableAncestryError` is **evidence**.
`StaleBaselineInventoryError` is **regenerate**. Its lane refusals are
**stop**.

The cheap stages run first. Records are built only after **parse**,
the load and **inputs** pass.

---

## Phase 1: Amend the work items

### Overview

Bring PP-1027's text into line with Decision Log D1–D3, and make the
update that PP-1027's Dependencies section asks of PP-1029. This phase
changes documents only.

### Changes Required

#### 1. PP-1027

**File**: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`

- **Qualifying run** (Context): replace "every macOS job in the run,
  judged or not, ran on a 3-CPU runner" with "every `macos-latest` job
  in the run that ran, judged or not, ran on a 3-CPU runner. The Intel
  runner class (`macos-15-intel`, the `macos-intel` smoke job, fixed at
  4 CPUs) is outside this rule. The tool's own qualification applies the
  rule to judged jobs only. The inventory generator applies it to every
  `macos-latest` job and refuses a run in the set that breaks it."
- "A run with a macOS job on 5 CPUs" becomes "a run with a
  `macos-latest` job on other than 3 CPUs".
- **Recording**: replace "adds no code" with "adds no code beyond the
  recorded choices' format version 2 and the generator's checks over the
  copies, which this item makes once PP-1051 has merged".
- The criterion that lists what the change touches adds:
  - `tasks/shared/baseline_inventory/`;
  - the rename of `_cpu_reason` in `tasks/shared/ci_timing/qualification.py`;
  - `tasks/README.md`;
  - PP-1051's fixture under
    `tests/unit/tasks/fixtures/baseline-inventory/`;
  - the tests under `tests/unit/tasks/shared/baseline_inventory/`;
  - PP-1029's work item.
- The API-read criterion: the reads include each saved listing page,
  pull request and experiment jobs page, and the four PP-1050 fetches,
  recorded as Decision Log D8 describes.
- Open Questions: add the three coordinator decisions, dated
  2026-12-21.
- Update `last_updated` and `last_updated_by`.

#### 2. PP-1029

**File**: `meta/work/PP-1029-preserve-the-reference-runs-logs.md`

- Requirements gain: "Cover every run PP-1027's inventory names (the
  set, the runs left out and the `runtime-pin-guard.yml` run) and the
  saved listings, pull requests, experiment jobs pages and read log
  beside them, in the copies root PP-1027's index names, keeping their
  digests. The deadline is set by the oldest run named, about 90 days
  after it."
- `relates_to` gains `work-item:PP-1027`.
- Update `last_updated` and `last_updated_by`.

### Success Criteria

#### Automated Verification

- [x] `accelerator corpus frontmatter validate --file meta/work/PP-1027-record-the-ci-baseline-inventory.md`
      exits 0, and so does the same command for PP-1029's file.
- [x] `mise run` exits 0.
      On 2026-12-22 every dependency of the default task but
      `docs:audit:check` passed. That one failed only on the npm advisory
      GHSA-wp8c-jm64-5g84 (parse5) in `docs-site`, unrelated to this
      phase and fixed separately in PP-1053. With PP-1053 merged, the
      bare `mise run` exited 0 on 2026-12-22 at Phase 7.

#### Manual Verification

- [x] The PP-1027 text reads consistently. No "every macOS job" remains
      without the Intel exclusion, and no "adds no code" remains without
      the stated exception.
- [x] PP-1049's work item in `workspaces/pp-1049` holds the updates that
      PP-1027's Dependencies section asks of it. If it does not, report
      to the coordinator rather than editing it here.

---

## Phase 2: Gather the copies root with the evidence copies

### Overview

Write the operator script, create the copies root, and copy PP-1050's
four evidence copies into it, which fixes their digests now. This phase
makes no repository change.

### The operator script

**File**: `$BASELINE/pp-1014-baseline.sh`, outside the repository.

Every operator step runs through this script as
`bash "$BASELINE/pp-1014-baseline.sh" <step> [arguments]`, under bash,
whatever the interactive shell is. The script stops at the first
failure. It never overwrites a saved file. It refuses to touch the four
evidence runs. It writes only to `$COPIES` paths that do not yet exist.

```bash
#!/usr/bin/env bash
set -euo pipefail
set -o noclobber

export BASELINE=${BASELINE:-$HOME/.local/share/accelerator/pp-1014-baseline}
export COPIES=$BASELINE/copies
export READ_LOG=$COPIES/reads/api-reads.jsonl
export SCRATCH=$BASELINE/scratch
export WORKSPACE=${WORKSPACE:?set WORKSPACE to the PP-1027 workspace}
readonly EVIDENCE=${EVIDENCE:-$HOME/.local/share/accelerator/ci-copies}
readonly EVIDENCE_RUNS="50686327383 50708091811 50710528049 50716900970"
readonly EVIDENCE_SUMS_DIGEST=ddf30127ccb0fec93a89487ff2e2381ac4313ec2c47a8c1f0b7258c62c300a45
readonly HOURLY_CEILING=800

refuse() {
  echo "refused: $*" >&2
  exit 1
}

is_evidence_run() { [[ " $EVIDENCE_RUNS " == *" $1 "* ]]; }

is_count() { [[ $1 =~ ^[0-9]+$ ]]; }

is_id() { [[ $1 =~ ^[1-9][0-9]*$ ]]; }

is_attempt() { is_id "$1" && is_id "$2"; }

claim() {
  local target=$1 nearest=$1
  [[ ! -e $target ]] || refuse "$target exists; saved files are never replaced"
  while [[ ! -e $nearest ]]; do nearest=$(dirname "$nearest"); done
  [[ -w $nearest ]] ||
    refuse "$nearest is read-only; run reopen, and reopen_run <id> for a run already saved"
}

gh_api_into() {
  local output=$1 shape=$2
  shift 2
  mkdir -p "$(dirname "$output")"
  gh api "$@" >| "$output.partial" &&
    jq -e "$shape" "$output.partial" > /dev/null &&
    mv "$output.partial" "$output"
}

refuse_already_read() {
  ! jq -e --arg request "$1" \
    'select(.outcome == "succeeded" and .request == $request)' \
    "$READ_LOG" > /dev/null ||
    refuse "$1 already has a succeeded read; if its file is missing, run copy_saved_answer or copy_fetched_run"
}

rate_limit() {
  gh api rate_limit --jq '"\(.resources.core.used) \(.resources.core.reset)"'
}

requests_in_the_last_hour() {
  local since
  since=$(date -u -v-60M +%Y-%m-%dT%H:%M:%SZ)
  jq -s --arg since "$since" \
    '[.[] | select(.span.ended_at >= $since) | .requests_made] | add // 0' \
    "$READ_LOG"
}

counted() {
  case $1 in
    tool) sed -n 's/.*API requests: \([0-9][0-9]*\).*/\1/p' "$SCRATCH/last-stderr" | tail -n 1 ;;
    pages) jq 'if type == "array" then length else error end' "$ANSWER" ;;
    single-request) echo 1 ;;
  esac
}

refuse_over_budget() {
  local expected=$1 spent
  spent=$(requests_in_the_last_hour)
  (( spent + expected <= HOURLY_CEILING )) ||
    refuse "$spent requests in the last hour; $expected more would pass $HOURLY_CEILING; wait"
}

rate_limit_count() {
  local used_before=$1 reset_before=$2 used_after=$3 reset_after=$4 expected=$5
  if is_count "$used_after" && [[ $reset_after == "$reset_before" ]] &&
    (( used_after >= used_before )); then
    echo "$(( used_after - used_before ))"
    return
  fi
  is_count "$used_after" || used_after=0
  echo "$(( used_after > expected ? used_after : expected ))"
}

append_read() {
  jq -nc --arg s "$1" --arg e "$2" --arg r "$3" --arg o "$4" \
    --argjson c "$5" --arg by "$6" --arg f "$7" --arg d "$8" \
    '{span: {started_at: $s, ended_at: $e}, request: $r, outcome: $o,
      requests_made: $c, counted_by: $by,
      fetched: (if $f == "" then null else $f end), detail: $d}' \
    >> "$READ_LOG"
}

log_read() {
  local request=$1 counted_by=$2 fetched=$3 expected=$4
  shift 4
  local used_before reset_before used_after reset_after
  local started ended count outcome detail
  local exit_status=0 interrupted=""
  [[ -w $READ_LOG ]] || refuse "$READ_LOG is read-only; run reopen"
  refuse_already_read "$request"
  refuse_over_budget "$expected"
  read -r used_before reset_before <<< "$(rate_limit)"
  is_count "$used_before" || refuse "the rate limit could not be read; nothing was read"
  trap 'interrupted=yes' INT TERM
  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  "$@" 2>| "$SCRATCH/last-stderr" || exit_status=$?
  ended=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  read -r used_after reset_after <<< "$(rate_limit 2> /dev/null || echo unknown unknown)" || true
  cat "$SCRATCH/last-stderr" >&2 || true
  count=$(counted "$counted_by" 2> /dev/null || true)
  detail="rate limit used $used_before before and $used_after after; reset $reset_before before and $reset_after after"
  if ! is_count "$count"; then
    counted_by=rate-limit
    count=$(rate_limit_count "$used_before" "$reset_before" "$used_after" "$reset_after" "$expected")
  fi
  outcome=failed
  if ((exit_status == 0)); then outcome=succeeded; fi
  append_read "$started" "$ended" "$request" "$outcome" "$count" "$counted_by" "$fetched" "$detail"
  trap - INT TERM
  [[ -z $interrupted ]] ||
    refuse "$request was interrupted and is logged $outcome in $READ_LOG; if it succeeded, run copy_saved_answer or copy_fetched_run"
  ((exit_status == 0)) || refuse "$request failed; see $READ_LOG"
}

answer_of() { echo "$SCRATCH/answers/${1#"$COPIES"/}"; }

save_pages() {
  local request=$1 path=$2 target=$3 shape=$4 expected=$5
  claim "$target"
  ANSWER=$(answer_of "$target")
  log_read "$request" pages "" "$expected" \
    gh_api_into "$ANSWER" "$shape" --paginate --slurp "$path"
  copy_saved_answer "${target#"$COPIES"/}"
}

copy_saved_answer() {
  local target=$COPIES/$1 answer
  answer=$(answer_of "$target")
  [[ -f $answer ]] || refuse "no checked answer for $1 in $SCRATCH/answers; read it again"
  claim "$target"
  mkdir -p "$(dirname "$target")"
  cp "$answer" "$target.staging"
  mv "$target.staging" "$target"
}

gather_evidence() {
  local staging=$BASELINE/copies.staging run
  [[ ! -e $COPIES ]] || refuse "$COPIES exists; saved files are never replaced"
  [[ $(cd "$EVIDENCE" && shasum -a 256 SHA256SUMS | cut -d' ' -f1) == "$EVIDENCE_SUMS_DIGEST" ]] ||
    refuse "PP-1050's SHA256SUMS changed; report to the coordinator"
  if [[ -e $staging ]]; then
    chmod -R u+w "$staging"
    rm -rf "$staging"
  fi
  mkdir -p "$staging/reads" "$SCRATCH"
  touch "$staging/reads/api-reads.jsonl"
  for run in $EVIDENCE_RUNS; do cp -Rp "$EVIDENCE/$run" "$staging/$run"; done
  (cd "$staging" && shasum -a 256 -c --quiet "$EVIDENCE/SHA256SUMS") ||
    refuse "an evidence copy does not match PP-1050's SHA256SUMS; report to the coordinator"
  for run in $EVIDENCE_RUNS; do chmod -R a-w "$staging/$run"; done
  rm -f "$BASELINE/evidence-SHA256SUMS"
  cp "$EVIDENCE/SHA256SUMS" "$BASELINE/evidence-SHA256SUMS"
  chmod a-w "$BASELINE/evidence-SHA256SUMS"
  mv "$staging" "$COPIES"
}
```

Phase 3's steps, listed under "Steps added to the operator script",
are written into the same file now, before the rehearsal, so the
rehearsal covers the whole script.

`log_read` reads as gate, sample, run, count, append. The gate refuses
a read-only log, a request that already has a succeeded read, and a
read over the hourly ceiling, all before anything is read. Nothing
between a read's return and its log line can stop the script. The rate
limit after the read, the stderr echo and the count each fall back
rather than fail. A count reaches `jq` only once `is_count` has
accepted it, so `--argjson` cannot fail. `gh_api_into` checks the
answer's shape inside the logged command, and moves it into place only
then, so an answer that is not the expected shape is logged as failed
and is never saved. A checked answer is kept under `$SCRATCH/answers/`
at the target's own relative path. If the save after a succeeded read
fails, `copy_saved_answer <path>` saves it without reading again.

The script ends with the dispatch shown at the end of Phase 3's block,
which runs only the operator steps it names. Every function is defined
above it.

`gather_evidence` builds the root in `copies.staging` and renames it
into place only once every evidence file has been verified. A failed
run leaves no `$COPIES`, and the next run clears the staging directory
it left. `claim` checks, before any
read, that the target is new and that its nearest existing directory is
writable, so a read is never spent on a file that cannot be saved.

### Changes Required

```bash
export BASELINE=$HOME/.local/share/accelerator/pp-1014-baseline
export WORKSPACE=<absolute path of the PP-1027 workspace>
bash "$BASELINE/pp-1014-baseline.sh" gather_evidence
```

Before `gather_evidence`, rehearse the script once against a scratch
`BASELINE` and `WORKSPACE`, with stub `gh` and `mise`
executables first on `PATH` and a scratch copy of the evidence
directory. The rehearsal makes no request to GitHub. It walks this
checklist, one line per `refuse` and per count fallback. For each
line, the expected log line is written, or nothing is read and the
target is absent:

- a read that fails: logged `failed`, nothing saved;
- an answer of the wrong shape, and a listing whose `total_count`
  passes 1,000: logged `failed`, nothing saved;
- the rate limit unreadable before a read: refused, nothing read or
  logged;
- the rate limit unreadable after a read, a changed reset time, and a
  lower use after than before: counted by `rate-limit`, as the larger
  of the expected cost and the use after;
- no `API requests:` line, a failed `pages` read that left no output,
  and a failed `pages` read whose answer is an error object: counted
  by `rate-limit`;
- a read log seeded with reads near 800 in the last hour: refused by
  `refuse_over_budget`;
- a request that already has a succeeded read, and a reused listing
  name: refused;
- a read-only read log after `seal` and `reopen_run` alone: refused;
- `fetch_run`, `copy_fetched_run` and `reopen_run` on an evidence
  run, a malformed run id, attempt or pull-request number (`01` among
  them), and a malformed slice name: refused;
- `fetch_run` of a run no `main-runs` or `runtime-pin-guard-runs`
  slice lists: refused, nothing read;
- `copy_fetched_run` after a failed fetch: refused;
- a save whose copy into `$COPIES` fails after a succeeded read, then
  `copy_saved_answer`: one read logged, the file saved;
- `copy_saved_answer` for a path with no checked answer: refused,
  nothing saved;
- `save_listing` with a malformed date, an unknown scope, or a slice
  name whose prefix is not its scope's (`main-runs-`, `all-runs-`,
  `runtime-pin-guard-runs-`), and `save_pull_request` when both files
  are saved: refused, nothing read;
- a read interrupted by `INT` or `TERM`: logged, then refused before
  its save, and `copy_saved_answer` saves its answer;
- `reopen_run` on an id with nothing saved, and `claim` on a target
  that exists: refused;
- `seal` with a leftover `attempt-<n>.staging`: refused;
- an unknown step name: refused;
- `save_pull_request` resumed after only `pull.json` was saved, and
  `seal` before that resume: `seal` refuses, the resume completes;
- `fetch_run` whose copy step fails, then `copy_fetched_run`: one read
  logged, the copy saved;
- `gather_evidence` when `$COPIES` exists, with a changed `SHA256SUMS`
  digest, and with a tampered evidence file under an unchanged one:
  each refuses and leaves no `$COPIES`; with a stale `copies.staging`,
  it clears it;
- `carry_read_log` into a log that holds reads, and from a path with no
  log: refused; otherwise each carried line has its request prefixed,
  its `fetched` moved into `detail`, and its span and count kept;
- after `seal`, `claim` refuses every target; after `reopen`, it
  accepts a new listing, pull request or jobs page and still refuses a
  new attempt of a saved run; after `reopen_run <id>` as well, it
  accepts a new attempt of that run.

The rehearsal's read log is kept, as `$SCRATCH/rehearsal-api-reads.jsonl`,
because it holds one line of every request form.

The rehearsal is `$SCRATCH/rehearsal/rehearse.sh <bash> <empty run
directory>`. It puts its stub `gh` and `mise` first on `PATH`, refuses
to start unless both resolve to the stubs, and sets `GH_TOKEN` and
`GH_HOST` to values that cannot reach GitHub. Each run gets its own
scratch copy of the evidence directory. It was run under macOS's
`/bin/bash` 3.2 and under the `bash` on `PATH`, and both passed all 120
checks.

The step refuses, and changes nothing, in either of two cases:
`$COPIES` already exists, or PP-1050's `SHA256SUMS` digest is not
`ddf30127ccb0fec93a89487ff2e2381ac4313ec2c47a8c1f0b7258c62c300a45`
(Decision Log D3). On a digest refusal, stop and report to the
coordinator.

Only the four run directories are made read-only here. The root itself
stays writable until Phase 3 seals it.

The originals are only ever read. No `measure:ci-run` is ever pointed
at these four runs without `--offline`, in any root. An online read
would replace a provisional copy once its approval resolves, which
changes its digest, and the inventory must keep the digests fixed here.

### Success Criteria

#### Automated Verification

- [x] `shasum -a 256 -c` over `evidence-SHA256SUMS` passes from
      `$COPIES` for all 129 files.
- [x] For each of the four runs,
      `mise run measure:ci-run -- <run>/1 --offline --copies "$COPIES" --record "$SCRATCH/<run>.json"`
      prints `API requests: 0`, and the record's qualification is
      `{"qualifying": true, "reasons": []}`.
- [x] For each of the four runs, `find "$COPIES/<run>" -perm -u+w`
      prints nothing.
- [x] The script passes `bash -n` under `/bin/bash` 3.2, and ShellCheck
      0.11.0 and `shfmt -i 2 -ci -sr -d` with no finding.

#### Manual Verification

- [x] The rehearsal above passed every branch before the real
      `gather_evidence`.
- [x] `~/.local/share/accelerator/ci-copies/` is unchanged: its
      `SHA256SUMS` digest is still the one above, and its modes are
      still read-only.

`gather_evidence` ran on 2026-12-22 with a placeholder `ARCHIVE`, which
this step never reads. The script has since stopped asking for
`ARCHIVE`, and `seal` no longer archives (Decision Log D37).

---

## Phase 3: List the window, save the evidence and fetch every named run

### Overview

The operator's procedure, run before or after PP-1051 merges. It saves
every GitHub answer the generator will check, verbatim. It logs every
read, failed ones included, with its start, end, request count and the
source of that count. It refuses a read that would take the last hour
past 800 requests. This phase makes no repository change.

### The read log

`log_read` appends one line per read to `$COPIES/reads/api-reads.jsonl`.
Each line is already in format version 2's `ApiRead` shape: `span`,
`request`, `outcome`, `requests_made`, `counted_by`, `fetched` and
`detail`. `api_reads` in the recorded choices is therefore
`jq -s . "$READ_LOG"` plus the four D8 reads, and Phase 6's
`UnrecordedApiReadError` checks it is exactly that.

The count is taken from one of four sources:

- `tool`: the last `API requests: <n>` on `measure:ci-run`'s stderr,
  matched anywhere on the line in case mise prefixes it.
- `pages`: the page count of a `--paginate --slurp` save.
- `single-request`: one request.
- `rate-limit`: the core rate limit's use read before and after the
  read. This applies only when the other source gives no count. A
  failed `measure:ci-run` still prints its `API requests:` line, so its
  count comes from the tool. When the reset time changed during the
  read, or the difference is negative or unreadable, the count is the
  larger of the read's expected cost and the use after it.

While the script reads, nothing else uses the operator's token: no
other `gh` session, agent or harness run. The rate-limit difference is
then this read's own count, within one rate-limit hour. Across a reset,
the larger of the expected cost and the use after it is an estimate,
and `detail` keeps the before and after figures. Capping it any lower
could under-count, so it is not capped. A fallback count that pushes an
hour past 1,000 is a `stop`, as any breach is.

`gh api rate_limit` costs no request. Each line's `detail` keeps the
before and after use and reset figures, so any count can be
cross-checked.

### Budget

- `log_read` refuses to start a read when the requests ending in the
  last 60 minutes, plus the read's expected cost, would pass 800. That
  leaves headroom below the 1,000 budget for the epic's other readers
  (PP-1029, PP-1046, PP-1043, PP-1015's harness), whose fetches the
  operator schedules around.
- The expected costs are 40 for a `measure:ci-run` fetch (a provisional
  `main` run costs about 30, a completed pull-request run about 4), 10
  for a listing slice, 5 for a pull request's commits, and 1 for a
  single page.
- `bash "$BASELINE/pp-1014-baseline.sh" requests_in_the_last_hour`
  prints the current total at any time.
- If Phase 6 later refuses with `ApiRequestLimitBreachedError` all the same,
  the breach is a fact about reads already made. Stop and report to the
  coordinator. The log is never edited.

### Steps added to the operator script

```bash
readonly REPOSITORY=repos/atomicinnovation/accelerator

is_date() { [[ $1 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; }

is_slice_name() { [[ $1 =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]; }

has_succeeded_fetch() {
  jq -e --arg fetched "$1" \
    'select(.outcome == "succeeded" and .fetched == $fetched)' \
    "$READ_LOG" > /dev/null
}

is_listed_run() {
  local id=$1
  local -a listings
  shopt -s nullglob
  listings=("$COPIES"/listings/main-runs-*.json "$COPIES"/listings/runtime-pin-guard-runs-*.json)
  shopt -u nullglob
  (( ${#listings[@]} > 0 )) &&
    jq -e -s --argjson id "$id" 'any(.[][].workflow_runs[]; .id == $id)' \
      "${listings[@]}" > /dev/null
}

save_pull_request() {
  local number=$1 directory=$COPIES/pull-requests/$1
  is_id "$number" || refuse "$number is not a pull-request number"
  [[ ! -e $directory/pull.json || ! -e $directory/commits.json ]] ||
    refuse "pull request $number is already saved"
  if [[ ! -e $directory/pull.json ]]; then
    claim "$directory/pull.json"
    ANSWER=$(answer_of "$directory/pull.json")
    log_read "pull request $number" single-request "" 1 \
      gh_api_into "$ANSWER" \
      'type == "object" and has("merged_at") and has("head")' \
      "$REPOSITORY/pulls/$number"
    copy_saved_answer "pull-requests/$number/pull.json"
  fi
  save_pages "pull request $number commits" \
    "$REPOSITORY/pulls/$number/commits?per_page=100" \
    "$directory/commits.json" 'type == "array" and all(.[]; type == "array")' 5
}

save_contending_jobs() {
  local id=$1 attempt=$2
  is_attempt "$id" "$attempt" || refuse "$id/$attempt is not an attempt"
  save_pages "jobs of $id/$attempt" \
    "$REPOSITORY/actions/runs/$id/attempts/$attempt/jobs?per_page=100" \
    "$COPIES/contending-runs/$id/attempt-$attempt/jobs.json" \
    'type == "array" and all(.[]; has("jobs"))' 1
}

save_listing() {
  local name=$1 scope=$2 from=$3 to=$4 prefix path
  is_slice_name "$name" || refuse "$name is not a slice name; use lower-case words joined by hyphens"
  is_date "$from" || refuse "$from is not a date"
  is_date "$to" || refuse "$to is not a date"
  ! jq -e --arg prefix "listing $name " \
    'select(.outcome == "succeeded" and (.request | startswith($prefix)))' \
    "$READ_LOG" > /dev/null ||
    refuse "a listing named $name was already read; if its file is missing, run copy_saved_answer listings/$name.json, else give the slice a new name"
  case $scope in
    all)
      prefix=all-runs
      path=$REPOSITORY/actions/runs
      ;;
    main.yml)
      prefix=main-runs
      path=$REPOSITORY/actions/workflows/$scope/runs
      ;;
    runtime-pin-guard.yml)
      prefix=runtime-pin-guard-runs
      path=$REPOSITORY/actions/workflows/$scope/runs
      ;;
    *) refuse "unknown listing scope $scope" ;;
  esac
  [[ $name == "$prefix"-* ]] || refuse "a $scope slice is named $prefix-<k>, not $name"
  path="$path?created=$from..$to&per_page=100"
  save_pages "listing $name $path" "$path" "$COPIES/listings/$name.json" \
    'type == "array" and all(.[]; has("workflow_runs") and .total_count <= 1000)' 10
}

fetch_run() {
  local id=$1 attempt=$2 target=$COPIES/$1/attempt-$2
  is_attempt "$id" "$attempt" || refuse "$id/$attempt is not an attempt"
  ! is_evidence_run "$id" || refuse "$id is an evidence run; it is never read online"
  is_listed_run "$id" ||
    refuse "$id is in no main-runs or runtime-pin-guard-runs slice; only those runs are fetched"
  claim "$target"
  log_read "measure:ci-run $id/$attempt" tool "$id/$attempt" 40 \
    mise --cd "$WORKSPACE" run measure:ci-run -- "$id/$attempt"
  copy_fetched_run "$id" "$attempt"
}

copy_fetched_run() {
  local id=$1 attempt=$2 target=$COPIES/$1/attempt-$2
  local staging=$COPIES/$1/attempt-$2.staging
  is_attempt "$id" "$attempt" || refuse "$id/$attempt is not an attempt"
  ! is_evidence_run "$id" || refuse "$id is an evidence run; its copy is never replaced"
  has_succeeded_fetch "$id/$attempt" ||
    refuse "$id/$attempt has no succeeded fetch in $READ_LOG; run fetch_run"
  claim "$target"
  mkdir -p "$COPIES/$id"
  rm -rf "$staging"
  cp -Rp "$WORKSPACE/.accelerator-measure/ci/$id/attempt-$attempt" "$staging"
  mv "$staging" "$target"
  chmod -R a-w "$target"
}

reopen() {
  local directory
  chmod u+w "$COPIES" "$COPIES/reads" "$READ_LOG"
  [[ ! -e $BASELINE/SHA256SUMS ]] || chmod u+w "$BASELINE/SHA256SUMS"
  for directory in listings pull-requests contending-runs; do
    [[ ! -d $COPIES/$directory ]] || chmod u+w "$COPIES/$directory"
  done
}

carry_read_log() {
  local old_log=$1/copies/reads/api-reads.jsonl
  [[ -f $old_log ]] || refuse "$old_log is not a read log"
  [[ ! -s $READ_LOG ]] || refuse "$READ_LOG already holds reads; carry the old log first"
  jq -c '.request = "earlier window: " + .request
    | .detail = ((.detail // "") + "; fetched " + (.fetched // "nothing"))
    | .fetched = null' "$old_log" >> "$READ_LOG"
}

reopen_run() {
  local id=$1
  is_id "$id" || refuse "$id is not a run id"
  ! is_evidence_run "$id" || refuse "$id is an evidence run; it is never reopened"
  [[ -d $COPIES/$id || -d $COPIES/contending-runs/$id ]] ||
    refuse "nothing of $id is saved; reopen is enough"
  [[ ! -d $COPIES/$id ]] || chmod u+w "$COPIES/$id"
  [[ ! -d $COPIES/contending-runs/$id ]] || chmod u+w "$COPIES/contending-runs/$id"
}

seal() {
  local directory leftover
  shopt -s nullglob
  for directory in "$COPIES"/pull-requests/*/; do
    [[ -e $directory/pull.json && -e $directory/commits.json ]] ||
      refuse "$directory lacks pull.json or commits.json; run save_pull_request again"
  done
  leftover=$(find "$COPIES" -name '*.staging' -print | sed -n 1p)
  [[ -z $leftover ]] || refuse "$leftover is left from an interrupted copy; run copy_fetched_run or copy_saved_answer"
  (cd "$COPIES" && find . -type f ! -name record.json -print0 | sort -z |
    xargs -0 shasum -a 256) >| "$BASELINE/SHA256SUMS"
  chmod -R a-w "$COPIES"
  chmod a-w "$BASELINE/SHA256SUMS"
  [[ -z $(find "$COPIES" -perm -u+w -print) ]] || refuse "$COPIES is not read-only"
}

case ${1:-} in
  gather_evidence | save_listing | save_pull_request | save_contending_jobs | \
    fetch_run | copy_fetched_run | copy_saved_answer | reopen | reopen_run | \
    carry_read_log | seal | requests_in_the_last_hour)
    "$@"
    ;;
  *) refuse "unknown step ${1:-}; name an operator step" ;;
esac
```

These steps are part of the script written and rehearsed in Phase 2.

`reopen_run` makes writable only the run's own directory and its
contending-runs directory, so a new attempt can be added beside the old
ones. The attempt directories already saved stay read-only.

If `fetch_run`'s copy step fails after its read, the read is logged and
a second `fetch_run` is refused as a repeated request. `copy_fetched_run
<id> <n>` then copies the fetched attempt from the workspace without
reading anything. It refuses an attempt with no succeeded fetch in the
log, so it can never install an unlogged copy. `fetch_run` refuses a
run that no `main-runs` or `runtime-pin-guard-runs` slice lists, so a
mistyped id spends no read on a run the choices could never place.

### Steps

1. **Choose the cut-off.** Wait until at least 5 qualifying `main`
   attempts and 5 qualifying pull-request attempts exist, with every
   `macos-latest` job in each on 3 CPUs. Every attempt up to then must
   have settled: completed, or waiting with no other job running. Watch
   in the browser, which costs no API request.
2. **Children checked, after the cut-off.** List PP-1014's children from
   `meta/work/` (parent `work-item:PP-1014`), with each improvement's
   bracket number from the epic, and note the time. An improvement whose
   work item is not `done` and has no pull request has not merged. For
   each improvement that has a pull request, and for PP-1033's,
   `save_pull_request <n>` saves its merge commit and `merged_at`, and
   the choices record that number beside the improvement. Each such
   read must end after the cut-off (Phase 6's
   `StaleImprovementPullRequestError`). The earliest
   merge among the improvements other than [1] and [2] is the first
   improvement merge (Phase 6's `MisrecordedImprovementMergeError`). This step
   comes after the cut-off, so `checked_at` is at or after it (Phase 5's
   `StaleCheckError`).
3. **Listings.** Take these once the set's last job has completed or is
   waiting on an approval. Each scope is saved as one or more slices,
   `save_listing <name> <scope> <from> <to>`, with UTC dates. GitHub
   returns at most 1,000 runs for one slice, so `save_listing` keeps no
   slice whose `total_count` passes 1,000; split such a slice in two and
   save each half under new names; `save_listing` refuses a name that
   already has a succeeded read. A scope's slices must together cover
   its dates with no gap (Phase 6's `UncoveredListingRangeError`):
   - `main.yml`, named `main-runs-<k>`: from 30 days before the window's
     start to the cut-off. GitHub re-runs a run for up to 30 days, so
     this also catches in-window attempts of older runs.
   - `all`, named `all-runs-<k>`: from 30 days before the window's
     start to the set's latest job completion, so that a contending run
     created earlier and re-run in the window is listed.
   - `runtime-pin-guard.yml`, named `runtime-pin-guard-runs-<k>`: from 2
     days before the window's start to the baseline `main` run.

   Each listing file's time is the end of its read in the log.
   `listing.taken_at` is the latest of those times among the files that
   `listing.files` names.
4. **Pull requests.** For each pull-request run listed from the window's
   start to the cut-off, run `save_pull_request <n>`.
5. **Experiment, probe and harness runs.** From the `all-runs` slices,
   take every run on a `ci-experiment/` branch and every run of a
   workflow added by PP-1043, PP-1015's harness or PP-1034. Restrict
   these to runs whose `[created_at, updated_at]` meets the window's
   start to the set's latest job completion. These are the contending
   runs: they shared runners or the API with the set. For each attempt
   of each, run `save_contending_jobs <id> <n>`.
6. **Fetch every `Main` attempt the window requires.** An attempt's time
   is its run's `created_at` for attempt 1 and `run_started_at` for the
   latest attempt. For every `Main` run in the `main-runs` slices, except
   the four evidence runs:
   - run `fetch_run <id> <n>` for the first or latest attempt whose time
     falls from the window's start to the cut-off;
   - run `fetch_run <id> <n>` for every attempt between the first and
     the latest, whose time the listing does not give, when the run's
     first attempt time is at or before the cut-off and its latest is at
     or after the window's start. Once fetched, its record gives its
     time. If that time falls after the cut-off, it is left out for
     `after-the-cut-off`.

   Always name the attempt. `fetch_run` refuses a second read of any
   attempt already in `$COPIES`.
7. **The scheduled run.** Choose the latest `runtime-pin-guard.yml` run
   in the `runtime-pin-guard-runs` slices created before the baseline
   `main` run. The baseline `main` run is the latest `main` attempt in
   the set whose `check-measure-harness` succeeded, as PP-1051 derives
   it. Then run `fetch_run <id> <n>` for the scheduled run. If a later
   refusal shows another run is the latest, fetch that one too, and
   leave the first out as `superseded-scheduled-run`: its read is
   logged and can never be removed.
8. **Lane contract.** For every `main` attempt in the set, run
   `mise run measure:ci-run -- <id>/<n> --offline --copies "$COPIES" --record "$SCRATCH/<id>-<n>.json"`
   and confirm that no lane reports its identities as not reported. A
   break in the run that will be a lane source run is raised as a bug
   and added to PP-1027's `blocked_by`. Recording then waits for its
   fix, and the window restarts from the fix's merge (see "Which phases
   wait for PP-1051").
9. **Seal the root.** Run `seal`. It refuses a pull request saved only
   in part. It then writes `$BASELINE/SHA256SUMS`, makes all of
   `$COPIES` read-only, and checks that nothing in it is writable.

### Reopening the root

When a refusal's remedy is **evidence** (for example, an unfetched
attempt, a stale listing, or an unfetched latest scheduled run), the
operator works through these steps:

1. Run `reopen`. It makes writable only the root, the read log and the
   evidence directories. Run copies, including the four evidence copies,
   stay read-only.
2. To add a new attempt of a run that already has a saved attempt or
   jobs page, also run `reopen_run <id>`. It refuses the four evidence
   runs.
3. Run the save or fetch step the message names. Every step checks,
   before its read, that its target can be written.
4. A refreshed listing slice takes a new name, such as `main-runs-3`.
   The choices' `listing.files` names the slices the generator reads.
5. Run `seal` again. It rewrites `SHA256SUMS` and makes every
   directory read-only again.

### Success Criteria

#### Automated Verification

- [x] `jq -s 'all(.[]; .requests_made != null and .counted_by != null)' "$READ_LOG"`
      prints `true`.
- [x] Every `$COPIES/<id>/attempt-<n>/` apart from the four evidence
      runs has a log line with `outcome: "succeeded"` whose `fetched` is
      `<id>/<n>`.
- [x] Every saved listing, pull request and jobs page has a succeeded
      log line whose `request` is the one `saved_evidence.py`'s table
      gives it.
- [x] Every saved listing slice's pages hold at most 1,000 runs:
      `jq -s 'all(.[][]; .total_count <= 1000)' "$COPIES"/listings/*.json`
      prints `true`.
- [x] `shasum -a 256 -c "$BASELINE/SHA256SUMS"` passes from `$COPIES`.
- [x] `find "$COPIES" -perm -u+w` prints nothing.

#### Manual Verification

- [x] `requests_in_the_last_hour` never refused a read. If it did, the
      read was retried later and the log shows both attempts.
- [x] Every attempt that step 6 requires has a copy in `$COPIES`.
- [x] For each scope, the slices' date ranges, read from their log
      lines, cover the dates step 3 gives with no gap.

The first pass ran on 2026-12-22, from 01:40 to 01:53 UTC, with `gh`
2.89.0. It made 62 reads, all succeeded, for 189 requests, all within
one hour. It saved 9 listing slices, 8 pull requests, 4 contending jobs
pages and 33 attempts of the 28 `Main` runs created in the window
besides the four evidence runs.

Step 1's condition is not met. The window holds 13 qualifying
pull-request attempts but only 4 qualifying `main` attempts, the
evidence runs. The other four `main` runs, `50707163701`,
`50784307113`, `50815226194` and `50816839859`, do not qualify, and no
`main` run was created after `2026-12-21T13:59:49Z`. So no cut-off
was chosen, step 2 saved no pull request (no improvement other than
[1] has one), and steps 7 and 8 wait for the set. When a fifth
qualifying `main` run has settled, the next pass runs `reopen`, then
fetches it and any other new attempt, saves fresh `main-runs`,
`all-runs` and `runtime-pin-guard-runs` slices under new names, and
saves the jobs pages of the contending runs that then meet the horizon.
After that it fetches the scheduled run. The seal-related boxes stay
open: `seal` has not run, so the root is unsealed.

The second pass ran on 2026-12-22, from 19:10 to 19:26 UTC, after `main`
run `51096919930` attempt 4 published its prerelease and settled at
`Approve release`. It made 81 reads for 323 requests, 3 of them failed
on GitHub's HTTP 502 and were retried. It saved 9 fresh listing slices
under new names (`main-runs-5` to `-8`, `all-runs-5` to `-8` and
`runtime-pin-guard-runs-2`) over the same dates, 15 contending jobs
pages, 5 pull requests (#323 to #327) and 43 new `Main` attempts, every
attempt of every run created from 2026-12-21T13:59:49Z to the cut-off,
then fetched the scheduled run `50624496037/1`. The lane contract (step
8) holds on all 5 `main` attempts of the set: every lane's identities
and count are reported. `seal` then sealed the root (Decision Log
D55 to D60).

---

## Phase 4: Recorded choices format version 2

**Waits for PP-1051 to merge.**

### Overview

Reconcile this plan with PP-1051 as merged. Extend `RecordedChoices` to
`format_version: 2` so that it holds every fact PP-1027 requires in
machine-readable form. Derive the facts the generator can compute
rather than recording them. Give every refusal its remedy kind. Read
the contending runs' saved jobs pages, which the derived overlaps need.
Migrate PP-1051's fixture, and render the new facts in the index.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/recorded_choices.py`

`choices_document(...)` gains v2 defaults: `window_opening`, `listing`,
`contending_runs`, merged and unmerged markers, read spans with
`counted_by`, and `children_checked.improvements`. Every test of the
choices builds its document through it.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py`

- A full v2 document round-trips, holding every field below.
- `format_version: 1` and `3` each raise
  `UnreadableRecordedChoicesError`. The existing "another version" case
  moves from 2 to 3. `get_args` of the annotation is `(2,)`.
- A document with three malformed fields raises
  `UnreadableRecordedChoicesError` naming all three locations.
- A `TimeSpan` whose `ended_at` precedes its `started_at` raises
  `UnreadableRecordedChoicesError`, both inside an `ApiRead` and alone.
  A span whose ends are equal is accepted.
- An `ApiRead` whose `requests_made` is negative raises
  `UnreadableRecordedChoicesError`.
- A succeeded `ApiRead` whose `fetched` names a run in no list raises
  `IncompleteRecordedChoicesError`, naming the run. A failed one passes,
  since a failed fetch saved no copy to list.
- A contract fix whose commit is no merged marker's commit raises
  `IncompleteRecordedChoicesError`, naming the fix.
- An unmerged marker recorded as `contained: true` for any run raises
  `IncompleteRecordedChoicesError`, naming the run and the marker.
- A run in the set that records no containment for one of the markers
  raises `IncompleteRecordedChoicesError`, naming both.
- Each of the following raises `IncompleteRecordedChoicesError`:
  - a window opened by a marker that `ancestry_markers` does not list;
  - a window opened by an unmerged marker;
  - a window opened by a run in no list;
  - a run left out for `before-opening-marker` that has no ancestry, or
    whose ancestry does not record the opening marker.
- A `LeftOutRun` whose `reason` is not a `LeftOutReason` member, or is
  missing, raises `UnreadableRecordedChoicesError`.
- `is_window_rule` holds for exactly the five window rules, and not for
  `does-not-qualify` or `superseded-scheduled-run`.
- Parametrised positive cases: an `ApiRead` whose `fetched` names a run
  in the set, a run left out, or the `runtime_pin_guard_run` passes.
- The committed `meta/measurements/PP-1014-baseline-inventory-choices.json`,
  when it exists, is accepted by `read_choices`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_ancestry.py`

- An unmerged marker is never asked of the repository. A recording fake
  port asserts that `is_ancestor` is not called for it.
- The recorded ancestry of a run left out for `before-opening-marker` is
  confirmed against the repository like a set run's. One recorded as
  not containing the marker, whose commit does contain it, raises
  `AncestryContradictionError`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_errors.py`

- Parametrised over every refusal the checks table names, and PP-1051's:
  each class's `remedy` is the kind the table gives it.
- Every concrete refusal in `errors.py` has `"remedy" in vars(cls)`,
  so a refusal cannot inherit its parent's kind.
- Defining a `BaselineInventoryRefusedError` subclass without a
  `remedy` raises `TypeError`.
- A refusal's rendered message ends with `(remedy: <kind>)`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_saved_evidence.py`

- `read_contending_jobs(root, attempt)` reads
  `contending-runs/<id>/attempt-<n>/jobs.json`, a slurped list of jobs
  pages, into `ApiJob`s across every page.
- `read_saved_evidence(root, choices)` loads every recorded contending
  run's jobs and passes over the run copies' directories.
- Every line of the contract fixture `read-log-sample.jsonl`, taken from
  the real read log at reconciliation, parses as an `ApiRead`.
- Each of these raises `UnreadableSavedEvidenceError`, naming the file:
  - a missing jobs page;
  - a file that is not JSON;
  - a page without `jobs`;
  - a job that `ApiJob.from_api` refuses.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_copied_runs.py`

- `CopiedRuns.read` gives a record for every named run (in the set,
  left out, and the scheduled run), each set run's jobs page's
  `ApiJob`s, the workflow text of each set run and of the scheduled
  run, and the derived runs.
- A run named with no saved copy, one whose copy is missing a file, and
  one whose copy holds a value the record cannot map, each raise
  `UnreadableNamedRunError`, naming the run.
- A `workflow_dispatch` run in the set raises PP-1051's
  `IncompleteRecordedChoicesError` from the pipeline guard, never a
  `ValueError` from `derive_runs`. PP-1051's assembly test of the guard,
  `test_a_run_of_no_pipeline_in_the_set_is_refused`, is rebuilt here
  over a saved `schedule` copy whose `workflow_path` is `main.yml`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_window.py`

- `BaselineWindow.of` takes its start from the opening run's attempt
  time, both for an attempt 1 and for a re-run attempt.
- Its `horizon_end` is the latest `completed_at` across every set
  run's jobs, passing over jobs with none, and is found when the latest
  completion belongs to a run other than the latest-started one.
- `BaselineWindow.contains` includes its start and its cut-off, and
  excludes one second either side.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_overlaps.py`

Over `TimeSpan`s and `ContendingRun`s built in the test:

- A contending run whose span meets a set run's span overlaps it.
- Spans that only touch at one instant overlap.
- A contending run that ends one second before the set run starts, or
  starts one second after it ends, does not overlap it.
- A set run with no overlapping contending run yields an empty tuple.
- `set_run_span` of a jobs page runs from the attempt's time to the
  latest `completed_at`. Jobs with no `completed_at`, such as those
  awaiting approval in a provisional copy, are passed over. A page where
  no job has completed spans only the attempt's time.
- `contending_run_span` of a jobs page runs from the earliest job
  `created_at` to the latest `completed_at`.
- A page with no jobs has no span and overlaps nothing. A page whose
  jobs have no `completed_at`, or mix completed and unfinished jobs,
  spans to the horizon end, and overlaps a set run it meets there.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_assembly.py`

The index shows:

- each API read's start, end, request count, count source, and the run
  it fetched;
- the listing time beside the cut-off;
- each contending run with its attempt, kind and span;
- for each run in the set, the contending runs that overlapped it, or
  "none";
- an unmerged PP-1033 as "not merged by the cut-off, checked <time>";
- the window's opening run and marker.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`

- The fixture regenerates byte for byte with the v2 choices.
- `format-digests.toml` gains an `[index]` version 2 entry. The
  `[inventory]` entry is unchanged, which shows that the JSON's shape
  did not change.
- One `tmp_path` case for each Phase 4 row of the checks table, through
  the task, exiting 1 with the row's error and remedy kind:
  - a malformed field (`parse_choices`);
  - an unmerged opening marker (the `RecordedChoices` validator);
  - a recorded contending run whose jobs page is missing
    (`read_saved_evidence`), asserting the page's path;
  - a run in the set with no saved copy (`CopiedRuns.read`), asserting
    the run;
  - a scheduled run's `runtime-pin-guard.yml` whose unrun job has a
    literal `runs-on` label that names no OS (`UnreadableJobOsError`),
    asserting the job. The scheduled workflow is used because no
    runner-label check reads it, so Phase 5 cannot pre-empt the case.
- Stage order: a missing contending jobs page together with an
  unreadable run copy (its `copy.json` valid, a saved response broken)
  refuses with `UnreadableSavedEvidenceError`, not
  `UnreadableNamedRunError`, which shows that no record is built before
  the load and the inputs stage pass.

**File**: `tests/unit/tasks/test_measure.py` (`TestMeasureNamespaceDocs`)

- The `##### Baseline inventory` subsection names choices format
  version 2, `contending_runs`, the unmerged marker and the four remedy
  kinds.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/choices.py`

```python
CHOICES_FORMAT_VERSION: Final = 2

type NonNegativeCount = Annotated[int, Field(ge=0)]


class TimeSpan(RecordModel):
    started_at: datetime
    ended_at: datetime

    @model_validator(mode="after")
    def ends_after_it_starts(self) -> Self: ...


@unique
class RequestCountSource(StrEnum):
    TOOL = "tool"
    PAGES = "pages"
    SINGLE_REQUEST = "single-request"
    RATE_LIMIT = "rate-limit"
    COPY_MANIFEST = "copy-manifest"


class ApiRead(RecordModel):
    span: TimeSpan
    request: str
    outcome: ApiReadOutcome
    requests_made: NonNegativeCount
    counted_by: RequestCountSource
    fetched: AttemptId | None
    detail: str | None


@unique
class LeftOutReason(StrEnum):
    BEFORE_OPENING_MARKER = "before-opening-marker"
    AFTER_FIRST_IMPROVEMENT_MERGE = "after-first-improvement-merge"
    AFTER_THE_CUT_OFF = "after-the-cut-off"
    EXPERIMENT_BRANCH = "experiment-branch"
    PULL_REQUEST_NAMES_AN_IMPROVEMENT = "pull-request-names-an-improvement"
    DOES_NOT_QUALIFY = "does-not-qualify"
    SUPERSEDED_SCHEDULED_RUN = "superseded-scheduled-run"

    @property
    def is_window_rule(self) -> bool: ...


class LeftOutRun(RecordModel):
    run: AttemptId
    reason: LeftOutReason


@unique
class ContendingRunKind(StrEnum):
    EXPERIMENT = "experiment"
    PROBE = "probe"
    HARNESS = "harness"


class ContendingRun(RecordModel):
    run: AttemptId
    kind: ContendingRunKind


class PullRequestEvidence(RecordModel):
    run: AttemptId
    pull_request: Annotated[int, Field(gt=0)]
    evidence: str


class Merged(RecordModel):
    standing: Literal["merged"] = "merged"
    commit: CommitSha
    merged_at: datetime


class NotMerged(RecordModel):
    standing: Literal["not merged"] = "not merged"
    checked_at: datetime


type MarkerMerge = Annotated[
    Merged | NotMerged, Field(discriminator="standing")
]


class AncestryMarker(RecordModel):
    name: str
    merge: MarkerMerge


class WindowOpening(RecordModel):
    opening_run: AttemptId
    opening_marker: str


class RunListing(RecordModel):
    taken_at: datetime
    files: tuple[str, ...] = Field(min_length=1)
    contending_workflows: tuple[str, ...]


class Improvement(RecordModel):
    item: str
    number: Annotated[int, Field(gt=0)]
    pull_request: Annotated[int, Field(gt=0)] | None


class ChildrenChecked(RecordModel):
    items: tuple[str, ...]
    improvements: tuple[Improvement, ...]
    checked_at: datetime


class RecordedChoices(RecordModel):
    format_version: Literal[2] = CHOICES_FORMAT_VERSION
    repository: str
    window_opening: WindowOpening
    the_set: tuple[AttemptId, ...]
    runs_left_out: tuple[LeftOutRun, ...]
    runtime_pin_guard_run: AttemptId
    cut_off: datetime
    listing: RunListing
    first_improvement_merge: ImprovementMerge | None
    children_checked: ChildrenChecked
    api_reads: tuple[ApiRead, ...]
    pull_request_evidence: tuple[PullRequestEvidence, ...]
    contract_fixes: tuple[ContractFix, ...]
    contract_bugs: tuple[ContractBug, ...]
    contending_runs: tuple[ContendingRun, ...]
    ancestry_markers: tuple[AncestryMarker, ...]
    ancestry: tuple[RunAncestry, ...]
```

- `overlaps` is gone. Which contending runs overlapped a run in the set
  is derived from spans (Decision Log D7). The contending runs' spans
  and the pull-request patterns are derived too, not recorded (Decision
  Log D13). `cut_off` and `listing.taken_at` stay recorded, as values
  the operator attests and the generator cross-checks (Decision Log
  D13).
- The model validator gains one small `_refuse_*` method for each new
  cross-check the tests name, beside the existing checks from PP-1051's
  "Cross-check the recorded choices in their model".
- `parse_choices` lists every pydantic error, one per line, each with
  its location, instead of only the first.

**File**: `tasks/shared/baseline_inventory/ancestry.py`

`_confirm_containment` passes over a `NotMerged` marker. The model has
already refused one recorded as contained. The run commits that
`confirm_ancestry` is given cover every run with a recorded ancestry,
the runs left out included, so a left-out run's ancestry is confirmed
against the repository as a set run's is.

**File**: `tasks/shared/baseline_inventory/errors.py`

```python
@unique
class RemedyKind(StrEnum):
    CHOICES = "choices"
    EVIDENCE = "evidence"
    REGENERATE = "regenerate"
    STOP = "stop"


class BaselineInventoryRefusedError(CiTimingRefusedError):
    remedy: ClassVar[RemedyKind]

    @override
    def __init_subclass__(cls, **kwargs: object) -> None: ...

    @override
    def __str__(self) -> str: ...
```

Every refusal in `errors.py`, PP-1051's included, derives from
`BaselineInventoryRefusedError` and sets its own `remedy` to the kind
the checks table gives it. `__init_subclass__` refuses, at import, a
subclass whose own namespace has no `remedy`. `__str__` alone appends
` (remedy: <kind>)`; the task prints `str(error)` unchanged. Adds
`UnreadableSavedEvidenceError` and `UnreadableNamedRunError`
(evidence), and `UnreadableJobOsError` (stop).

**File**: `tasks/shared/baseline_inventory/saved_evidence.py`

Defines the `contending-runs/<id>/attempt-<n>/jobs.json` path and the
`jobs of <id>/<n>` request text. `read_contending_jobs(root, attempt)`
parses each page's jobs through `ApiJob.from_api`.
`UnreadableRunCopyError` and every parse failure are translated to
`UnreadableSavedEvidenceError`, naming the file.

`read_saved_evidence(root, choices)` is the one loader of the root's
evidence. In this phase it reads the jobs page of every recorded
contending run once, and returns a `SavedEvidence` value. It owns the
root's naming rule (a directory named by a run id is a run copy; the
other names are evidence). No check reads a file.

**File**: `tasks/shared/baseline_inventory/window.py`

`BaselineWindow`, a frozen value with `start`, `cut_off`,
`first_improvement_merge` and `horizon_end`, built once by
`BaselineWindow.of(choices, copied_runs)`. `contains(attempt_time)`
answers whether a time falls from the start to the cut-off, both
included. Phase 5 adds the window checks to this module and Phase 6
adds `required_listing_dates(scope)`.

**File**: `tasks/shared/baseline_inventory/copied_runs.py`

`CopiedRuns`, a frozen value holding a record for every named run,
the set runs' `ApiJob`s, the workflow texts of the set runs and the
scheduled run, the derived runs and the ancestry port. `regeneration.py`
builds it once through `CopiedRuns.read`, which reads the jobs pages
and workflow texts through `RunCopy.open(...)` beside the records,
runs PP-1051's pipeline guard, moved here from `assembly.py`, then
calls `derive_runs` and `confirm_ancestry`, as the checks section
orders. Phase 5 adds `refuse_foreign_workflow_runs` before the pipeline
guard. It translates any `ci_timing` refusal from reading a copy or
building its record into `UnreadableNamedRunError`. PP-1051's
`InventoryInputs.workflow_texts` is read from it, and `assemble` takes
its derived runs instead of calling `derive_runs`. `regeneration.py`
re-raises an `UnreadableRunnerOsError` from `assemble` as
`UnreadableJobOsError`.

**File**: `tasks/shared/baseline_inventory/overlaps.py`

`set_run_span(attempt_time, jobs)`, `contending_run_span(jobs, horizon_end)`
and `overlapping(set_span, contending_spans)` are pure functions over
`TimeSpan`s and `ApiJob`s. A contending run with no jobs has no span and
overlaps nothing. A contending run with a job that has not completed is
taken to run until `horizon_end`, so an unfinished run is never missed.
Assembly calls these functions over `CopiedRuns` and `SavedEvidence`,
and passes the result to the index as an `overlapped_by` value.
`index_document.py` only renders that value. Assembly opens no file.

**File**: `tasks/shared/baseline_inventory/verification.py`

`refuse_unvouched_inputs(choices, evidence)` and
`refuse_unvouched_runs(choices, evidence, copied_runs, window)`, the
inputs and runs stages of the checks table. In this phase both hold no
check yet. `regeneration.py`'s `inventory_files` follows the order the
checks section gives.

**File**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`

Gains the builder `saved_contending_jobs`, which writes a jobs page
under `saved_evidence.py`'s path. `inventory_fixture_runs()` writes the
fixture's contending run through it.

**File**: `tasks/shared/baseline_inventory/index_document.py`

`INDEX_FORMAT_VERSION` becomes 2. The runs section renders the new facts
where the old ones were. It adds an "Experiment, probe and harness runs"
table showing each run's attempt, kind and span, and, for each run in
the set, its `overlapped_by` or "none".

**Fixture**: `tests/unit/tasks/fixtures/baseline-inventory/choices.json`
is rewritten to v2. It holds an unmerged PP-1033 marker, a read counted
by each source, and one contending run overlapping one run of the set.
It is written to satisfy every Phase 5 rule as well, so Phase 5 leaves
it unchanged:

- every `macos` job of each set run that ran reports 3 CPUs, and no run
  left out as `does-not-qualify` qualifies;
- every `Main` run's `workflow_path` is `.github/workflows/main.yml`,
  and the scheduled run's is `.github/workflows/runtime-pin-guard.yml`;
- every set run contains the opening marker and started before the
  first improvement merge;
- its cut-off is exactly the latest attempt time in the set;
- its opening marker is its latest contract fix, or it has no contract
  fix;
- its children and its unmerged marker are checked after the cut-off;
- every set run's workflow, and every set run's recorded job labels,
  match the baseline `main` run's workflow's resolved runner labels;
- every run left out for `before-opening-marker` records the opening
  marker as not contained.

Phase 6 adds the saved listings, pull requests and read log, and lists
the rules they must satisfy.

The expected files are regenerated by running the task with `--output`
pointing at `expected/`, then inspected and committed.

**File**: `tasks/README.md`

The `##### Baseline inventory` subsection describes choices format
version 2: the window, the listing, the contending runs, the read spans
and count sources, and the merged and unmerged markers. It also names
the four remedy kinds a refusal ends with.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "baseline_inventory or MeasureNamespaceDocs"`
      passes.
- [x] `mise run measure:baseline-inventory -- --copies tests/unit/tasks/fixtures/baseline-inventory/copies --choices tests/unit/tasks/fixtures/baseline-inventory/choices.json --output tests/unit/tasks/fixtures/baseline-inventory/expected --check`
      exits 0 and prints `API requests: 0`.
- [x] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [x] A hand-written v2 document is no harder to edit than v1, and each
      new refusal's message names what to correct. Checked at
      validation: the real choices were written by hand in v2, and every
      refusal names its remedy kind and the field or file to correct.
- [x] In a Markdown preview, the fixture index shows the unmerged
      marker, the read spans, and the contending run's overlap. Checked
      at validation: PP-1033's row reads "not merged by the cut-off",
      each API read has its start and end, and `106/1` is overlapped by
      `900/1 (probe)`.

---

## Phase 5: Baseline qualification, window, workflow and runner-label checks

**Waits for PP-1051 to merge.**

### Overview

This phase adds the checks over the copies that need no saved listing:

- the stricter macOS rule;
- runs left out without a window rule;
- workflow paths;
- the window and its opening marker;
- staleness of the children and marker checks;
- runner labels.

The window rules on left-out runs need the listing and the pull
requests, so all five are confirmed in Phase 6, in one module.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_qualification.py`

Over records built with `tests/unit/tasks/shared/ci_timing/doubles.py`:

- Take a run the tool qualifies, whose judged jobs ran on 3 CPUs but
  whose unjudged `check-measure-harness (macos-latest)` ran on 2, 4 or
  5 CPUs (parametrised). It does not qualify for the baseline, and the
  result names that job and its count in `macos_jobs_off_three_cpus`.
- A `macos` job whose CPU count is not reported stops the run
  qualifying, and appears under `macos_jobs_without_cpu_count`.
- A `macos-intel` job on 4 CPUs leaves the run qualifying.
- A `macos` job that did not run is passed over.
- A run the tool does not qualify for a reason other than CPUs does not
  qualify for the baseline, and keeps that reason in `tool_reasons`.
- A judged `macos` job on 5 CPUs appears in `macos_jobs_off_three_cpus`
  and nowhere in `tool_reasons`. A judged `macos` job with no CPU count
  appears in `macos_jobs_without_cpu_count` and nowhere in
  `tool_reasons`.
- `refuse_unqualified_runs_in_the_set` raises `UnqualifiedRunInSetError`
  for a set run that does not qualify for the baseline. The message
  names the run and each reason, and ends with the remedy "move it to
  runs_left_out, with the window rule it breaks, or does-not-qualify if
  it breaks none". A set of qualifying runs passes.
- `refuse_qualifying_runs_left_out` raises `QualifyingRunLeftOutError`
  for a qualifying run left out as `does-not-qualify`, naming the run. A
  non-qualifying run left out as `does-not-qualify` passes, and so does
  a qualifying run left out for a window rule.
- `MACOS_CPU_KINDS` holds exactly the kinds `macos_cpu_reason` can
  give. Over a `macos` job on 2, 4 and 5 CPUs and one with no count,
  every reason `macos_cpu_reason` gives has a kind in the set.

PP-1051's `test_derived_runs.py` case for `_refuse_unqualified_runs`
moves here as the first `refuse_unqualified_runs_in_the_set` case, with
the new remedy text.

**File**: `tests/unit/tasks/shared/ci_timing/test_qualification.py`

- `macos_cpu_reason` is public and gives the same reasons as before.
  The existing qualification tests are unchanged and pass.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_workflow_jobs.py`

- `labels_of(instance)` gives an instance's resolved runner labels: the
  matrix's `os` for `${{ matrix.os }}`; for
  `${{ matrix.os == '<a>' && '<b>' || matrix.os }}`, as at
  `main.yml:210`, `<b>` when the instance's `os` is `<a>` and its `os`
  otherwise; and the literal label otherwise. So `ubuntu-latest` gives
  `ubuntu-24.04` and `macos-latest` gives `macos-latest`. Any other
  expression, and `${{ matrix.os }}` over a combination with no `os`,
  raise `UnresolvableRunnerLabelsError`, naming the job and the text.
  An unknown instance raises `ValueError`. `os_of` does not call
  `labels_of`: it keeps reading `_labels`, so its behaviour is
  unchanged. PP-1051's cases still pass, including the compound
  expression and the `no-os-axis` job each raising
  `UnreadableRunnerOsError`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_window.py`

- A run in the set whose ancestry records the opening marker as not
  contained raises `RunOutsideWindowError`.
- A run in the set whose attempt time is at or after
  `first_improvement_merge.merged_at` raises `RunOutsideWindowError`.
  One second before passes.
- With `first_improvement_merge: null`, no run is refused for the
  merge.
- `refuse_misrecorded_cut_off`: a cut-off other than the latest attempt
  time in the set raises `MisrecordedCutOffError`, naming both times and
  printing the derived cut-off.
- `refuse_superseded_opening_marker`: an opening marker that is not the
  latest-merged contract fix's marker, when a contract fix exists,
  raises `SupersededOpeningMarkerError` naming the latest fix. With no
  contract fix, any merged opening marker passes.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_staleness.py`

- A `children_checked.checked_at` before the cut-off raises
  `StaleCheckError`. Exactly at the cut-off passes.
- An unmerged marker whose `checked_at` precedes the cut-off raises
  `StaleCheckError`. Exactly at the cut-off passes.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_workflow_identity.py`

- A run in the set, or left out other than as
  `superseded-scheduled-run`, whose `workflow_path` is not
  `.github/workflows/main.yml` raises `ForeignWorkflowRunError`. The
  check picks runs by their place in the choices and never asks a run's
  pipeline. So does a scheduled run, or a run
  left out as `superseded-scheduled-run`, whose path is not
  `.github/workflows/runtime-pin-guard.yml`. A `runtime-pin-guard.yml`
  run left out as `superseded-scheduled-run` passes.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_runner_labels.py`

Each of these raises `RunnerLabelsChangedError`, naming the run, the job
instance and both labels:

- a set run's workflow gives a job a different literal `runs-on:` from
  the baseline `main` run's workflow;
- a set run's workflow changes only `strategy.matrix.os` (for example,
  `macos-latest` to `macos-15`);
- a set run's workflow adds or removes a matrix combination;
- a set run's recorded `JobRecord.runner_labels`, for a job that ran
  and is listed under its instance's name, differ from that instance's
  resolved labels in the baseline workflow.

In addition:

- A set run whose E2E job ran on `ubuntu-24.04` and `macos-latest`,
  under the compound expression at `main.yml:210`, passes.
- A pull-request run whose push-only jobs were skipped with empty
  labels, and whose skipped matrix job is listed once under its bare
  name, passes. Recorded labels are compared only for jobs that ran;
  the workflow comparison covers the rest.
- A workflow with any other unresolvable `runs-on:` expression raises
  `UnresolvableRunnerLabelsError`.
- The identical workflow passes.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`

Built with `saved_runs.py` in `tmp_path`, one case for each Phase 5 row
of the checks table, parametrised over the rows. Each changes one fact
in the fixture and exits 1 with the row's error and remedy kind:

- children checked before the cut-off (`refuse_stale_checks`);
- a `main` run in the set with a 5-CPU unjudged `macos-latest` job
  (`refuse_unqualified_runs_in_the_set`);
- a qualifying run left out as `does-not-qualify`
  (`refuse_qualifying_runs_left_out`);
- a `runtime-pin-guard.yml` run named in the set
  (`refuse_foreign_workflow_runs`);
- a set run that does not contain the opening marker
  (`refuse_runs_outside_the_window`);
- a cut-off one second early (`refuse_misrecorded_cut_off`);
- a workflow with an unresolvable `runs-on:` expression
  (`UnresolvableRunnerLabelsError`, through `labels_of`);
- an opening marker older than a recorded contract fix
  (`refuse_superseded_opening_marker`);
- a set run whose workflow changes a matrix label
  (`refuse_changed_runner_labels`).

Stage order: children checked before the cut-off together with an
unreadable run copy (its `copy.json` valid) refuses with `StaleCheckError`, not
`UnreadableNamedRunError`, which shows that the inputs stage runs
before any record is built.

In addition, the 5-CPU run left out as `does-not-qualify` succeeds, and
appears in the index's `macOS on 5 CPUs` section.

**File**: `tests/unit/tasks/test_measure.py` (`TestMeasureNamespaceDocs`)

- The subsection names the stricter macOS rule and each refusal this
  phase adds.

#### 2. Code (green)

**File**: `tasks/shared/ci_timing/qualification.py`

Rename `_cpu_reason` to `macos_cpu_reason` and update its one caller.
Behaviour is unchanged.

**File**: `tasks/shared/baseline_inventory/workflow_jobs.py`

`WorkflowJobSpec` gains the public `labels_of(instance)`, which finds
the instance's combination and resolves its labels, including the one
conditional form above, through a resolver beside `_labels`. `os_of`
is not changed and does not call it.

**File**: `tasks/shared/baseline_inventory/baseline_qualification.py`

```python
@dataclass(frozen=True, slots=True)
class MacosJobOffThreeCpus:
    job: str
    cpu_count: int


@dataclass(frozen=True, slots=True)
class BaselineQualification:
    tool_reasons: tuple[NonQualifyingReason, ...]
    macos_jobs_off_three_cpus: tuple[MacosJobOffThreeCpus, ...]
    macos_jobs_without_cpu_count: tuple[str, ...]

    @property
    def qualifies(self) -> bool: ...


def baseline_qualification(record: CiRunRecord) -> BaselineQualification: ...
def refuse_unqualified_runs_in_the_set(...) -> None: ...
def refuse_qualifying_runs_left_out(...) -> None: ...
```

`baseline_qualification` applies `macos_cpu_reason` to every job of the
record, judged or not. Each macOS CPU finding is held once:
a small `_macos_finding(job)` takes the job's reason from
`macos_cpu_reason` and its count from the same `JobRecord`.
`tool_reasons` keeps only the tool's reasons whose kind is not in
`MACOS_CPU_KINDS`, defined beside it, and the two macOS fields hold
every job with those findings. PP-1051's
`_refuse_unqualified_runs` (`derived_runs.py`) is replaced by
`refuse_unqualified_runs_in_the_set`, with the remedy text above.

PP-1051's "The macOS sections off 3 CPUs" (`figures.py`) is not
changed. It already takes every `macos` job of a left-out run by its OS,
judged or not, and keys its sections by CPU count, so the index is
unchanged. It shows the counts; `BaselineQualification` decides.

**File**: `tasks/shared/baseline_inventory/window.py`

`refuse_runs_outside_the_window` covers the opening marker's
containment and the first improvement merge.
`refuse_misrecorded_cut_off` covers the cut-off. Both take the runs
stage's four values. `refuse_superseded_opening_marker(choices,
evidence)` covers the latest contract fix.

**File**: `tasks/shared/baseline_inventory/staleness.py`

`refuse_stale_checks(choices, evidence)`.

**File**: `tasks/shared/baseline_inventory/workflow_identity.py`

`refuse_foreign_workflow_runs(choices, records)`, over the records
alone. `CopiedRuns.read` calls it before the pipeline guard.

**File**: `tasks/shared/baseline_inventory/runner_labels.py`

`refuse_changed_runner_labels`, over the runs stage's four values,
takes the baseline `main` run's workflow text and each set run's from
`CopiedRuns`. It compares, per job instance, the labels that
`WorkflowJobSpec.labels_of` resolves, with each set run's workflow and
with each set run's recorded `JobRecord.runner_labels`. A recorded job
is compared only when it ran and is listed under its instance's name;
a skipped job carries no labels and may be listed under a bare name.

**File**: `tasks/shared/baseline_inventory/verification.py`

`refuse_unvouched_inputs` gains `refuse_stale_checks` and
`refuse_superseded_opening_marker`. `refuse_unvouched_runs` gains, in
the checks table's order, every other check this phase adds but
`refuse_foreign_workflow_runs`, which runs in the records stage.

**File**: `tasks/shared/baseline_inventory/errors.py`

Adds `ForeignWorkflowRunError`, `RunOutsideWindowError`,
`MisrecordedCutOffError`, `SupersededOpeningMarkerError` and
`QualifyingRunLeftOutError` (choices), `StaleCheckError` (evidence), and
`RunnerLabelsChangedError` and `UnresolvableRunnerLabelsError` (stop).

**File**: `tasks/README.md`

The subsection gains the stricter macOS rule and this phase's refusals.

The committed fixture is unchanged, because Phase 4 wrote it to satisfy
these rules. Its regeneration test passes as Phase 4 left it, so the
expected index and `INDEX_FORMAT_VERSION` stay where Phase 4 put them.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "baseline_inventory or MeasureNamespaceDocs"`
      passes.
- [x] `mise run test:unit:tasks --filter ci_timing` passes, showing that
      the tool's qualification is unchanged.
- [x] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [x] Each new refusal's message names the run, the job or the time,
      and ends with its remedy kind.
- [x] `jj diff --name-only --from 'trunk()' --to @` shows, under
      `tasks/shared/ci_timing/`, only `qualification.py`, and its diff
      is the rename.

---

## Phase 6: Listing, pull-request, window-rule, read-log and budget checks

**Waits for PP-1051 to merge.**

### Overview

Load the saved listings, pull requests and the read log from the copies
root, and check the facts the choices record against them. Account for
every listed attempt the window requires. Tie each pull-request run to
its pull request. Confirm the window rule of every left-out run. Check
the request budget, and that every saved copy and file was read once
through the log.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_saved_evidence.py`

- `ListingRequest.render` and `ListingRequest.parse` round-trip a
  listing read's `request`,
  `listing <name> repos/<owner>/<repo>/actions/runs?created=<from>..<to>&per_page=100`,
  or the same with `actions/workflows/<file>/runs`, through its name,
  scope (every workflow, or one workflow file) and `created` dates. The
  query's parameters are read in any order. A request in any other form
  raises `UnreadableSavedEvidenceError`, naming the read.
- Every listing request in the contract fixture
  `read-log-sample.jsonl` parses.
- `read_listing(path)` reads a slurped listing (a list of pages, each
  with `workflow_runs` and `total_count`) into `ListedRun`s. Each
  `ListedRun` holds the id, latest attempt, workflow path, head branch,
  head commit, event, the numbers in its `pull_requests`, `created_at`,
  `run_started_at` and `updated_at`.
- A missing listing file, or a file that is not such a listing, raises
  `UnreadableSavedEvidenceError`, naming the file.
- `read_pull_request(directory)` reads the title, body, head branch,
  `merged_at`, merge commit and every commit message across all pages
  of `commits.json`. Each of
  these raises `UnreadableSavedEvidenceError`, naming the file:
  - a missing `pull.json` or `commits.json`;
  - a malformed `pull.json`;
  - a malformed `commits.json`.
- `read_api_reads(path)` reads the JSON lines into `ApiRead`s. A line
  that is not an `ApiRead` raises `UnreadableSavedEvidenceError`,
  naming the line number.
- `read_saved_evidence(root, choices)` loads the listings that
  `listing.files` names, every `pull-requests/<n>/` directory, the read
  log, and each run copy's attempts with the number of files its
  `copy.json` lists. A file's read is the one succeeded read whose
  `request` names it. A file with no such read, or two, loads without
  refusal and holds no read; `refuse_unlogged_evidence` counts reads
  from the loaded log.
- Parametrised over the two sources, a `pull_request_evidence` entry
  and an improvement whose `pull_request` has no saved directory each
  raise `UnreadableSavedEvidenceError`, naming the expected path.
- A run copy whose `copy.json` is not a `CopyManifest` raises
  `UnreadableSavedEvidenceError`, naming that file.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_improvement_merges.py`

A saved pull request has merged exactly when its `merged_at` is set,
and only then is its `merge_commit_sha` a merge commit.

`refuse_misrecorded_improvement_merges` raises
`MisrecordedImprovementMergeError`, printing the derived value, for:

- a `first_improvement_merge` other than the earliest saved `merged_at`
  among the improvements other than [1] and [2], or whose commit is not
  that pull request's merge commit;
- a null `first_improvement_merge` when such an improvement's saved pull
  request has merged, and a non-null one when none has (printing
  `null`);
- a marker named for an improvement recorded as not merged when its
  saved pull request has merged, as merged when its `merged_at` is null
  (printing `not merged`), or as merged with another commit or time;
- an open pull request that carries a `merge_commit_sha`, recorded as
  merged with that commit.

`refuse_stale_improvement_pull_requests` raises
`StaleImprovementPullRequestError`, naming the file and both times,
for an improvement's saved pull request whose read ended before the
cut-off. One read exactly at the cut-off passes.

It passes when the values agree, when no such improvement has merged
and `first_improvement_merge` is null, and when [1]'s or [2]'s merge is
earlier than the first improvement merge.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_listing_completeness.py`

Every check here reads only the listing files that `listing.files`
names. A run listed in several of them is taken from the file whose
read ended last.

- `refuse_incomplete_listings`: each of these raises
  `IncompleteListingError`, naming the file:
  - a two-page listing whose runs number fewer than its `total_count`;
  - pages whose `total_count`s differ;
  - a `total_count` over 1,000, whose message says to split the slice's
    range.
- `refuse_uncovered_listing_ranges`: each of these raises
  `UncoveredListingRangeError`:
  - a listed run created outside its read's `created` dates;
  - a run of another workflow in a one-workflow slice;
  - a scope whose slices leave a day uncovered, naming the day;
  - a scope whose slices start a day late or end a day early.

  `BaselineWindow.required_listing_dates(scope)` gives, for `main.yml`,
  30 days before the window's start to the cut-off; for every workflow,
  30 days before the window's start to the horizon end; and for
  `runtime-pin-guard.yml`, 2 days before the window's start to the
  baseline `main` run's attempt time. Dates are UTC, and both ends of a
  `created` range are included. Slices that abut (`a..b`, then
  `b+1..c`) pass, and so do slices that overlap. A window that starts
  at `23:59:59` UTC requires that day, not the next.
- `refuse_stale_listings`: a listing file whose read ended before the
  horizon end raises `StaleListingError`, naming the file and both
  times. A fresh slice of the same scope does not excuse a stale one.
  A stale slice that `listing.files` no longer names is passed over.
- `refuse_misrecorded_listing_time`: a `listing.taken_at` other than the
  latest end among the reads of the files `listing.files` names raises
  `MisrecordedListingTimeError`, printing the derived time.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_run_accounting.py`

An attempt's time is its run's `created_at` for attempt 1,
`run_started_at` for the latest attempt, and its record's attempt time
for an attempt between them that has a copy (PP-1051's `attempt_time`).

- `refuse_unfetched_listed_runs`: each of these, with no copy, raises
  `UnfetchedListedRunError` naming `<run-id>/<attempt>`:
  - a listed `Main` first or latest attempt that `window.contains`,
    including a re-run of a run created before the window;
  - an attempt between the first and the latest, of a run whose first
    attempt time is at or before the cut-off and whose latest is at or
    after the window's start;
  - a newer attempt that only the later of two slices lists.

  A first or latest attempt after the cut-off is not required.
- `refuse_unaccounted_listed_runs`: a required attempt that has a copy,
  whose time the window contains, and that no list holds raises
  `UnaccountedListedRunError` naming `<run-id>/<attempt>`. A fetched
  attempt between the first and the latest whose record places it after
  the cut-off is accounted for when it is left out for
  `after-the-cut-off`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_window.py`

- `refuse_earlier_opening_runs` covers every listed push run of
  `main.yml` whose first attempt time precedes the opening run's. It
  takes no lower bound from the marker's attested `merged_at`, so a
  misrecorded merge time cannot narrow the search; a run from before
  the true merge cannot contain the marker and passes. One whose head
  commit contains the marker raises `EarlierOpeningRunError` naming
  that run. A recording fake port shows that:
  - the opening run itself is never asked about, and passes;
  - a run whose head commit does not contain the marker passes, and so
    does a run from before the marker's `merged_at`;
  - a pull-request run is never asked about;
  - a head commit the repository lacks raises `UnreadableAncestryError`,
    whose remedy is to fetch `main`.

  Pull-request runs are left out because the marker's own merge creates
  a push run on `main` at `merged_at`. A pull-request run contains the
  marker only once its branch has taken in that merge, after that push
  run was created, so it can never be the earlier run. Its head commit
  may also be absent from any checkout.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_scheduled_run.py`

- `refuse_superseded_runtime_pin_guard_run`: either of the following,
  when the latest such run has a copy, raises
  `SupersededRuntimePinGuardRunError`, naming it, whose remedy is to
  point `runtime_pin_guard_run` at it and leave the old one out as
  `superseded-scheduled-run`:
  - a scheduled run that is not the latest `runtime-pin-guard.yml` run
    created before the baseline `main` run's attempt time;
  - a `workflow_dispatch` run that is latest and is not the one chosen.

  The same cases, when the latest run has no copy, raise
  `UnfetchedRuntimePinGuardRunError`, whose remedy is to fetch it. A
  run created at or after the baseline `main` run is passed over.
- `refuse_unconfirmed_superseded_scheduled_runs`: a run left out as
  `superseded-scheduled-run` that no `runtime-pin-guard-runs` slice
  lists, or that is the scheduled run, raises
  `UnconfirmedSupersededScheduledRunError`, naming the run. A listed
  older `runtime-pin-guard.yml` run left out that way passes.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_contending_runs.py`

For a listed run on a `ci-experiment/` branch, or of a workflow in
`listing.contending_workflows`, whose `[created_at, updated_at]` meets
the window's start to its horizon end, each attempt from 1 to its
listed latest:

- with no saved jobs page, `refuse_unsaved_contending_runs` raises
  `UnsavedContendingRunError`, naming the attempt;
- with a saved jobs page but absent from `contending_runs`,
  `refuse_unrecorded_contending_runs` raises
  `UnrecordedContendingRunError`, naming the attempt.

A run whose latest attempt is 2 and whose attempt 1 has no saved page
is refused. The same run one second outside that span is not required.
A run created 20 days before the window's start and re-run inside it
is required.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_window_rules.py`

`refuse_unconfirmed_window_rules(choices, evidence, copied_runs, window)`
confirms each left-out run's window rule. Each of these raises
`UnconfirmedWindowRuleError`, naming the run and the rule:

- `before-opening-marker` on a run whose recorded ancestry contains the
  opening marker (the model has already required that ancestry, and
  `confirm_ancestry` confirms it);
- `after-first-improvement-merge` on a run whose attempt time precedes
  the merge, or when `first_improvement_merge` is null;
- `after-the-cut-off` on a run whose attempt time is at or before the
  cut-off;
- `experiment-branch` on a run whose listed head branch does not start
  with `ci-experiment/`, or which no listing holds;
- `pull-request-names-an-improvement` on a run whose saved pull request
  matches no derived pattern.

Each rule passes when its evidence confirms it.
`after-first-improvement-merge` at exactly the merge passes, and
`after-the-cut-off` one second after the cut-off passes.
`does-not-qualify` is not a window rule and is checked in Phase 5.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_pull_requests.py`

- `refuse_unattributed_pull_request_runs`: each of these raises
  `UnattributedPullRequestRunError`, naming the run:
  - a pull-request run in the set with no `pull_request_evidence`;
  - a run left out for `pull-request-names-an-improvement` with none;
  - a recorded number that the run's listed `pull_requests` does not
    hold, when the listing holds any;
  - a saved pull request whose head branch is not the run's listed head
    branch.

  A run whose listed `pull_requests` is empty, as for a pull request
  from a fork, is tied by its head branch alone.
- The patterns are derived from `children_checked.improvements`, other
  than [1] and [2]: `PP-NNNN` and `[n]`, matched case-insensitively.
  Each is escaped, and an ID is bounded so that it does not match a
  longer ID.
- Parametrised matches. Each of these raises
  `ImprovementNamedInPullRequestError` for a run in the set, naming the
  run, the source and the pattern:
  - `pp-1024` in the body;
  - `[16]` in a commit message on the second page;
  - `PP-1018` in the branch name;
  - `PP-1024` in the title.
- Parametrised non-matches. Each of these passes:
  - a lone `16`;
  - `1` or `6` alone;
  - `PP-10240`;
  - `PP-1039`, `[1]`, `PP-1033` or `[2]`;
  - `PP-1045`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_api_budget.py`

- Reads totalling 1,000 within 60 minutes pass. Reads totalling 1,001
  raise `ApiRequestLimitBreachedError`, naming the hour's start and the
  reads.
- A read spanning the boundary of two hours counts in full in both.
- The candidate hours are `[e, e + 60 minutes]` for each read's end
  time `e`.
- Read A spans `[00:00, 00:01]` with 600 requests. Read B spans
  `[01:01, 03:20]` with 401. These raise `ApiRequestLimitBreachedError`,
  because the hour `[00:01, 01:01]` meets both. Moving B to start at
  `01:01:01` passes. This is the case that hours `[t − 60, t]` miss.
- Over 200 cases from a seeded `random.Random`, each of up to 20 reads
  with spans of up to 3 hours and counts up to 400, the busiest hour
  equals a brute-force sweep over every second. No new dependency is
  added.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_read_log_audit.py`

- `refuse_unlogged_evidence`: each of these raises
  `UnloggedEvidenceError`, naming the copy or file:
  - a copy with no succeeded read whose `fetched` names it, and no
    accepted `copy-manifest` read;
  - a saved listing, pull request, commits page or jobs page with no
    succeeded read whose `request` is the one `saved_evidence.py` gives
    it;
  - a copy or file with two succeeded reads naming it.

  A failed read naming the file does not count. A carried
  `earlier window:` read names nothing.
- `refuse_unrecorded_api_reads`: `api_reads` equal to the log's lines
  plus four `copy-manifest` reads passes. Any of the following raises
  `UnrecordedApiReadError`, naming the line:
  - a log line missing from `api_reads`;
  - a log line whose span or count differs from its entry;
  - a read in `api_reads` that is neither in the log nor counted by
    `copy-manifest`.
- `refuse_unfounded_copy_manifest_reads`: four `copy-manifest` reads
  counting 31, 34, 34 and 34, over copies whose `copy.json` lists 29,
  32, 32 and 32 files, pass. Each of these raises
  `UnfoundedCopyManifestReadError`, naming the read:
  - a `copy-manifest` read naming a copy that has a logged fetch;
  - a `copy-manifest` read naming a run with no copy;
  - two `copy-manifest` reads naming the same copy;
  - a `requests_made` other than the copy's listed files plus 2,
    printing the derived count.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_assembly.py`

The index lists:

- the saved evidence files with their digests;
- each listing slice with its scope, dates and read time;
- the derived patterns for each pull-request run;
- the contending runs' derived spans, and "no jobs" for a run without
  any;
- the busiest hour with its request total.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`

One `tmp_path` case for each Phase 6 row of the checks table,
parametrised over the rows, and one for each reader and each window
rule. Each changes one saved file or one fact in the choices, and exits
1 with the row's error and remedy kind:

- a malformed listing, a missing pull request and a malformed read-log
  line (`read_saved_evidence`), each asserting the file's path;
- a listing with fewer runs than its `total_count`
  (`refuse_incomplete_listings`);
- a `main.yml` scope with a one-day gap
  (`refuse_uncovered_listing_ranges`);
- a listing read before the horizon end, not the latest-read one
  (`refuse_stale_listings`);
- a `listing.taken_at` one second early
  (`refuse_misrecorded_listing_time`);
- a listed in-window attempt with no copy
  (`refuse_unfetched_listed_runs`);
- a copied in-window attempt in no list, refused first by the
  `RecordedChoices` validator with `IncompleteRecordedChoicesError`
  (the `refuse_unaccounted_listed_runs` row);
- an earlier listed push run containing the opening marker
  (`refuse_earlier_opening_runs`);
- a scheduled run older than the latest, which has a copy
  (`SupersededRuntimePinGuardRunError`), and one whose latest has no
  copy (`UnfetchedRuntimePinGuardRunError`);
- a run left out as `superseded-scheduled-run` that no slice lists
  (`refuse_unconfirmed_superseded_scheduled_runs`);
- a `first_improvement_merge` one second later than its saved pull
  request's merge (`refuse_misrecorded_improvement_merges`);
- an improvement's pull request read before the cut-off
  (`refuse_stale_improvement_pull_requests`);
- a pull-request run in the set with no `pull_request_evidence`
  (`refuse_unattributed_pull_request_runs`);
- a set run's pull request naming `PP-1024`
  (`refuse_improvements_named_in_pull_requests`);
- a listed contending run with no saved jobs page
  (`refuse_unsaved_contending_runs`);
- a saved contending run absent from `contending_runs`
  (`refuse_unrecorded_contending_runs`);
- each of the five window rules, unconfirmed
  (`refuse_unconfirmed_window_rules`), each also asserting the run and
  the rule its message names. The `before-opening-marker` case uses a
  run created after the opening run, so `refuse_earlier_opening_runs`
  does not refuse it first;
- a recorded contending run's jobs page with no logged read
  (`refuse_unlogged_evidence`);
- a log line missing from `api_reads` (`refuse_unrecorded_api_reads`);
- a `copy-manifest` read counting one too few
  (`refuse_unfounded_copy_manifest_reads`);
- reads totalling 1,001 in an hour
  (`refuse_api_request_limit_breach`).

Stage order: a recorded contending run's jobs page with no logged read,
together with an unreadable run copy (its `copy.json` valid), refuses
with `UnloggedEvidenceError`, not `UnreadableNamedRunError`.

A case that changes a read changes its log line and its `api_reads`
entry together, so `refuse_unrecorded_api_reads` does not refuse it
first.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/saved_evidence.py`

Adds the `listings/`, `pull-requests/<n>/` and `reads/api-reads.jsonl`
paths, the request texts of the Locations table, `ListingRequest`, and
the readers above:

- Workflow runs and pull requests are parsed with strict pydantic
  models of only the fields read, so nothing under
  `tasks/shared/ci_timing/` changes.

`read_saved_evidence` now also loads the listed runs, each listing
file's read, the saved pull requests and the read log into
`SavedEvidence`.

**File**: `tasks/shared/baseline_inventory/listing_completeness.py`

`refuse_incomplete_listings`, `refuse_uncovered_listing_ranges`,
`refuse_stale_listings` and `refuse_misrecorded_listing_time`: whether
the listing is whole, covers its dates and is fresh.

**File**: `tasks/shared/baseline_inventory/run_accounting.py`

`refuse_unfetched_listed_runs` and `refuse_unaccounted_listed_runs`.

**File**: `tasks/shared/baseline_inventory/window.py`

Gains `BaselineWindow.required_listing_dates(scope)` and
`refuse_earlier_opening_runs`, which takes the same `CommitAncestry`
port as `confirm_ancestry`, from `CopiedRuns`.

**File**: `tasks/shared/baseline_inventory/scheduled_run.py`

`refuse_superseded_runtime_pin_guard_run` and
`refuse_unconfirmed_superseded_scheduled_runs`.

**File**: `tasks/shared/baseline_inventory/improvement_merges.py`

`refuse_misrecorded_improvement_merges(choices, evidence)` and
`refuse_stale_improvement_pull_requests(choices, evidence)`, over the
saved pull requests of the improvements that record one and their reads
in the log.

**File**: `tasks/shared/baseline_inventory/contending_runs.py`

`refuse_unsaved_contending_runs` and `refuse_unrecorded_contending_runs`,
per attempt from 1 to the listed latest.

**File**: `tasks/shared/baseline_inventory/window_rules.py`

`refuse_unconfirmed_window_rules`, the one home of every window rule's
confirmation. The head branch comes only from the listed runs, the
attempt time and ancestry only from `CopiedRuns` and the choices, the
window only from `BaselineWindow`, and the pull request only from the
saved pull requests.

**File**: `tasks/shared/baseline_inventory/pull_requests.py`

`refuse_unattributed_pull_request_runs`,
`improvement_patterns(children_checked)`,
`names_an_improvement(pull_request, patterns)` and
`refuse_improvements_named_in_pull_requests`. `window_rules.py` uses
`names_an_improvement`. PP-1051's `_refuse_pull_requests_with_no_evidence`
(`assembly.py`) and its test are removed, since
`refuse_unattributed_pull_request_runs` refuses the same runs, earlier
and with a kind.

**File**: `tasks/shared/baseline_inventory/read_log_audit.py`

`refuse_unlogged_evidence`, `refuse_unrecorded_api_reads` and
`refuse_unfounded_copy_manifest_reads`. A copy's saved responses are the
`files` its `copy.json` lists, which `SavedEvidence` holds; no check
opens a manifest.

**File**: `tasks/shared/baseline_inventory/api_budget.py`

`refuse_api_request_limit_breach`. For each read's end time `e`, it sums
the requests of every read whose span meets `[e, e + 60 minutes]`. The
maximum over those `e` is the busiest hour. Any hour can slide later,
without losing a read, until its start reaches the earliest end among
the reads it meets.

**File**: `tasks/shared/baseline_inventory/verification.py`

Each stage gains this phase's checks in the checks table's order:
`refuse_unvouched_inputs` those marked inputs, and
`refuse_unvouched_runs` those marked runs.

**File**: `tasks/shared/baseline_inventory/errors.py`

Adds `IncompleteListingError`, `UncoveredListingRangeError`,
`StaleListingError`, `UnfetchedListedRunError`,
`UnsavedContendingRunError`, `UnfetchedRuntimePinGuardRunError` and
`StaleImprovementPullRequestError` (evidence);
`MisrecordedListingTimeError`, `MisrecordedImprovementMergeError`,
`SupersededRuntimePinGuardRunError`,
`UnaccountedListedRunError`, `EarlierOpeningRunError`,
`UnattributedPullRequestRunError`,
`UnconfirmedSupersededScheduledRunError`,
`ImprovementNamedInPullRequestError`, `UnrecordedContendingRunError`,
`UnconfirmedWindowRuleError`, `UnrecordedApiReadError` and
`UnfoundedCopyManifestReadError` (choices); and `UnloggedEvidenceError`
and `ApiRequestLimitBreachedError` (stop).

**File**: `tasks/shared/baseline_inventory/index_document.py`

`INDEX_FORMAT_VERSION` becomes 3. The runs section gains:

- the saved evidence digests (each file's `sha256:`, as `copy_digest`
  takes a directory's);
- the listing slices, with their scopes, dates and read times;
- the derived patterns;
- the busiest hour.

**File**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`

`inventory_fixture_runs()` also writes listings, pull requests and the
read log into the fixture root. It does so through the builders
`saved_listing`, `saved_pull_request` and `saved_read_log`, which use
`saved_evidence.py`'s paths and `ListingRequest.render`. A further
builder, `fetched_run`, writes a copy together with its read-log line,
its `api_reads` entry and its listing entry. Every Phase 4 and Phase 5
task case that adds or moves a run switches to it, so each still
refuses with its own row's error once Phase 6's checks run first. The
fixture is written to satisfy every Phase 6 rule:

- every copy and saved file has exactly one succeeded read in the log,
  with the request text the Locations table gives it;
- `api_reads` is the log plus one `copy-manifest` read for each copy
  without a logged fetch, counting its listed files plus 2;
- each listing slice holds every run its `total_count` says, its runs
  lie in its dates and scope, and each scope's slices cover the
  required dates;
- every listing was read after the horizon end, and `listing.taken_at`
  is the latest of those reads;
- every listed `Main` attempt the window requires has a copy and is in
  a list;
- no listed push run before the opening run contains the opening
  marker, in the fixture's ancestry port;
- the scheduled run is the latest listed `runtime-pin-guard.yml` run
  created before the baseline `main` run;
- `first_improvement_merge` and PP-1033's marker agree with the saved
  pull requests of the improvements that record one, each read after
  the cut-off;
- each pull-request run in the set has `pull_request_evidence` tied to
  it by number and head branch, and none names an improvement;
- every attempt of every listed contending run meeting the horizon has
  a saved jobs page and is recorded;
- each left-out run's window rule is confirmed by its record, listing
  or pull request;
- no hour holds more than 1,000 requests.

The expected files are regenerated and committed, and an `[index]`
version 3 entry is added.

**File**: `tasks/README.md`

The `##### Baseline inventory` subsection gains the saved evidence
layout under the copies root, and the request text of each saved file's
read. It also states that the task checks the listing, the pull
requests, the improvement merges, the window rules, the overlaps, the
read log and the request budget. `TestMeasureNamespaceDocs` asserts the phrases `listings/`,
`reads/api-reads.jsonl` and `1,000 requests`.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "baseline_inventory or MeasureNamespaceDocs"`
      passes.
- [x] The fixture `--check` command exits 0 with `API requests: 0`.
- [x] `mise run check` and `mise run` exit 0.

#### Manual Verification

- [x] Against the real copies root from Phase 3, run a draft choices
      file through the task. It produces the refusals expected of its
      gaps, and each message says exactly what to record and which kind
      of remedy applies.

The draft, run offline on 2026-12-22 against the read-only real root,
named all 37 copied attempts, the 9 listing slices, the read log's 62
lines and the four copy-manifest reads. The task passed its inputs
stage: every copy and saved file had one read, `api_reads` matched the
log, the four counts were founded, the slices were whole and the busiest
hour was under 1,000 requests. It then refused the scheduled run, which
Phase 3 has not fetched, as `UnreadableNamedRunError` (evidence). The
runs-stage checks, run directly over the same records offline, passed
the listing ranges, the unfetched and unaccounted attempts, the earlier
opening runs against the checkout, the pull-request attribution of all
29 pull-request attempts by head branch, the improvement patterns, the
contending runs and the window rules. They refused the scheduled run as
`UnfetchedRuntimePinGuardRunError`, naming `50624496037/1`, and the four
attempts whose heads PR #319 lost (`50704839025/1`, `50705009289/1`,
`50710060563/1`, `50711749767/1`) as `UnverifiablePullRequestHeadError`
(choices). Left out as `unverifiable-pull-request-head`, they passed.
The draft's other facts (the cut-off, the window's marker time, the
set) are placeholders until Phase 7.

---

## Phase 7: Record and commit the inventory

**Waits for PP-1051 to merge and for Phases 1–6.**

### Overview

Write the real recorded choices, run the task, resolve every refusal,
commit the three files, and confirm offline regeneration.

### Changes Required

#### 1. The recorded choices

**File**: `meta/measurements/PP-1014-baseline-inventory-choices.json`

Written by hand from Phase 3's outputs:

- `window`: opened by `50686327383/1`, with marker `PP-1045` (commit
  `2022045a6bf7a158948bd9016b077f124921d831`). If a contract fix has
  reset the window, use the latest contract fix's marker instead.
- `ancestry_markers`: `PP-1045`, merged. `PP-1033`, either merged with
  its commit and time, or unmerged with the time that was checked, as
  its saved pull request shows. Each contract fix, merged with its
  commit.
- `the_set`: every attempt the listing shows, from the window's start
  to the cut-off, that qualifies for the baseline and that no window
  rule excludes. The operator does not choose among them.
- `runs_left_out`: every other attempt fetched. Each has its
  `LeftOutReason`: one of the five window rules, `does-not-qualify`
  when it is left out only because it does not qualify for the
  baseline, or `superseded-scheduled-run` for a scheduled run fetched
  before a later one was found.
- `api_reads`: `jq -s . "$READ_LOG"`, plus the four PP-1050 fetches
  described in Decision Log D8.
- `listing`: `files` names every listing slice the generator reads,
  `taken_at` is the latest end among their reads in the log, and
  `contending_workflows` names the workflows of step 5.
- `ancestry`: for every run in the set and every run left out for
  `before-opening-marker`, a containment for every marker.
- The remaining fields: `cut_off`, `children_checked` (with each
  improvement's number, and its pull request where step 2 saved one),
  `first_improvement_merge` or `null`,
  `pull_request_evidence`, `contending_runs`, `contract_fixes`,
  `contract_bugs`, and `runtime_pin_guard_run`.

#### 2. Generate and commit

```bash
mise run measure:baseline-inventory -- --copies "$COPIES"
```

Resolve each refusal as its remedy kind says:

- **choices**: correct the choices. Never edit the copies or the log.
- **evidence**: fetch `main` into the repository, or go through
  Phase 3, "Reopening the root", as the message says.
- **regenerate**: run the task without `--check` and commit its output.
- **stop**: a real gap. Examples are a lane contract break in a lane
  source run, a failing harness on every `main` run, a changed runner
  label, an evidence file with two reads, or a budget breach.
  Raise a bug that blocks PP-1027, as the work item says, or report to
  the coordinator.

Then commit with
`jj commit meta/measurements/PP-1014-baseline-inventory.md meta/measurements/PP-1014-baseline-inventory.json meta/measurements/PP-1014-baseline-inventory-choices.json meta/work/PP-1027-record-the-ci-baseline-inventory.md meta/work/PP-1029-preserve-the-reference-runs-logs.md meta/plans/2026-12-21-PP-1027-record-the-ci-baseline-inventory.md tests/unit/tasks/fixtures/baseline-inventory/read-log-sample.jsonl -m "Record the PP-1014 baseline inventory"`.

#### 3. The contract fixture

Before the commit, rewrite
`tests/unit/tasks/fixtures/baseline-inventory/read-log-sample.jsonl`
from `$READ_LOG`: one real line of every request form, the listing,
pull request, commits, jobs page and `measure:ci-run` reads, and a
failed read. `mise run test:unit:tasks --filter baseline_inventory`
then parses each line through `read_api_reads` and each listing request
through `ListingRequest.parse`, so the parser is pinned to the real
script's output rather than the rehearsal's.

#### 4. Preservation

- The copies root stays read-only on the operator's machine, with
  `$BASELINE/SHA256SUMS`, and in the operator's Time Machine backups,
  until PP-1029's baseline part is done.
- PP-1029's work item already names the root (Phase 1). Add to it the
  oldest run's date, and so the deadline, and update its `last_updated`
  and `last_updated_by`.

### Success Criteria

#### Automated Verification

- [x] `mise run measure:baseline-inventory -- --copies "$COPIES" --check`
      exits 0 with the network off, and prints `API requests: 0`.
      Run with every HTTP proxy pointed at a closed port and a dummy
      `GH_TOKEN`, so no request could reach GitHub.
- [x] `read_inventory` of the committed JSON succeeds. PP-1051's task
      tests read it when it exists.
- [x] `jj diff --name-only -r @-` shows only the three files under
      `meta/measurements/`, PP-1027's and PP-1029's work items, this
      plan, and `read-log-sample.jsonl`.
- [x] Every line of `read-log-sample.jsonl` appears, unchanged, in
      `$READ_LOG`, and the file holds a line of every request form.
- [x] `shasum -a 256 -c "$BASELINE/SHA256SUMS"` passes from `$COPIES`,
      and `find "$COPIES" -perm -u+w` prints nothing.
- [x] `mise run` exits 0.

#### Manual Verification

- [x] Walk every PP-1027 acceptance criterion against the committed
      index, ticking each one. Every criterion holds and is ticked.
      `mise run` exits 0 was ticked last, once PP-1060's fix of two
      `docs-site/` advisories had merged. The change-set criterion is
      restated to the decided scope and split from `mise run` (D74).
- [x] Each `main` run in the set states whether it contains PP-1033's
      merge.
- [x] A fresh clone of the commit, given `$COPIES` and no network,
      regenerates both files byte for byte. Checked at validation in a
      throwaway jj workspace at the stack's tip, in format 2: with the
      inventory file, the index and the 24 test files deleted, every
      HTTP proxy pointed at a closed port and a dummy `GH_TOKEN`, the
      task rewrote all 26 files from the sealed root, printed
      `API requests: 0`, and `diff -r` against the committed
      `meta/measurements/` found no difference.

The recording ran on 2026-12-22. The set is 16 attempts: the 5 `main`
attempts `50686327383/1`, `50708091811/1`, `50710528049/1`,
`50716900970/1` and `51096919930/4`, and 11 pull-request attempts. The
cut-off is `51096919930/4`'s attempt time, 2026-12-22T16:50:51Z. The
baseline `main` run is `50716900970/1`, the latest in the set whose
`check-measure-harness` instances all succeeded: `51096919930/4`'s macOS
instance was cancelled without a runner. The scheduled run is
`50624496037/1`, the latest `runtime-pin-guard.yml` run created before
it. 64 attempts are left out: 54 that do not qualify, 6 whose pull
requests name an improvement, and PR #319's four unverifiable heads. No
improvement other than [1] has merged, and PP-1033 has not. The task
wrote both files with no refusal on its first run.

PP-1049's acceptance against this inventory, `measure:check-coverage`
over the source runs `50716900970/1`, `51046993132/7` and
`50624496037/1`, offline from the sealed root, reports `Coverage:
holds` and `API requests: 0` (Decision Log D61).

---

## Phase 8: Store each test once, one file per lane

**Waits for Phase 7 and for PP-1049 to merge (it has, in PR #327).**

### Overview

The recorded inventory is 23,498,606 bytes. 93% of it is the `tests`
section, because every `BaselineTest` repeats its leaf and its whole
`ExecutedTest` inside each per-OS `SourcedReference`, and each
reference repeats its source run. But that run is always the lane's
`source`, which `lanes` already records. This phase stores each
baseline test's leaf, name, pass label and OSes once, derives its
per-OS references from the lane sources, and splits the inventory into
a small inventory file and one test file per leaf. That is inventory
format version 2 (Decision Log D62–D68).

The answers do not change. `BaselineInventory.references()`,
`tests_of`, `lanes`, `pipeline`, `checks` and
`lane_sources_beyond_baseline` give what they gave under format 1, in
the same order. PP-1049's report and JSON document are byte for byte
what they were. Before the format changes, a characterisation step pins
the format 1 references of the fixture and of the real inventory. The
format change must keep those pins green.

The phase lands in five commits, each leaving `mise run` green:

1. Take in `main`, which holds PP-1049's coverage check.
2. Pin the format 1 references, and capture PP-1049's outputs.
3. Name a leaf's test file.
4. Inventory format version 2, the generator, the fixtures, PP-1049's
   test builders, the README, the work item, and the real inventory
   regenerated. These are one commit, because the committed inventory
   must be readable at every commit, and the format 1 shape cannot be
   read once a `BaselineTest` holds no references.
5. Record the sizes in this plan.

### Size

Estimated before the change by re-serialising format 1's `tests` per
leaf as format 2 does, then measured over the committed format 2 files
with `wc -c`:

| | Estimate | Measured bytes |
|---|---|---|
| Format 1, `PP-1014-baseline-inventory.json` | | 23,498,606 |
| Format 2, the inventory file | about 91,000 | 91,718 |
| Format 2, the 24 test files together | about 5,673,000 | 5,664,394 |
| Format 2, in all | about 5,764,000 | 5,756,112, 24.5% of format 1 |
| Largest test file, `test%3Aunit%3Atasks.json` | about 2,295,000 | 2,295,474 |
| Next, `test%3Aunit%3Acli.json` | about 1,989,000 | 1,988,996 |

The test names alone are 2,432,100 bytes of JSON strings, so no layout
of these facts goes far below 2.5 MB. The measured total is 0.14% under
the estimate.

### The format and the file layout

```
meta/measurements/PP-1014-baseline-inventory.json              the inventory file
meta/measurements/PP-1014-baseline-inventory/tests/<name>.json one per leaf the lanes list
meta/measurements/PP-1014-baseline-inventory.md                the index, as before
meta/measurements/PP-1014-baseline-inventory-choices.json      unchanged
```

The test directory is `<inventory file's stem>/tests/`, beside the
inventory file. So an inventory written as `inventory.json` keeps its
tests under `inventory/tests/`, as PP-1049's test builders write it.
`read_inventory` expects the test directory named for the stem of the
file it reads. The inventory file's bytes therefore depend on its own
name, so `inventory_texts` takes the name as a required argument. A copy
of the inventory, such as one given to `measure:check-coverage
--inventory`, keeps its file name and its `<stem>/tests/` directory
beside it; the refusal of a misplaced entry names the path it expected
and says so.

The inventory file (`InventoryDocument`):

```json
{
  "format_version": 2,
  "baseline_commit": "…",
  "baseline_main_run": "50716900970/1",
  "runs": […],
  "runtime_pin_guard_run": {…},
  "test_files": [
    {
      "leaf": "test:unit:tasks",
      "file": "PP-1014-baseline-inventory/tests/test%3Aunit%3Atasks.json",
      "digest": "sha256:…"
    }
  ],
  "lanes": […],
  "pipelines": […],
  "checks": […]
}
```

`runs`, `runtime_pin_guard_run`, `lanes`, `pipelines` and `checks` keep
their format 1 shapes. `test_files` lists one entry for every leaf that
`lanes` lists, sorted by leaf. A leaf whose lanes hold no test still has
a file, with no tests in it. `file` is relative to the inventory file's
directory. `digest` is the SHA-256 of the file's bytes, in the
`sha256:<hex>` form that copy digests and `format-digests.toml` use.

A test file (`LeafTestsDocument`):

```json
{
  "leaf": "test:unit:tasks",
  "tests": [
    {
      "test": {"pass_label": null, "name": "tests/unit/tasks/…::test_a"},
      "oses": ["ubuntu", "macos"]
    }
  ]
}
```

Tests keep format 1's order, which is leaf, then pass label, then name
(`tests_and_lanes._test_order`). A test's `oses` are in `OperatingSystem`
order, with no repeats, and there is at least one. Every file is
`model_dump_json(indent=2)` plus one newline, encoded once as UTF-8. Its
digest is taken over those bytes and the same bytes are written with
`atomic_write_bytes`, so the digest matches the file whatever the
locale.

Reading concatenates the test files in `test_files` order, so a write
and a read give back the same `tests` only when they are grouped by
leaf in leaf order. `inventory_texts` refuses, with
`UnwritableBaselineInventoryError`, an inventory whose tests are not so
grouped, rather than reorder them. The generator always sorts its
tests, so the refusal guards other writers, such as test builders.

A leaf's file name keeps each lower-case ASCII letter, digit and hyphen.
It writes every other byte of the leaf's UTF-8 as `%XX`, in upper-case
hex, then adds `.json`. So `test:unit:tasks` is stored as
`test%3Aunit%3Atasks.json`. The name is reversible, and reading a name
back refuses any form the writer would not produce. The name is ASCII,
so no filesystem normalises it. It holds no `/`, `.` or `..` of its
own. Two leaves never share a name, even on a case-insensitive
filesystem, because letters outside an escape are lower case and a
`%` always opens an escape. A name is at most 251 bytes, so that the
`.tmp` sibling `atomic_write_bytes` writes first stays within the
255-byte limit of APFS and ext4 (Decision Log D64). An empty leaf, or
one whose name would pass 251 bytes, is refused with
`UnwritableBaselineInventoryError`, a write-side refusal.

What becomes derived:

- `SourcedReference` is no longer stored. `BaselineInventory.references()`
  builds each one from a test's leaf, each OS in its `oses`, its
  `ExecutedTest`, and the `source` of lane `(leaf, os)`. The order is
  tests in order, then OSes in order, which is format 1's stored order.
  They are derived once per instance, in the validator once the checks
  that make the derivation total have passed, and held in a private
  attribute. `references()` returns that tuple, so PP-1049's repeated
  calls cost no more than format 1's.
- `BaselineTest.oses` stays stored. It is the one fact that says which
  OS lanes ran the test.

### Changes Required

#### 1. Take in `main`

`jj git fetch`, then a merge of the stack's tip with `main@origin`,
described as "Merge main into PP-1027 after PP-1049 merged". `main`
adds `tasks/shared/baseline_coverage/`, `measure:check-coverage`, its
README section and its tests, which import PP-1051's test builders
(`assembly_runs.inventory_inputs`, `scenario_choices`,
`check_runs.guard_run`, `saved_runs`) that Phases 4–6 changed. Resolve
any conflict in `tasks/measure.py`, `tasks/README.md` or
`tests/unit/tasks/test_measure.py` by keeping both sides. If a PP-1049
test fails against Phases 4–6's builders, adapt only the PP-1049 test
builder that breaks (`tests/unit/tasks/shared/baseline_coverage/saved_sets.py`
and its neighbours). Change no production code under
`tasks/shared/baseline_coverage/`. Before committing, `jj log -r
'conflicts() & ::@'` prints nothing, so no conflict marker is carried
into the stack.

#### 2. Pin the format 1 references and capture PP-1049's outputs

This step is green from the start. It is the safety net the format
change must keep green.

**File**: `tests/unit/tasks/shared/baseline_inventory/inventory_references.py`
(new test helper, beside its one user and its fixtures)

`references_listing(references) -> str` writes one line per
`SourcedReference`: `f"{sourced.reference.text}\t{sourced.run}\n"`, in
order. A reference's text escapes every whitespace character, so the
tab and the newline are unambiguous. `references_digest(references)` is
`sha256_digest` of that listing's UTF-8 bytes.

**File**: `tests/unit/tasks/fixtures/baseline-inventory/format-1-references.txt`
(new)

The fixture's format 1 references, written once by `references_listing`
from `read_inventory(expected/PP-1014-baseline-inventory.json)` at
format 1.

**File**: `tests/unit/tasks/fixtures/baseline-inventory/format-1-references.toml`
(new)

```toml
[real]
count = 45555
digest = "sha256:…"
```

The count and digest of the real inventory's 45,555 format 1 references
(22,580 tests on two OSes and 395 on one), written once from the
committed `meta/measurements/PP-1014-baseline-inventory.json` at
format 1. A listing of the real references would be about 5 MB, so only
the digest is kept.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_format_1_references.py`
(new)

- `test_the_fixtures_references_are_its_format_1_references`:
  `references_listing(read_inventory(EXPECTED / INVENTORY_FILE_NAME).references())`
  equals `format-1-references.txt`.
- `test_the_committed_inventorys_references_are_its_format_1_references`:
  the count and `references_digest` of the committed inventory's
  `references()` equal `[real]`. It is skipped when no inventory is
  committed, as `test_the_committed_inventory_is_readable` is. Its
  failure message says that a deliberate re-recording of the inventory,
  such as after a window reset, re-pins `[real]` from the new
  inventory.

Both pass on format 1 when written. After the format change they read
format 2 through the same `read_inventory`, and must still pass. That
is the user's pin that the derived references equal the old stored
ones.

Outside the repository, capture what PP-1049 answers over the format 1
inventory. Run from this workspace, offline, against the sealed root,
with `COPIES=~/.local/share/accelerator/pp-1014-baseline/copies` and
`SCRATCH=~/.local/share/accelerator/pp-1014-baseline/scratch`:

```bash
mise run measure:check-coverage -- --run 50716900970/1 \
  --run 51046993132/7 --run 50624496037/1 --offline \
  --copies "$COPIES" --mapping > "$SCRATCH/coverage-format-1.txt"
mise run measure:check-coverage -- --run 50716900970/1 \
  --run 51046993132/7 --run 50624496037/1 --offline \
  --copies "$COPIES" --mapping --json > "$SCRATCH/coverage-format-1.json"
cp meta/measurements/PP-1014-baseline-inventory.md "$SCRATCH/index-format-1.md"
```

The report ends `Coverage: holds`, the JSON document says that
coverage holds, and each run prints `API requests: 0`.

Commit: "Pin the baseline inventory's references before storing each
test once".

#### 3. Name a leaf's test file

**Tests (red)**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py`,
`TestALeafsTestFileName`:

- `test:unit:tasks` is named `test%3Aunit%3Atasks.json`.
- Lower-case letters, digits and hyphens are kept. Upper-case letters,
  `.`, `/`, `%`, `_`, whitespace and a non-ASCII character are each
  escaped as their UTF-8 bytes, with upper-case hex.
- Parametrised over those leaves and every leaf of the fixture: the
  leaf read back from its name is the leaf.
- Reading a name back refuses each of these with
  `UnreadableBaselineInventoryError`, naming the file and the canonical
  form:
  - no `.json` suffix;
  - an escape in lower-case hex;
  - an escape of a kept character, such as `%61`;
  - an unescaped character the writer escapes;
  - a broken escape;
  - escapes that are not UTF-8.
- An empty leaf, and a leaf whose name would pass 251 bytes, are
  refused with `UnwritableBaselineInventoryError`. A leaf whose name is
  exactly 251 bytes is named, and `atomic_write_bytes` writes a file of
  that name in `tmp_path`.
- `A` and `a` have names that differ when case is ignored. Every
  case variant of a name other than the name itself is refused by
  `leaf_of_file_name`.
- A deterministic sweep, with no new dependency: every code point from
  U+0000 to U+07FF other than the surrogates, then every two-character
  leaf over an alphabet of a case pair, a digit, `-`, `%`, `.`, `/`,
  `_`, `:`, a space and a multi-byte character. Each leaf's name reads
  back to the leaf, and matches `^([a-z0-9-]|%[0-9A-F]{2})+\.json$`.
  The names, lower-cased, are all distinct.

**Code (green)**: `tasks/shared/ci_timing/baseline_inventory.py` gains
`leaf_file_name(leaf: str) -> str` and `leaf_of_file_name(name: str) -> str`.
`escaped_field` and `_unescaped` take the must-escape rule as a
keyword parameter that defaults to `_must_escape`, so existing
one-argument callers, among them PP-1049's `gate_changes.py` and
`index_document.py`, are unchanged. Only `leaf_file_name` and
`leaf_of_file_name` pass the stricter rule, which keeps only
`[a-z0-9-]`. So one decoder and one
canonical-form check serve both. `UnwritableBaselineInventoryError` is
added to `tasks/shared/ci_timing/errors.py` beside
`UnreadableBaselineInventoryError`.

Commit: "Name each leaf's test file reversibly".

#### 4. Inventory format version 2

##### Tests (red)

**File**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py`

`TestTheInventorysInvariants` and `TestReadingTheInventory`:

- `references()` derives each test's reference on each of its OSes,
  with the run from its lane's `source`. It is in test order, then OS
  order. A test on both OSes, with lanes sourced from different runs,
  gives two references with different runs.
- `tests_of(lane)` is unchanged.
- A test on an OS whose lane `lanes` does not list is refused with
  `ReferencesDoNotSumError`, "belongs to no listed lane", as before,
  not with a `KeyError` from the derivation.
- A test whose `oses` repeat an OS is refused with
  `DuplicateReferenceError`, naming the reference.
- A test with no OS, and a test whose `oses` are out of
  `OperatingSystem` order, are refused with
  `UnreadableBaselineInventoryError`.
- Split tests and miscounted lanes are refused as before.
- `references()` returns the same tuple on every call.
- Removed: `test_a_reference_from_a_run_other_than_its_lanes_source_is_refused`,
  `test_a_test_whose_oses_disagree_with_its_references_is_refused`,
  `test_a_reference_to_another_leaf_than_its_tests_is_refused`,
  `test_a_reference_to_another_identity_than_its_tests_is_refused`,
  and the `a reference's run` case of
  `test_a_run_missing_from_the_runs_is_refused`. The model can no
  longer hold the facts they refused.
- Re-expressed over `oses`, not `references`:
  `test_a_duplicated_reference_is_refused` becomes the repeated-OS
  case; `test_a_reference_whose_lane_is_not_listed_is_refused` becomes
  the test-off-its-lanes case; `test_a_test_split_across_entries_is_refused`
  builds its two entries from leaf, test and OSes. `_with_reference`
  gives way to a `_with_oses` helper.
- `_refused` keeps both legs. Its second leg writes the broken
  inventory's texts to `tmp_path` and reads them with `read_inventory`,
  replacing `parse_inventory(inventory_text(broken))`. A test on a leaf
  that no lane lists cannot reach the model's validator through the
  files: `read_inventory` refuses it first, as an entry for a leaf no
  lane lists, and that case asserts that refusal on its second leg.
  The case moves the example's last test to a leaf that sorts after
  every other, so its tests stay grouped in leaf order and the write
  does not refuse them first. `inventory_texts` writes a file for every
  leaf that the lanes or the tests name, taken as a sorted set without
  repeats, so it never drops a test, and a lane listed twice still
  reaches the model's `ReferencesDoNotSumError`.
- An inventory that varies `tests` or `lanes` is built through the
  constructor, `BaselineInventory(**dict(...))`, never `model_copy`,
  because `model_copy` skips the validator that derives the references.
  The `_with_*` helpers feed only refusal cases, which re-validate
  through `_refused`. Every case that asserts derived references builds
  its inventory through the constructor.

`TestTheInventoryDocument` becomes `TestTheStoredInventory`:

- `write_inventory(example, tmp_path / "inventory.json")` writes the
  inventory file and one test file for each leaf the lanes list, under
  `inventory/tests/`. `read_inventory` of the path gives back `example`.
- `inventory_texts(example, name=EXAMPLE.name)` matches the committed
  example byte for byte: its inventory text against
  `tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example.json`,
  and each test file's text against `EXAMPLE.parent / <its path>`,
  under `baseline-inventory-example/tests/`. All are rewritten as
  format 2.
- `inventory_texts` refuses, with `UnwritableBaselineInventoryError`,
  an inventory whose tests are not grouped by leaf in leaf order.
- `test_files` is sorted by leaf. Each entry's `file` is
  `<stem>/tests/<leaf_file_name(leaf)>`, and its `digest` is the
  SHA-256 of that file's text. A leaf whose lanes hold no test has a
  file with an empty `tests`.
- Writing twice gives the same bytes. The inventory file is written
  after every test file, and a stray file in the test directory, `.json`
  or not, is removed only after the inventory file is written. A recording fake
  of `atomic_write_bytes` and of the removal shows the order. Removal
  touches only regular files directly in the test directory whose
  names do not start with `.`; it neither recurses nor follows links. A
  test directory that does not yet exist is created.
- `format_version` admits only `2`: `get_args` of `InventoryDocument`'s
  annotation is `(2,)`.
- The parametrised refusal "an earlier version" changes from 0 to 1. A
  format 1 document is refused with `UnreadableBaselineInventoryError`,
  naming `format_version` and ending with the regenerate remedy. The
  later-version refusal changes from 2 to 3 and keeps its message. The
  other text-mutation cases, and the not-run venue tests that mutated
  `inventory_text`, edit the written inventory file instead.
  `test_a_not_run_in_a_scheduled_workflow_reads_back` round-trips
  through `write_inventory` and `read_inventory`, and
  `test_a_not_run_names_its_venue_by_kind` reads the venue's `kind` from
  the written inventory file.
- `read_inventory` refuses each of the following with
  `UnreadableBaselineInventoryError`. Each message names the file and
  a fragment of its own reason, and ends `; regenerate the inventory …`:
  - a listed test file that is missing;
  - a listed test file whose bytes do not match its digest;
  - a test file that is not JSON, or not a `LeafTestsDocument`;
  - a test file whose `leaf` is not its entry's leaf;
  - an entry whose `file` is not `<stem>/tests/<leaf_file_name(leaf)>`,
    such as an absolute path, one holding `..`, one under another stem
    or one whose name does not read back to its leaf; the message names
    the path expected, and that a copy keeps its name and its test
    directory;
  - a leaf listed twice;
  - a leaf the lanes list with no entry;
  - an entry for a leaf no lane lists.

  The cases that corrupt a test file go through one helper,
  `written_inventory(tmp_path, inventory, *, edit_inventory=…,
  edit_test_file=…)`, which writes the inventory, applies the edit and
  re-stamps the edited test file's digest, so each case reaches its own
  check rather than the digest check.
- An unlisted file in the test directory is not read. The generator's
  `--check` is what refuses it (below).

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`

- `TestTheFormatDigests`:
  - `test_the_format_versions_are_pinned` asserts `(2, 2)`.
  - `test_every_merged_format_keeps_its_digest` also pins `[inventory]`
    version 1's merged digest,
    `sha256:08af988d79d68156e13e2d0347a943572f08eae9e8fe706ff621d9c888c95491`,
    as a literal, and asserts `set(digests["inventory"]) == {"1", "2"}`.
  - `test_the_inventory_format_is_its_schemas_digest` digests
    `json.dumps({"inventory": InventoryDocument.model_json_schema(), "leaf tests": LeafTestsDocument.model_json_schema(), "layout": sorted(str(leaf_tests_directory("probe.json") / leaf_file_name(leaf)) for leaf in LAYOUT_PROBE_LEAVES)}, sort_keys=True)`,
    so a change to where the test directory sits, its name or the
    naming rule also changes the digest. `LAYOUT_PROBE_LEAVES` is a few fixed leaves in the test,
    such as `test:unit:tasks`, `A.b/c` and one with a multi-byte
    character.
- `TestRegeneration` (writing):
  - The fixture regenerates byte for byte, and the whole regenerated
    tree equals the whole of `expected/`, so an extra file in either is
    caught.
  - The printed `Wrote` lines name every file, test files first, then
    the inventory file, then the index.
  - A stray `.json` file and a stray `x.json.tmp` left in the output's
    test directory are removed by a write, after the inventory file is
    written; a recording fake shows the generator's order as well as
    `write_inventory`'s.
  - `test_the_committed_inventory_is_readable` reads format 2.
  - `test_the_committed_test_directory_holds_only_listed_files`: the
    committed test directory holds exactly the files `test_files`
    lists, ignoring names that start with `.`. Skipped when no
    inventory is committed. So a stray committed file fails in CI, where
    `--check` cannot run over the real copies.
- `TestCheck` (the existing `--check` cases, extended):
  - `test_up_to_date_files_pass_and_are_left_as_they_were` expects
    `Checked` lines for every file, test files first, then the
    inventory file, then the index.
  - `test_a_file_one_byte_off_is_stale_and_left_as_it_was` is
    parametrised over the inventory file, a test file and the index.
    A missing test file is stale, as `test_a_missing_index_is_stale` is
    for the index.
  - A stray `.json` file, and a stray `x.json.tmp`, in the test
    directory are each refused with `StaleBaselineInventoryError`
    (regenerate), naming it. A `.DS_Store` there is ignored.
  - `test_the_stale_remedy_reruns_with_the_paths_it_checked` expects
    "commit every file it writes", not "both files".
- `test_the_index_format_is_its_probes_digest`: the index header now
  prints inventory format version 2, so the probe's digest changes.
  Index format 2 has not merged, so its digest is re-pinned in place, as
  D46 did (Decision Log D68).

**File**: `tests/unit/tasks/shared/baseline_inventory/test_tests_and_lanes.py`

`test_a_test_on_both_oses_is_one_entry_with_two_references` and
`test_every_reference_records_the_run_its_lane_comes_from` assert, over
an inventory assembled from the lane sources, that `references()`
gives the same `SourcedReference`s they asserted of
`entry.references`. Each entry's `oses` are asserted as before.
`TestBaselineLanes.test_each_lanes_count_is_its_references_and_names_its_source`
counts each lane over the same inventory's `references()`, keeping its
count-against-references cross-check.

**File**: `tests/unit/tasks/shared/baseline_coverage/inventories.py`
(PP-1049's builder)

`baseline_test(leaf, name, *oses, source=...)` keeps its signature, so
no call site changes. That includes the `source=` calls in
`test_lane_counts.py`, `test_references.py`, `test_runs.py` and
`test_runs_shown.py`. It now returns a builder-local `SourcedTest`
holding the `BaselineTest`, built from leaf, test and OSes alone, and
its lane source. `inventory(tests=...)` takes `SourcedTest`s or plain
`BaselineTest`s. A plain `BaselineTest` takes `baseline_test`'s default
source, `BASELINE_MAIN_RUN`. So `test_lane_counts.py`'s two
`inventory(tests=TWO_LANES.tests, ...)` calls, whose tests were all
built with that default, keep their lanes and sources unchanged. It
builds `tests` in the order given, as today, because only a written
inventory needs its tests grouped by leaf, and PP-1049's in-memory
inventories are never written but through `assemble`, which sorts.
`_lanes_of` takes each lane's source from them. It refuses two tests
that give one lane different sources. Every PP-1049 test passes
unchanged in its assertions and its call sites.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py`

`test_by_default_it_reads_the_committed_inventory_and_ledger` writes the
saved set's inventory into the measurements directory with
`write_inventory(read_inventory(saved.inventory), …)`, not
`shutil.copy`, so its test files go with it. `SavedSet` holds a path,
not the model. Its expected output is unchanged.

**File**: `tests/unit/tasks/test_measure.py` (`TestMeasureNamespaceDocs`)

The `##### Baseline inventory` subsection names inventory format
version 2, the test directory and the per-leaf test file.

##### Code (green)

**File**: `tasks/shared/ci_timing/baseline_inventory.py`

```python
INVENTORY_FORMAT_VERSION: Final = 2
TEST_FILES_DIRECTORY: Final = "tests"

MAXIMUM_LEAF_FILE_NAME_BYTES: Final = 251

type Sha256Digest = Annotated[
    str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")
]


def sha256_digest(content: bytes) -> Sha256Digest: ...


class BaselineTest(RecordModel):
    leaf: str
    test: ExecutedTest
    oses: tuple[OperatingSystem, ...]

    def references_on_each_os(self) -> tuple[TestReference, ...]: ...


class BaselineInventory(RecordModel):
    baseline_commit: CommitSha
    baseline_main_run: AttemptId
    runs: tuple[InventoryRun, ...]
    runtime_pin_guard_run: InventoryRun
    tests: tuple[BaselineTest, ...]
    lanes: tuple[BaselineLane, ...]
    pipelines: tuple[PipelineInventory, ...]
    checks: tuple[BaselineCheck, ...]

    _references: tuple[SourcedReference, ...] = PrivateAttr()

    def references(self) -> tuple[SourcedReference, ...]: ...


class LeafTest(RecordModel):
    test: ExecutedTest
    oses: tuple[OperatingSystem, ...]


class LeafTestsDocument(RecordModel):
    leaf: str
    tests: tuple[LeafTest, ...]


class LeafTestFile(RecordModel):
    leaf: str
    file: str
    digest: Sha256Digest


class InventoryDocument(RecordModel):
    format_version: Literal[2] = INVENTORY_FORMAT_VERSION
    baseline_commit: CommitSha
    baseline_main_run: AttemptId
    runs: tuple[InventoryRun, ...]
    runtime_pin_guard_run: InventoryRun
    test_files: tuple[LeafTestFile, ...]
    lanes: tuple[BaselineLane, ...]
    pipelines: tuple[PipelineInventory, ...]
    checks: tuple[BaselineCheck, ...]


@dataclass(frozen=True, slots=True)
class InventoryTexts:
    inventory: bytes
    test_files: Mapping[PurePosixPath, bytes]
    inventory_name: str

    def in_writing_order(self) -> Iterator[tuple[PurePosixPath, bytes]]: ...


def leaf_tests_directory(inventory_name: str) -> PurePosixPath: ...
def inventory_texts(
    inventory: BaselineInventory, *, name: str
) -> InventoryTexts: ...
def write_inventory(
    inventory: BaselineInventory, path: Path
) -> InventoryTexts: ...
def stray_test_files(
    texts: InventoryTexts, inventory_path: Path
) -> tuple[Path, ...]: ...
def read_inventory(path: Path) -> BaselineInventory: ...
```

- The in-memory `BaselineInventory` is the domain model. It holds no
  `format_version` and no file names. `InventoryDocument` and
  `LeafTestsDocument` are its stored form, and only `inventory_texts`
  and `read_inventory` convert between the two.
- `BaselineInventory`'s validator runs in two stages, in this order.
  First the checks that make the derivation total:
  `_refuse_repeated_lanes`; `_refuse_tests_off_their_lanes`, a test on
  an OS whose lane is not listed; `_refuse_repeated_oses`, a repeated
  OS, raised as `DuplicateReferenceError`; `_refuse_malformed_oses`, no
  OS or OSes out of order. Then it derives the references once into
  `_references`, and runs the checks over them: `_refuse_unknown_runs`,
  `_refuse_split_tests`, `_refuse_miscounted_lanes`,
  `_refuse_malformed_pipelines` and `_refuse_malformed_checks`.
  `_refuse_unknown_runs` drops its per-reference roles, because every
  derived run is a lane's source, which it already checks.
  `_refuse_duplicate_references`, `_refuse_references_outside_their_test`
  and the run half of `_refuse_references_outside_their_lane` go,
  because they guarded stored copies of facts that are now derived.
- `InventoryDocument`'s validator checks the document alone: its
  `test_files` leaves are sorted and unique, and are exactly the
  leaves the lanes list. `read_inventory` catches its refusals and
  prefixes the path read. `read_inventory` alone checks each `file`,
  with one rule: it equals `leaf_tests_directory(path.name) /
  leaf_file_name(leaf)`. A leaf that cannot be named, empty or too
  long, is refused there as `UnreadableBaselineInventoryError` naming
  the path, not as the write-side error. It then reads each listed file's bytes once,
  checks `sha256_digest` of them before parsing them, checks the file's
  `leaf`, and builds the `BaselineInventory`, whose validator runs the
  invariants above.
- `parse_inventory(text, source=...)` and `inventory_text(inventory)`
  are retired. An inventory is now several files, so `read_inventory`
  and `inventory_texts` replace them. Their only callers are the
  model's own tests and `regeneration.py`.
  `_is_a_later_format` reads `InventoryDocument`'s version.
- `inventory_texts` encodes each text once as UTF-8 and records
  `sha256_digest` of those bytes. `in_writing_order` yields the test
  files, then the inventory file, as paths relative to the inventory
  file's directory. It is the one statement of the writing order.
- `write_inventory` writes them in that order through
  `atomic_write_bytes`, so a write cut short leaves an inventory whose
  digests refuse the half-written files. It then removes
  `stray_test_files(texts, path)`: the regular files directly in the
  test directory, other than names starting with `.`, that the texts
  it has just written do not list. Any such file is a stray, whatever
  its suffix, so a `.json.tmp` left by a killed write is one. It returns
  the texts it wrote. It neither recurses nor follows links. So the model module
  owns the whole stored layout, and every writer, the generator and the
  test builders alike, leaves the same files.
- `saved_evidence.py`'s file digest uses `sha256_digest`.
- Format 1 is not read (Decision Log D65).

**File**: `tasks/shared/baseline_inventory/tests_and_lanes.py`

`baseline_tests` builds `BaselineTest(leaf, test, oses)`. The OSes are
in the model's OS order, through a public `os_order(os)` beside
`lane_order` that the model exposes, rather than redefining
`_OS_ORDER`. The order of the tests is unchanged.
`_vouched_lane_references` keeps its checks.

**File**: `tasks/shared/baseline_inventory/regeneration.py`

- `InventoryFiles` holds the `InventoryTexts` once, built with
  `inventory_texts(inventory, name=INVENTORY_FILE_NAME)`, and the index
  encoded once as UTF-8. `texts()` yields `(relative path, bytes)` from
  its `in_writing_order()`, then the index.
- `write_inventory_files` calls `write_inventory`, then writes the
  index, and prints `Wrote <path>` for each file `texts()` yields.
- `check_inventory_files` compares each file of `texts()`. It then
  refuses, as `StaleBaselineInventoryError`, each of
  `stray_test_files(texts, path)`, judged against the regenerated
  inventory, naming it. Its message ends "and commit every file
  it writes".

**File**: `tasks/shared/baseline_inventory/index_document.py`

Unchanged, apart from what the header prints: inventory format
version 2.

**File**: `tasks/measure.py`

The `baseline-inventory` task's docstring and `--output` help name the
inventory file, its per-leaf test files under
`PP-1014-baseline-inventory/tests/` and the index.

**Fixtures**

- `tests/unit/tasks/fixtures/baseline-inventory/expected/` is
  regenerated by the task with `--output`. It gains
  `PP-1014-baseline-inventory/tests/<name>.json`. Its index differs from
  the format 1 index in the header line alone.
- `tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example.json`
  and its new `baseline-inventory-example/tests/` are rewritten by
  `write_inventory(example_inventory(), EXAMPLE)`, then inspected.
- `tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml`
  gains `[inventory]` `2 = "sha256:…"`, which the failing digest test
  prints. `[index]` `2` is re-pinned in place. `[inventory]` `1` and
  `[index]` `1` are never edited.

**File**: `.gitattributes`

Each test file's digest is checked whenever the inventory is read, so
its bytes must survive a checkout. The inventory's committed files and
the fixtures' inventories are marked `-text`, beside the notices
precedent:
`meta/measurements/PP-1014-baseline-inventory.json -text`,
`meta/measurements/PP-1014-baseline-inventory/** -text`,
`tests/unit/tasks/fixtures/baseline-inventory/expected/** -text` and
`tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example*/** -text`
with `baseline-inventory-example.json -text`.

**File**: `tasks/README.md`

- `##### Baseline inventory`: the task writes the inventory file, one
  test file per leaf under `PP-1014-baseline-inventory/tests/`, and the
  index. It covers what each file holds, how a leaf's file is named, the
  digest in the inventory file, and that the references are derived
  from the lane sources. It also says that `--check` refuses an
  unlisted test file, and that the inventory's format digest is taken
  over both documents' schemas and the test files' layout. The
  format-digest paragraph's `BaselineInventory.model_json_schema()`
  becomes the two documents' schemas and the layout probe.
- PP-1049's `measure:check-coverage` section: the inventory's default,
  `meta/measurements/PP-1014-baseline-inventory.json`, is read with the
  test files beside it. An inventory given with `--inventory` keeps its
  file name, and its `<stem>/tests/` directory sits beside it.

##### The real inventory

From this workspace, offline, with every HTTP proxy pointed at a closed
port and a dummy `GH_TOKEN`, as Phase 7 ran it:

```bash
mise run measure:baseline-inventory -- --copies "$COPIES"
mise run measure:baseline-inventory -- --copies "$COPIES" --check
```

The first replaces the format 1 inventory file with the format 2 one
and writes the test files. The second exits 0 with `API requests: 0`.
Then the two `measure:check-coverage` commands of step 2 run again into
`coverage-format-2.txt` and `coverage-format-2.json`.

**File**: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`

- **Recording**: the operator commits the index document, the inventory
  file `PP-1014-baseline-inventory.json` with its per-leaf test files
  under `PP-1014-baseline-inventory/tests/`, and the recorded choices.
  Add the sentence: "The inventory is stored in format version 2, which
  holds each baseline test once, in a file per leaf; format version 1
  held 23,498,606 bytes, format version 2 holds <measured> bytes."
- "adds no code beyond …" gains "and the inventory's format version 2".
- Out of scope's first bullet: "The inventory model, its text forms and
  the generator, which PP-1051 builds, apart from the inventory's
  stored form, which this item changes to format version 2."
- The offline-regeneration criterion: "it reproduces both committed
  files byte for byte" becomes "it reproduces every committed inventory
  file, the index and each per-leaf test file, byte for byte".
- The criterion listing what the change touches adds:
  - the per-leaf test files under `meta/measurements/`;
  - `tasks/shared/ci_timing/baseline_inventory.py` and its tests and
    example fixture under `tests/unit/tasks/shared/ci_timing/` and
    `tests/unit/tasks/fixtures/ci-timing/`;
  - the `baseline-inventory` task's help in `tasks/measure.py` and
    `tests/unit/tasks/test_measure.py`;
  - `UnwritableBaselineInventoryError` in `tasks/shared/ci_timing/errors.py`;
  - `.gitattributes`, which keeps the inventory files' bytes;
  - PP-1049's test builders under `tests/unit/tasks/shared/baseline_coverage/`;
  - the merge of `main`.
- The Open Questions record the user's decision of 2026-12-22.
- Update `last_updated` and `last_updated_by`.

Commit with jj's snapshot limit raised, as D60 did, because
`test%3Aunit%3Atasks.json` is over 2 MiB:
`jj --config snapshot.max-new-file-size=32MiB commit -m "Store each baseline test once, in a file per leaf"`.
Run every jj command between regenerating and committing with the same
flag. After the commit, `jj file list -r @- meta/measurements/PP-1014-baseline-inventory/tests | wc -l`
prints 24, and `jj --config snapshot.max-new-file-size=32MiB status`
shows a clean working copy.

#### 5. Record the sizes

The Size table above, and D63, get the measured bytes of the inventory
file, of the test files together, of the largest, and of all of them.
The measurement is over the committed files only:
`jj file list meta/measurements/PP-1014-baseline-inventory.json meta/measurements/PP-1014-baseline-inventory | xargs wc -c`,
which prints each file's bytes and the total, on macOS and Linux
alike. Commit: "Record the baseline inventory's size in format 2".

### Success Criteria

#### Automated Verification

- [x] After step 1, `mise run` exits 0 on the merge with `main`, and
      `jj log -r 'conflicts() & ::@'` prints nothing.
- [x] After step 2, `mise run test:unit:tasks --filter format_1_references`
      passes on format 1, and both tests ran (neither skipped).
- [x] `mise run test:unit:tasks --filter "baseline_inventory or baseline_coverage or MeasureNamespaceDocs"`
      passes after steps 3 and 4. The two format 1 reference pins pass,
      unchanged, over format 2.
- [x] The fixture `--check` command exits 0 with `API requests: 0`.
- [x] `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check`
      exits 0 offline and prints `API requests: 0`.
- [x] `cmp "$SCRATCH/coverage-format-1.txt" "$SCRATCH/coverage-format-2.txt"`
      and `cmp "$SCRATCH/coverage-format-1.json" "$SCRATCH/coverage-format-2.json"`
      both exit 0, and the report says `Coverage: holds`.
- [x] `diff "$SCRATCH/index-format-1.md" meta/measurements/PP-1014-baseline-inventory.md`
      shows the header's inventory format version alone.
- [x] `jq -r .format_version meta/measurements/PP-1014-baseline-inventory.json`
      prints `2`, and `ls meta/measurements/PP-1014-baseline-inventory/tests | wc -l`
      prints the number of leaves `lanes` lists (24).
- [x] `shasum -a 256 -c "$BASELINE/SHA256SUMS"` still passes from
      `$COPIES`, and `find "$COPIES" -perm -u+w` prints nothing.
- [x] `accelerator corpus frontmatter validate --file meta/work/PP-1027-record-the-ci-baseline-inventory.md`
      exits 0.
- [x] `mise run build-system:check` and `mise run` exit 0.
      On 2026-12-22 `build-system:check` exits 0, and every task of the
      bare `mise run` exits 0 at each of steps 2 to 4 but
      `docs:audit:check`, which fails on two npm advisories published
      that day against `docs-site/` (GHSA-42h4-gpjh-8xhf in `domutils`
      and GHSA-mc5p-3gj7-h877 in `es-toolkit`), untouched by this phase.
      The bare `mise run` passed on the merge of step 1. PP-1060 fixed
      the advisories, and after `main` was merged into the stack the
      bare `mise run` exited 0 end to end on 2026-12-23.

#### Manual Verification

- [x] Open a test file and the inventory file. Each reads on its own.
      A test's leaf, name and OSes appear once, and nothing names a run
      per test.
- [x] The measured total is within a few percent of the estimate. If it
      is not, find why before committing.
- [x] The work item names the files and format as committed, and its
      size sentence holds the measured bytes.
- [x] `jj diff --stat -r @-` for step 4 shows no change under
      `tasks/shared/baseline_coverage/` and none to the choices file.

---

## Testing Strategy

### Unit tests

- Choices v2: the round trip, version refusal, all errors listed, and
  each new cross-check.
- Baseline qualification over records, including unjudged jobs, Intel
  jobs, and 2, 4 and 5 CPUs.
- Window, staleness, workflow and runner-label checks over records and
  workflow text, including matrix-resolved labels and `labels_of`.
- Every window rule's confirmation, and its refusal on a run with no
  ancestry, no listing or no pull request.
- Run accounting, the earliest opening run, the scheduled run and any
  superseded one, the contending runs per attempt and the pull-request
  attribution, over listed runs built in the test.
- The window's start and horizon end, the copied runs' readers, and the
  improvement merges against saved pull requests.
- Runner labels for skipped jobs, bare matrix names and the compound
  `runs-on`, with `os_of` unchanged.
- Each refusal's remedy kind against the checks table.
- Overlaps over spans, at their boundaries.
- Saved-evidence readers and their checks over synthetic files,
  including the error paths.
- The budget over hand-placed reads at hour boundaries, the long-span
  case, and a brute-force property test.
- A leaf's test file name: canonical encoding, its refusals, the
  251-byte boundary, and a deterministic sweep that it reads back, keeps
  its form and never collides when case is ignored.
- Format 2's stored inventory: the round trip through the files, byte
  stability, the digest and leaf checks, version refusals, and the
  derived references' order and runs.
- The format 1 references of the fixture and of the real inventory,
  pinned before Phase 8's format change and read through format 2
  after it.

### Task tests

- The committed fixture regenerates byte for byte, offline, through the
  real read path, after each phase.
- One case per row of the checks table, plus one per saved-evidence
  reader and one per window rule. A check that raises two errors has a
  row for each. Each is built in `tmp_path` with `saved_runs.py` and asserts
  the row's error and remedy kind. The cases are parametrised over the
  table's rows, so a check missing from `verification.py` or
  `regeneration.py` fails a test, even where several checks share an
  error. The exception is `refuse_unaccounted_listed_runs`, whose case
  asserts the validator's refusal and whose check its unit tests drive.

### Manual testing steps

1. Point the task at the real copies root with a deliberately incomplete
   choices file, and read each refusal.
2. Turn the network off and run `--check` against the committed files.
3. After Phase 8, compare PP-1049's report and JSON document over the
   real set before and after the format change, byte for byte.
4. Change one byte of a saved listing in a scratch copy of the root.
   Use `cp -R "$COPIES" "$SCRATCH/tamper" && chmod -R u+w "$SCRATCH/tamper"`,
   then edit, then run the task with `--copies "$SCRATCH/tamper"`. The
   index's evidence digest changes, and `--check` fails. The real
   `$COPIES` is never made writable.

## Performance Considerations

The real copies root holds a few dozen runs, a few hundred saved
evidence files, and about 20,000 identities per OS. The new checks are
linear in runs and reads. The budget check is quadratic in reads, a few
hundred at most. Record building still dominates, and the cheap checks
run before it.

Phase 8 cuts the stored inventory from 23,498,606 bytes to about 5.8 MB.
Reading it hashes every test file once and derives 45,555 references
once, in the validator, linear in tests. That is no slower than parsing
format 1's stored references was. `references()` returns the tuple
derived then, so PP-1049's repeated calls, once per compared lane and
named commit, cost what they cost under format 1.

## Migration Notes

- Choices v1 documents are refused. None is committed outside PP-1051's
  fixture, which Phase 4 migrates.
- The `[inventory]` format digest is unchanged through Phase 7, so
  PP-1049's reading of the JSON is unaffected until then.
- Phase 8 adds inventory format version 2 and its digest, keeping
  version 1's. The loader reads only version 2, and refuses version 1
  with the regenerate remedy. The only format 1 inventories, the real
  one, the fixture's and the model's example, are regenerated in the
  same commit. PP-1049 reads the inventory only through `read_inventory`,
  whose signature is unchanged.

## References

- Work item: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`
- Research: `meta/research/codebase/2026-12-21-PP-1027-recording-the-ci-baseline-inventory.md`
- Review: `meta/reviews/plans/2026-12-21-PP-1027-record-the-ci-baseline-inventory-review-1.md`
- PP-1051 plan (read-only, `workspaces/pp-1051`):
  `meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
- PP-1050 plan: `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- PP-1049 work item (in `workspaces/pp-1049`):
  `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- PP-1049's coverage check, on `main` since PR #327:
  `tasks/shared/baseline_coverage/` (`references.py`, `lane_counts.py`,
  `gate_changes.py`, `named_commits.py` read `inventory.references()`
  and `inventory.lanes`), and its test builder
  `tests/unit/tasks/shared/baseline_coverage/inventories.py`
- The inventory model: `tasks/shared/ci_timing/baseline_inventory.py`
  (`BaselineTest`, `SourcedReference`, `BaselineInventory.references`,
  `read_inventory`, `write_inventory`), and the tests' construction in
  `tasks/shared/baseline_inventory/tests_and_lanes.py` (`baseline_tests`)
- Code: `tasks/measure.py:3929`, `tasks/measure.py:3957-4024`,
  `tasks/shared/ci_timing/qualification.py:100-128`,
  `tasks/shared/ci_timing/reading.py:53-64`,
  `tasks/shared/ci_timing/run_copy.py:402-435`,
  `tasks/shared/ci_timing/api_resources.py:40-141`

## Decision Log

Kept by implement-plan as this plan is implemented. Entries are
append-only. A changed decision is a new entry that supersedes the old
one.

### D1: Extend the recorded choices to format version 2, in PP-1027, after PP-1051 merges

- **Decided in**: plan (coordinator, 2026-12-21)
- **Status**: active
- **Alternatives**: ask PP-1051 to bump the format before it merges;
  loosen PP-1027 to accept free text in `detail` and `evidence`.
- **Why**: the facts PP-1027 requires must be machine-readable so that
  the generator can check them. Those facts are each read's span and
  request count, each overlapping run's attempt, the listing time, and
  an unmerged marker. PP-1051's plan is in flight and is not changed.
- **Cost**: Phases 4–7 wait for PP-1051. The fixture and index are
  regenerated. PP-1027's "adds no code" is amended.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` —
  `CHOICES_FORMAT_VERSION: Final = 2`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnUnreadableDocument::test_the_format_version_admits_only_the_current_one`

### D2: Every `macos-latest` job in a run of the set ran on 3 CPUs, checked by the generator; the Intel class is outside the rule

- **Decided in**: plan (coordinator, 2026-12-21)
- **Status**: active
- **Alternatives**: the tool's judged-jobs-only rule; widening the
  tool's own qualification.
- **Why**: the inventory's spreads must come from one runner size in
  every job. The tool's qualification serves the decision rule, and
  stays as PP-1050 left it. The Intel class is fixed at 4 CPUs, so the
  rule cannot apply to it.
- **Cost**: a run the tool qualifies can be refused from the set and
  must be left out. The work item's definition is reworded.
- **Enforced at**: `tasks/shared/baseline_inventory/baseline_qualification.py` —
  `def baseline_qualification(record: CiRunRecord) -> BaselineQualification:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_qualification.py::TestBaselineQualification::test_an_unjudged_macos_job_off_three_cpus_stops_it_qualifying`

### D3: Use PP-1050's four evidence copies as provisional copies, digests fixed now

- **Decided in**: plan (coordinator, 2026-12-21)
- **Status**: active
- **Alternatives**: wait for the release approvals to resolve and fetch
  again.
- **Why**: nobody may approve or reject releases, and the copies
  already qualify offline. PP-1050's `SHA256SUMS`, digest
  `sha256:ddf30127ccb0fec93a89487ff2e2381ac4313ec2c47a8c1f0b7258c62c300a45`,
  fixes every file of the four copies as of this plan. They are copied,
  never modified, and no online re-read of those runs may replace them.
- **Cost**: their jobs awaiting approval appear as not run with
  `AWAITED_APPROVAL`. Regeneration needs these exact copies, not a later
  fetch.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `readonly EVIDENCE_SUMS_DIGEST=ddf30127ccb0fec93a89487ff2e2381ac4313ec2c47a8c1f0b7258c62c300a45`
- **Pinned by**: the Phase 2 rehearsal's "gather_evidence with a changed
  SHA256SUMS digest refuses and leaves no copies root"

### D4: One read-only copies root outside the workspace

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fetch into, and generate from, the workspace's
  `.accelerator-measure/ci/`.
- **Why**: the default root is the one `measure:ci-run` writes to and
  refetches provisional copies into. A separate read-only root cannot be
  replaced by an accidental online read, and it survives the workspace.
- **Cost**: each fetch is followed by a copy and a `chmod`, which the
  operator script does.

### D5: Save every GitHub answer the inventory relies on, verbatim, beside the copies

- **Decided in**: plan
- **Status**: active
- **Alternatives**: record listing facts by hand in the choices.
- **Why**: the following can then be checked offline and regenerated
  byte for byte, like the runs: completeness, the choice of scheduled
  run, the pull-request evidence, the experiment spans and the read log.
- **Cost**: PP-1029 must preserve these files with the copies.

### D6: List runs through an operator script the generator checks, not a listing task

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a `measure:ci-runs` task that lists and saves runs.
- **Why**: the listing is run once. A saved `gh api --paginate --slurp`
  output, plus offline checks over it, gives the same assurance with
  less code.
- **Cost**: the operator runs the script, which lives outside the
  repository and so is not under test. The generator's checks over its
  outputs are.

### D7: Derive overlaps from experiment-run spans

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep PP-1051's hand-recorded `overlaps`.
- **Why**: if the generator can compute an overlap from two spans, the
  overlap should not also be recorded, where it could contradict them.
- **Cost**: each contending run's jobs page is read once.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/overlaps.py` — `def overlapping(`
  - `tasks/shared/baseline_inventory/saved_evidence.py` —
    `def read_saved_evidence(root: Path, choices: RecordedChoices) -> SavedEvidence:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_overlaps.py::TestOverlapping`

### D8: Record PP-1050's four fetches from the evidence copies

- **Decided in**: plan
- **Status**: active
- **Alternatives**: omit them, as reads made for another item.
- **Why**: PP-1027's criterion needs a `measure:ci-run` fetch naming
  every run whose digest the index records, and PP-1050 printed no times
  or counts. Each read is recorded as follows:
  - `counted_by` is `copy-manifest`;
  - `requests_made` is its copy's saved responses (29, 32, 32, 32) plus
    2 for PP-1050's status check and attempt lookup;
  - it ends at its evidence copy's modification time (`09:41:04`,
    `09:41:44`, `09:42:22`, `09:43:02` UTC, 2026-12-21);
  - it starts at the previous copy's modification time, and the first
    starts at `09:30:00`.

  The spans are wide, and the budget check counts each read in full in
  every hour it meets, so the bounds are conservative.
- **Cost**: these four reads are bounds, not measurements, and say so in
  `detail`. They are the only `api_reads` entries not in the read log.
  The generator accepts a `copy-manifest` read only for a copy with no
  logged fetch, at most once per copy, and only when its count is the
  copy's listed files plus 2.
- **Enforced at**: `tasks/shared/baseline_inventory/read_log_audit.py` —
  `_LOOKUPS_BEYOND_THE_COPY = 2`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_read_log_audit.py::TestTheCopyManifestReads::test_a_count_other_than_the_saved_responses_and_two_is_refused`

### D9: Every left-out run records why, and a run left out as `does-not-qualify` must not qualify

- **Decided in**: plan (amended in review 3; extended by D23)
- **Status**: active
- **Alternatives**: a free-text `window_rule`; a null rule meaning "does
  not qualify".
- **Why**: the operator does not choose among qualifying runs.
  `LeftOutReason` names every reason as a member: the five window rules
  and `does-not-qualify`. The generator refuses a qualifying run left
  out as `does-not-qualify`, and confirms every window rule. A null
  would have carried that meaning silently.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` —
  `def is_window_rule(self) -> bool:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestTheReasonsARunIsLeftOut::test_exactly_the_five_window_rules_are_window_rules`

### D10: An unmerged ancestry marker has a standing, not a placeholder commit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave PP-1033's marker out while it is unmerged.
- **Why**: each `main` run must say whether it contains PP-1033's
  merge. An unmerged standing, with when it was checked, says "no" for
  every run and cannot be recorded as "yes". The discriminator is named
  `standing`, as in the codebase's other present-or-absent readings.
- **Cost**: none.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/choices.py` — `class NotMerged(RecordModel):`
  - `tasks/shared/baseline_inventory/ancestry.py` —
    `if not isinstance(marker.merge, Merged):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnIncompleteDocument::test_an_unmerged_marker_recorded_as_contained_is_refused`
  - `tests/unit/tasks/shared/baseline_inventory/test_ancestry.py::test_an_unmerged_marker_is_never_asked_of_the_repository`

### D11: The scheduled run is the work item's "latest before the baseline `main` run", whatever its outcome

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the latest whose job completed, as PP-1049 would
  prefer.
- **Why**: the work item's rule is "latest". A run that did not complete
  carries not-run markers, which PP-1049 treats as not expected to run.
  The daily run normally completes.
- **Cost**: in the rare cancelled case, the scheduled checks are listed
  as not run.

### D12: Leave the `measure:ci-run --record` help text as a follow-up

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fix it here.
- **Why**: the text says the record goes to "whichever root the copy was
  read from", while the code writes under the default root. It is
  PP-1020's tool and unrelated to the inventory, and this item's change
  set is already wider than its work item first allowed. Phases 2 and 3
  always pass `--record` explicitly when reading another root.
- **Cost**: the misleading text stays until a follow-up fixes it.

### D13: Derive the patterns and experiment spans; keep the cut-off and listing time as attested values

- **Decided in**: plan (review 1)
- **Status**: active
- **Alternatives**: record every derivable fact and cross-check it;
  derive every derivable fact.
- **Why**: D7's reasoning applies to the pull-request patterns, which
  come from `children_checked.improvements`, and to the experiment
  spans, which come from the saved jobs pages. Both are derived and
  shown in the index. The cut-off and the listing time are different.
  They are the two times the work item asks the index to record as the
  operator's own, and PP-1051's v1 already holds `cut_off`. They stay
  recorded, and the generator refuses any mismatch, printing the derived
  value. That gives a double entry over the facts the index shows most
  prominently. The cut-off is derived from the set's attempt times. The
  listing time is derived per listing file, as the end of that file's
  read in the log, so refreshed slices each carry their own time.
  Staleness is checked for each file, and `listing.taken_at` must equal
  the latest of those times.
- **Cost**: two cross-checks remain.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/pull_requests.py` — `def improvement_patterns(`
  - `tasks/shared/baseline_inventory/listing_completeness.py` —
    `def refuse_misrecorded_listing_time(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_listing_completeness.py::TestTheListingTime::test_a_listing_time_a_second_early_is_refused_printing_the_derived`

### D14: Expose the tool's macOS CPU predicate rather than copy it

- **Decided in**: plan (review 1)
- **Status**: active
- **Alternatives**: reimplement the predicate in the inventory path, and
  leave `tasks/shared/ci_timing/` byte-identical.
- **Why**: one predicate, applied to judged jobs by the tool and to
  every job by the inventory, cannot drift. Renaming `_cpu_reason` to
  `macos_cpu_reason` changes no behaviour, and the tool's judged-jobs
  rule (D2) is untouched. `--filter ci_timing` shows that.
- **Cost**: one file under `tasks/shared/ci_timing/` changes, by a
  rename. PP-1051's off-3-CPU sections in `figures.py` keep their own
  grouping by OS and CPU count: they show the counts, and
  `BaselineQualification` alone decides whether a run qualifies.
- **Enforced at**: `tasks/shared/ci_timing/qualification.py` —
  `def macos_cpu_reason(job: JobRecord) -> NonQualifyingReason | None:`
- **Pinned by**:
  `tests/unit/tasks/shared/ci_timing/test_qualification.py::TestTheMacosCpuReason::test_it_judges_any_job_it_is_given`

### D15: Every operator step runs through one fail-closed bash script

- **Decided in**: plan (review 1)
- **Status**: active
- **Alternatives**: copy-pasted snippets in the operator's shell.
- **Why**: the operator's interactive shell is zsh, where `status` is
  read-only and pasted snippets run on after a failure. The script runs
  under `set -euo pipefail` and `noclobber`. It refuses evidence runs and
  existing targets, and checks the hourly budget before each read. Any
  slip therefore stops before it can touch a saved copy, rather than
  leading to an ad hoc `chmod` over the evidence.
- **Cost**: the script lives outside the repository and is not under
  test. The generator's checks over what it saved are.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `set -o noclobber`
- **Pinned by**: the Phase 2 rehearsal, 120 checks

### D16: The read log lives in the copies root, in `ApiRead` form

- **Decided in**: plan (review 1)
- **Status**: active
- **Alternatives**: a log beside the root, transcribed by hand.
- **Why**: the log is the only record of the reads' times and counts. In
  the root, it is sealed, archived and preserved by PP-1029. Because it
  is already in `ApiRead` form, transcription is a `jq -s`, and
  `UnrecordedApiReadError` refuses any difference.
- **Cost**: the root holds one file that is appended to until it is
  sealed.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `export READ_LOG=$COPIES/reads/api-reads.jsonl`
- **Pinned by**: the Phase 2 rehearsal's "every read-log line has a
  count and its source"

### D17: A listing is saved in dated slices, whose scope and dates are read from the log

- **Decided in**: plan (review 2)
- **Status**: active
- **Alternatives**: one listing per scope; recording each slice's scope
  and dates in the choices.
- **Why**: GitHub returns at most 1,000 runs for a listing filtered by
  `created`, so one listing per scope could never pass the `total_count`
  check once the window grows. The slice's request in the log already
  holds its API path, so its scope and dates are derived from it rather
  than recorded a second time, and the generator checks that each
  scope's slices cover the dates it needs.
- **Cost**: the operator saves several slices, and a slice over the cap
  is split and saved again under new names. The script refuses a name
  that already has a succeeded read, so each file has exactly one read
  that gives its dates.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/saved_evidence.py` — `class ListingRequest:`
  - `tasks/shared/baseline_inventory/listing_completeness.py` —
    `def refuse_uncovered_listing_ranges(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_listing_completeness.py::TestUncoveredListingRanges::test_a_scope_with_a_days_gap_is_refused_naming_the_day`

### D18: Each refusal carries its remedy kind as a class attribute

- **Decided in**: plan (review 2)
- **Status**: active
- **Alternatives**: the remedy kind only in the message's prose.
- **Why**: the kind decides what the operator does next. As a
  `RemedyKind` member it is tested against the checks table, and a check
  whose cause could be fixed two ways is split into two refusals with
  one kind each. The exception's `__str__` alone renders it, and
  `__init_subclass__` refuses a refusal without its own kind.
- **Cost**: PP-1051's refusals gain the base class
  `BaselineInventoryRefusedError` and a kind.
- **Enforced at**: `tasks/shared/baseline_inventory/errors.py` —
  `def __init_subclass__(cls, **kwargs: object) -> None:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_errors.py`

### D19: Every window rule is confirmed in one module, in Phase 6

- **Decided in**: plan (review 2)
- **Status**: active
- **Alternatives**: confirm the rules that need only records in Phase 5,
  and the rest in Phase 6.
- **Why**: the five rules need three sources: the records for the
  attempt time, the listing for the head branch, and the saved pull
  requests.
  One function over all three gives each fact one source and one place
  to look. A rule on a run without the evidence it needs is refused,
  never passed.
- **Cost**: until Phase 6 merges, a recorded window rule is not
  confirmed. No inventory is recorded before Phase 7.
- **Enforced at**: `tasks/shared/baseline_inventory/window_rules.py` —
  `def refuse_unconfirmed_window_rules(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_window_rules.py::test_each_rule_its_evidence_contradicts_is_refused`

### D20: Experiment, probe and harness runs are named contending runs

- **Decided in**: plan (review 3)
- **Status**: active
- **Alternatives**: `ExperimentRun`, as PP-1051's `OverlapKind` became.
- **Why**: the three kinds share one reason to be recorded: they ran
  beside the set and contended for runners and the API. `ExperimentRun`
  already names the harness's own runs in `tasks/ci_experiment/`.
- **Cost**: the evidence directory is `contending-runs/`, and the
  choices field is `contending_runs`.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/choices.py` — `class ContendingRun(RecordModel):`
  - `tasks/shared/baseline_inventory/saved_evidence.py` —
    `def contending_jobs_path(run: AttemptId) -> PurePosixPath:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_saved_evidence.py::test_a_contending_runs_jobs_page_has_its_own_path_and_request`

### D21: Only push runs on `main` can be an earlier opening run

- **Decided in**: plan (review 3)
- **Status**: active
- **Alternatives**: ask about every listed `main.yml` run; require a
  recorded ancestry for each pull-request run before the opening run.
- **Why**: the marker's own merge creates a push run on `main` at
  `merged_at`. A pull-request run can contain the marker only after its
  branch takes in that merge, so it is never earlier. Push-run commits
  are on `main`, so fetching `main` answers every question the check
  asks, and a fresh clone gives the same answer. Pull-request head
  commits may be absent from any checkout (PP-1051's "Trust a recorded
  ancestry when either commit is absent").
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/window.py` —
  `def refuse_earlier_opening_runs(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_window.py::TestEarlierOpeningRuns::test_a_pull_request_run_is_never_asked_about`

### D22: A rate-limit count is not capped; the token is the script's alone while it reads

- **Decided in**: plan (review 3)
- **Status**: active
- **Alternatives**: cap a fallback count at the read's expected cost.
- **Why**: a cap could under-count, which would let the budget check
  pass a real breach. With nothing else on the token, the rate-limit
  difference is the read's own count within an hour, and a failed
  `measure:ci-run` still reports its own count.
- **Cost**: the operator keeps other `gh` sessions, agents and harness
  runs off the token during reads. A fallback that still pushes an hour
  past 1,000 is a `stop`.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `echo "$((used_after > expected ? used_after : expected))"`
- **Pinned by**: the Phase 2 rehearsal's three "counted by rate-limit"
  checks

### D23: A scheduled run fetched before a later one was found is left out as `superseded-scheduled-run`

- **Decided in**: plan (review 4)
- **Status**: active
- **Alternatives**: start a new baseline directory; let the list rule
  pass over any run of another workflow.
- **Why**: the log is never edited, so the first scheduled run's fetch
  stays and must name a run in some list. A reason of its own, confirmed
  against the `runtime-pin-guard-runs` slices and held to
  `runtime-pin-guard.yml`, gives it one valid place without loosening
  the workflow check for `Main` runs. A failed fetch saved no copy, so
  the list rule applies only to succeeded reads.
- **Cost**: one more `LeftOutReason`, which is not a window rule. This
  extends D9: `LeftOutReason` holds the five window rules,
  `does-not-qualify` and `superseded-scheduled-run`.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` —
  `def _refuse_fetches_of_runs_in_no_list(self) -> None:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnIncompleteDocument::test_a_failed_fetch_of_a_run_in_no_list_is_accepted`

### D24: The first improvement merge and the improvement markers are checked against saved pull requests

- **Decided in**: plan (review 4)
- **Status**: active
- **Alternatives**: keep them as attested values only.
- **Why**: `first_improvement_merge` bounds the set, and PP-1033's
  standing is reported for every `main` run. Phase 3 already saves the
  pull requests that show both, so D5 and D13's reasoning applies: the
  generator refuses a value its saved evidence contradicts, printing the
  derived one. An improvement records its pull-request number to tie it
  to its saved file.
- **Cost**: two more checks, and `Improvement` gains `pull_request`.
  A pull request saved before the cut-off is refused as stale. Its
  request can never be read again in the same root, so the remedy is a
  new baseline directory; Phase 3's step order makes that rare.
- **Enforced at**: `tasks/shared/baseline_inventory/improvement_merges.py` —
  `def refuse_misrecorded_improvement_merges(`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_improvement_merges.py::TestTheFirstImprovementMerge::test_a_misrecorded_merge_is_refused_printing_the_derived_one`

### D25: `labels_of` resolves runner labels beside `os_of`, which is unchanged

- **Decided in**: plan (review 4)
- **Status**: active
- **Alternatives**: route `os_of` through `labels_of`.
- **Why**: PP-1051 tests and relies on `os_of` refusing the compound
  `runs-on` and a matrix with no `os` with `UnreadableRunnerOsError`.
  Routing it through `labels_of` would change those results and let a
  `stop` refusal arise inside assembly. Keeping them apart changes
  nothing PP-1051 shipped.
- **Cost**: two methods read a job's `runs-on`: `os_of` through
  `_labels`, unchanged, and `labels_of` through its own resolver. Both
  find the instance through `_combination_of`. `_labels` is never
  changed for `labels_of`'s sake.
- **Enforced at**: `tasks/shared/baseline_inventory/workflow_jobs.py` —
  `def labels_of(self, instance: str) -> tuple[str, ...]:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_workflow_jobs.py::test_an_os_is_read_as_before_from_a_runs_on_with_no_labels`

### D26: Records-only checks run before PP-1051's run derivation

- **Decided in**: plan (review 5)
- **Status**: active
- **Alternatives**: leave the workflow check in the runs stage and the
  pipeline guard in assembly.
- **Why**: `derive_runs` asks each set run's pipeline, which raises a
  bare `ValueError` for a scheduled or dispatched run. Running
  `refuse_foreign_workflow_runs` and the pipeline guard over the records
  first turns that into a refusal with a kind.
- **Cost**: the records stage holds two checks, and PP-1051's guard
  moves out of `assembly.py`.
- **Enforced at**: `tasks/shared/baseline_inventory/copied_runs.py` —
  `refuse_foreign_workflow_runs(choices, records)`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheWindowAndQualificationRefusals::test_each_broken_fact_is_refused_with_its_remedy_kind`

### D27: Carry the `macos-latest` rule into every PP-1027 passage that restated the old one

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: amend only the two passages Phase 1 names, leaving
  the acceptance criterion's "5-CPU macOS job", the "macOS 5-CPU
  section" pointer, the timing risk and the assumption as they were.
- **Why**: Phase 1's manual check asks that the text read consistently.
  A criterion still naming only 5-CPU runs would contradict the reworded
  requirement, which leaves out a `macos-latest` job on any count but 3.
  The section is named as PP-1051's plan names it, "the macOS sections
  off 3 CPUs", since a run on 4 CPUs falls there too. The Dependencies
  note that PP-1029 did not yet name the baseline runs became untrue once
  PP-1029 was amended, so it now says PP-1029 does.
- **Cost**: PP-1051's work item still says "macOS 5-CPU section", so the
  two items name that section differently until PP-1051's text is next
  touched.
- **Enforced at**:
  - `meta/work/PP-1027-record-the-ci-baseline-inventory.md` — `its macOS sections off 3 CPUs.`
  - `meta/work/PP-1027-record-the-ci-baseline-inventory.md` — `` a `macos-latest` job on other than 3 CPUs is listed as left out. ``
  - `meta/work/PP-1027-record-the-ci-baseline-inventory.md` — `PP-1029's requirements now say so.`
- **Pinned by**: Phase 1's manual check that the PP-1027 text reads
  consistently

### D28: Tie each listing slice's name to its scope

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave slice names free, as the plan's script did.
- **Why**: `is_listed_run` finds the runs `fetch_run` may read by the
  `main-runs-` and `runtime-pin-guard-runs-` globs. A `main.yml` slice
  saved under another prefix would hide its runs from `fetch_run`, and
  an `all` slice under one of those prefixes would let `fetch_run` read
  a run of any workflow. Accepted from review pass 6.
- **Cost**: a slice's name must start with its scope's prefix.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `[[ $name == "$prefix"-* ]] || refuse`
- **Pinned by**: the Phase 2 rehearsal's "save_listing with a slice name
  of another scope's prefix is refused"

### D29: Log an interrupted read before stopping

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let `INT` or `TERM` end the script mid-read, as the
  plan's script did.
- **Why**: a read the log does not hold breaks the budget and the
  generator's one-read-per-file rule, and cannot be repeated once it has
  succeeded. Trapping the signals around the read lets the read finish
  being logged, then refuses before its save, naming
  `copy_saved_answer` and `copy_fetched_run`. Accepted from review
  pass 6.
- **Cost**: an interrupt waits for the running command to end before the
  script stops.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `trap 'interrupted=yes' INT TERM`
- **Pinned by**: the Phase 2 rehearsal's "a read interrupted by TERM is
  still logged, then refused before its save"

### D30: `seal` checks the archive directory before it seals anything

- **Decided in**: implementation
- **Status**: superseded by D37
- **Alternatives**: make the archive directory after sealing, as the
  plan's script did.
- **Why**: once the root and `SHA256SUMS` are read-only, a `seal` that
  then fails on its archive cannot be re-run without `reopen`. Accepted
  from review pass 6.
- **Cost**: none.
- **Enforced at**: nothing; D37 removed the archive from `seal`
- **Pinned by**: nothing; D37 removed the rehearsal's archive checks

### D31: Rehearse the script under macOS's bash 3.2, with stubs that cannot reach GitHub, and keep the rehearsal

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: rehearse by hand under the `bash` on `PATH`; discard
  the rehearsal once it passes.
- **Why**: the script must stay safe under bash 3.2, so it is rehearsed
  there as well as under the `bash` on `PATH`. The rehearsal refuses to
  start unless `gh` and `mise` resolve to its stubs, and sets `GH_TOKEN`
  and `GH_HOST` to values that cannot reach GitHub, so no rehearsal can
  spend a request. It is kept beside the script, so a window reset, or
  any change to the script, can be rehearsed again.
- **Cost**: the rehearsal lives outside the repository and is archived
  with the baseline directory.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/scratch/rehearsal/rehearse.sh` (outside the repository) —
  `[[ $(command -v gh) == "$HERE/bin/gh" ]]`
- **Pinned by**: its own 118 checks

### D32: The script avoids `A && B || C`, so ShellCheck passes with no notes

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the plan's chains and accept ShellCheck's
  SC2015 notes.
- **Why**: a chain whose middle command fails runs its `||` branch for
  the wrong reason. `is_attempt` names the run-and-attempt test, and
  the outcome is set by an `if`.
- **Cost**: none.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `is_attempt() { is_id "$1" && is_id "$2"; }`
- **Pinned by**: ShellCheck 0.11.0 over the script

### D33: List and fetch the whole window before choosing the cut-off

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: wait to choose the cut-off by watching runs in the
  browser, as step 1 says, before any read.
- **Why**: whether a `main` attempt qualifies is known only from its
  copy. Every attempt from the window's start had settled, and every one
  must be fetched whatever the cut-off is, so listing first and fetching
  all of them showed whether step 1 could be met. It could not.
- **Cost**: the `main-runs-4` and `all-runs-4` slices end on 2026-12-22.
  A cut-off after them needs new slices, which the listing check
  then reads in place of these.

### D34: Take each pull-request run's number from its merge commit on `main`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: an ad hoc search of pull requests by branch, which
  the script cannot log.
- **Why**: GitHub empties a run's `pull_requests` once its pull request
  has merged, so only `PP-1048`'s open #315 has a number in the
  listing. The numbers #316 to #322 come from the `Merge pull request #n
  from <branch>` commits on `main`. Each saved `pull.json` has the
  run's branch as `head.ref`, and its saved commits hold the head of
  every run on that branch, except four early heads of #319 that were
  force-pushed away.
- **Cost**: Phase 6's `refuse_unattributed_pull_request_runs`, as
  planned, wants the number from the listing. It would refuse 7 of the
  8 pull requests, so Phase 4's reconciliation must attribute a run by
  its saved pull request's `head.ref`, and supersede this rule.

### D35: Save no pull request of [1]

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: save every PP-1039 pull request, as "every
  improvement that has a pull request" could be read.
- **Why**: [1] merged through five pull requests, all before the
  window, and no check reads them: the first improvement merge excludes
  [1] and [2]. No other improvement has a pull request, and PP-1033 has
  none, so step 2 saved nothing.
- **Cost**: none.

### D36: Read while the E1 experiment shared the token

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: wait for E1 to finish, as D22 asks.
- **Why**: every count came from the tool or the page count, so no
  count depended on the rate limit. The core rate limit read 14 used
  before and after every listing, so it did not track these reads, and
  a fallback count would have been unreliable.
- **Cost**: a later read whose count falls back to the rate limit, while
  another reader shares the token, may count that reader's requests too.

### D37: `seal` takes no archive; Time Machine holds the second copy

- **Decided in**: implementation (user decision, 2026-12-22)
- **Status**: active
- **Supersedes**: D30
- **Alternatives**: keep `seal`'s archive to a directory on another
  disk, as the plan chose.
- **Why**: the operator has no second disk. Time Machine already backs
  up the copies root: `tmutil isexcluded` shows both
  `~/.local/share/accelerator/pp-1014-baseline` and
  `~/.local/share/accelerator/ci-copies` as `[Included]`, and the
  latest backup, `2026-12-22-004356`, is on the external Time Machine
  disk; the operator also backs up to a UNAS share. Long-term
  preservation is PP-1029's. No check of the inventory changes.
- **Cost**: the second copy is only as recent as the latest backup, and
  no dated snapshot is taken at the moment of each `seal`.
- **Enforced at**: `~/.local/share/accelerator/pp-1014-baseline/pp-1014-baseline.sh` (outside the repository) —
  `[[ -z $(find "$COPIES" -perm -u+w -print) ]] || refuse "$COPIES is not read-only"`
- **Pinned by**: the Phase 2 rehearsal's "seal succeeds" and "a second
  seal succeeds"

### D38: Phase 4 reconciled with PP-1051 as merged, after PR #326's review response

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: code Phase 4 to the API this plan was written
  against.
- **Why**: PR #326's review response changed PP-1051's public API
  after this plan was written. Each change was checked against the
  seams Phases 4–6 name:
  - `CommitSha` now lives in `tasks/shared/ci_timing/baseline_inventory.py`,
    so `choices.py` imports it from there, and `Merged.commit`, like
    every inventory commit, is a full SHA.
  - `run_and_attempt(AttemptId)` gives the attempt of each named run and
    each contending run's evidence path.
  - `CopySource.remedy(run)` and `filled_by_ci_run` stay the copy's
    remedy: `UnreadableNamedRunError` carries the `ci_timing` refusal's
    message, so a run missing from the default root still names
    `mise run measure:ci-run <run>`, and one missing from a preserved
    root names the root to preserve again.
  - `check_inventory_files(files, sources, directory)` and
    `counted_refusals()` are unchanged; the task prints `str(error)`,
    which now ends with the remedy kind.
  - `NotRun.venue`, the removed `jobs_not_run.Venue`, the refusal of one
    test in several entries and `SetLeftOut` touch no seam of Phases
    4–6. `off_three_cpu_sections` already lists every `macos-latest` job
    off 3 CPUs in any run, so the fixture's run 105/1 stays the one off
    3 CPUs, and Phase 5's rule reads the same jobs.
  - PP-1051's refusal of a run named twice is kept beside the new
    cross-checks.
  - Format 1 has merged, so the index's format change adds version 2
    and its digest over the probe; version 1's digest is never
    re-pinned. The inventory's schema is unchanged, so `[inventory]`
    keeps version 1 alone. The choices format is a `Literal` version in
    the model, so choices version 2 needs no digest.
- **Cost**: none beyond the changes listed.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/index_document.py` —
    `INDEX_FORMAT_VERSION: Final = 2`
  - `tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml` —
    `2 = "sha256:1a7346aff38f3207d6b73eee76f125db3f9e1e490fd2d0c997a56297c92d70ae"`
  - `tasks/shared/baseline_inventory/copied_runs.py` —
    `def _read_as_named_run(run: AttemptId) -> Iterator[None]:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_every_merged_format_keeps_its_digest`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_a_run_missing_from_the_default_root_is_fetched_with_ci_run`

### D39: Create `verification.py` with its first check, not as empty stages

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add `refuse_unvouched_inputs` and
  `refuse_unvouched_runs` now, holding no check, as Phase 4 planned.
- **Why**: an empty stage is production code no failing test demands.
  Phase 5 adds the module with its first check and wires both stages
  into `inventory_files` where the checks section orders them: after
  `read_saved_evidence`, and after `BaselineWindow.of`. Likewise
  `read_saved_evidence` reads each recorded contending run's page by its
  path and scans no directory, so the root's naming rule (a directory
  named by a run id is a run copy) arrives with Phase 6's listings, the
  first evidence that needs it.
- **Cost**: Phase 5 touches `regeneration.py` to wire the stages.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/regeneration.py` —
    `evidence = read_saved_evidence(sources.copies.root, choices)`
  - `tasks/shared/baseline_inventory/verification.py` —
    `def refuse_unvouched_runs(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRefusalsBeforeAnyRecordIsBuilt::test_saved_evidence_is_read_before_any_run_copy`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheWindowAndQualificationRefusals::test_checks_of_the_choices_run_before_any_record_is_built`

### D40: Attribute a pull-request run by its listing's number only when the listing gives one

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the checks table's rule as written, which wants every
  number from the listing.
- **Why**: D34 found that GitHub empties a merged pull request's
  `pull_requests` in a run listing, so the rule as written would refuse 7
  of the real 8 pull requests. Phase 6's own test list already ties a run
  with an empty listed `pull_requests` by its saved head branch alone;
  the checks table now says the same.
- **Cost**: for those runs the number rests on the saved pull request's
  `head.ref`, not on a second source.
- **Enforced at**: `tasks/shared/baseline_inventory/pull_requests.py` —
  `and recorded.pull_request not in listed.pull_requests`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_pull_requests.py::TestUnattributedPullRequestRuns::test_a_run_listed_with_no_numbers_is_tied_by_its_branch`

### D41: Every pydantic error in the choices is listed on its own line

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one line joined by commas, as PP-1051 wrote it.
- **Why**: a v2 document has many more fields, so one refusal can name
  many problems; one per line, each with its location, keeps each
  readable. The remedy still ends the message, after `; `.
- **Cost**: the message spans several lines.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` —
  `f"{source} is not readable recorded choices:\n{problems}\n"`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAnUnreadableDocument::test_every_unreadable_field_is_named_at_once_one_per_line`

### D42: An unfinished contending run, and a set with no completed job, still have a span

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse such a run or set.
- **Why**: a provisional copy holds jobs awaiting approval, which have no
  `completed_at`. A contending run with an unfinished job spans to the
  horizon end, and never ends before it starts, so it is never missed.
  If no job of the set has completed, the horizon ends at the set's
  latest attempt time.
- **Cost**: an unfinished contending run that started after every set
  job completed spans only its own start.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/overlaps.py` —
    `started_at=started_at, ended_at=max(started_at, horizon_end)`
  - `tasks/shared/baseline_inventory/copied_runs.py` —
    `return max(completions or attempts)`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_overlaps.py::TestAContendingRunsSpan::test_an_unfinished_run_spans_to_the_horizon_end`
  - `tests/unit/tasks/shared/baseline_inventory/test_window.py::test_a_job_awaiting_approval_is_passed_over_for_the_horizon`

### D43: The fixture's window opens with its re-run baseline, 101/2

- **Decided in**: implementation
- **Status**: superseded by D44
- **Alternatives**: open with 103/1, the earliest attempt 1 of a `main`
  run in the set; change the fixture's runs.
- **Why**: the window opens with the earliest push run on `main` that
  contains the marker (D21). Run 101 was created first, and its listed
  attempt is 101/2, so 103/1 would be an earlier opening run that
  Phase 6 refuses. Changing the runs would rewrite the committed copies.
  The fixture's contract fix is PP-1045's commit, so the opening marker
  is its latest contract fix, as Phase 5 requires, and its cut-off is
  107/1's attempt time.
- **Cost**: the window starts at 101/2's attempt time, 12:00, after set
  runs 102/1 and 103/1 started. No Phase 4 rule reads a set run's start
  against the window. Phase 5 must decide whether a set run before the
  opening run's attempt time is refused, and if so change the fixture's
  runs, or start the window at the opening run's creation.
- **Enforced at**: `tests/unit/tasks/fixtures/baseline-inventory/choices.json` —
  `"window_opening": {"opening_run": "101/2", "opening_marker": "PP-1045"},`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_the_fixture_regenerates_byte_for_byte`

### D44: A set run that started before the opening attempt is outside the window

- **Decided in**: implementation (coordinator, 2026-12-22, on D43's open
  question)
- **Status**: active
- **Supersedes**: D43
- **Alternatives**:
  - accept set runs that started before the opening attempt, as D43
    left the fixture;
  - start the window at the opening run's creation;
  - keep 101 as the re-run baseline and open with it, which cannot work:
    the baseline is the set's latest passing `main` attempt, so no
    earlier passing `main` run could stay in the set.
- **Why**: the window opens at the opening attempt's time, and nothing in
  the set may precede it. `refuse_runs_outside_the_window` refuses such a
  run with `RunOutsideWindowError`. The fixture's `main` runs 101 and 103
  swap roles: older `main` run 101/1, created 09:00, is the earliest
  attempt of the set and opens the window, and is still the earliest
  push run on `main` containing PP-1045, so Phase 6's earlier-opening-run
  check holds. Run 103 was retried, and 103/2, at 12:00, is the baseline.
  The copies and expected files were regenerated. The index's format is
  unchanged, because its digest is taken over the assembly tests' probe,
  not the fixture: no version or digest changed.
- **Cost**: the fixture's run ids and the index rows that name them
  changed.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/window.py` —
    `if started < window.start:`
  - `tests/unit/tasks/fixtures/baseline-inventory/choices.json` —
    `"window_opening": {"opening_run": "101/1", "opening_marker": "PP-1045"},`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_window.py::TestRunsOutsideTheWindow::test_a_set_run_started_before_the_opening_run_is_refused`
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_the_fixture_regenerates_byte_for_byte`

### D45: The opening marker is judged against the latest contract fix by its commit

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: compare the opening marker's name with the name of
  the latest fix's marker.
- **Why**: a contract fix names a commit, not a marker. The latest fix
  is the one whose merged marker merged last. Two markers can name the
  same merge commit, and either then opens the window.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/window.py` —
  `if merged[opening].commit != fix_merge.commit:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_window.py::TestASupersededOpeningMarker::test_a_marker_older_than_the_latest_contract_fix_is_refused`

### D46: Index format 2 is re-pinned in place, not bumped to 3

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: `INDEX_FORMAT_VERSION` 3 with its own digest, as
  Phase 6 planned.
- **Why**: index format 2 has not merged; it exists only on this
  branch. A version is pinned so that a merged index keeps its meaning,
  and no merged index was ever rendered as version 2, so a third version
  would name a format no one could hold. Version 1's digest, which has
  merged, is unchanged (D38).
- **Cost**: anyone who rendered an index from an unmerged commit of this
  branch holds a version 2 that no longer matches the pinned digest.
- **Enforced at**:
  - `tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml` —
    `2 = "sha256:1a7346aff38f3207d6b73eee76f125db3f9e1e490fd2d0c997a56297c92d70ae"`
  - `tasks/shared/baseline_inventory/index_document.py` —
    `INDEX_FORMAT_VERSION: Final = 2`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_index_format_is_its_probes_digest`

### D47: A pull-request run whose head its saved pull request lost is refused from the set

- **Decided in**: implementation (coordinator, 2026-12-22)
- **Status**: active
- **Alternatives**:
  - check the run's no-improvement evidence on its pull request's
    title, body and branch alone;
  - leave such a run out with a window rule, which none fits: run
    `50705009289/1` started in the window and qualifies;
  - make the new reason a sixth window rule.
- **Why**: PR #319's four early heads (`0d06a4d3`, `45bd9d4e`,
  `a171c694`, `b227b0aa`) were force-pushed away, so its saved commits
  do not hold them. Whether those commits' messages named an
  improvement cannot be checked, and the no-improvement check is not
  weakened. The coordinator decided that such a run is refused from the
  set unless left out, and may be left out as such a run. It is left out
  as `unverifiable-pull-request-head`, a `LeftOutReason` that, like
  `superseded-scheduled-run` (D23), is not a window rule and is
  confirmed by its own check: a run left out so is refused when its
  saved pull request does hold its head. The real root's runs-stage
  check, run on a draft, found exactly those four heads. This extends D9
  and D23.
- **Cost**: four qualifying pull-request attempts leave the set.
  `LeftOutReason` holds eight members.
- **Enforced at**:
  - `tasks/shared/baseline_inventory/pull_requests.py` —
    `def refuse_unverifiable_pull_request_heads(`
  - `tasks/shared/baseline_inventory/choices.py` —
    `UNVERIFIABLE_PULL_REQUEST_HEAD = "unverifiable-pull-request-head"`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_pull_requests.py::TestUnverifiablePullRequestHeads::test_a_set_run_whose_head_its_pull_request_lost_is_refused`
  - `tests/unit/tasks/shared/baseline_inventory/test_pull_requests.py::TestUnverifiablePullRequestHeads::test_a_run_left_out_whose_head_is_held_is_refused`
  - `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestTheReasonsARunIsLeftOut::test_a_run_whose_head_its_pull_request_lost_has_a_reason_of_its_own`

### D48: A pull-request run that no named listing holds is unattributed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: tie such a run by its saved pull request alone.
- **Why**: the run's head branch comes only from the listing (D19), and
  without it nothing ties the run to the pull request recorded for it.
- **Cost**: none; every pull-request run in the window is listed.
- **Enforced at**: `tasks/shared/baseline_inventory/pull_requests.py` —
  `f"run {run}, {place}, is in no listing that listing.files names, "`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_pull_requests.py::test_a_run_no_named_listing_holds_is_unattributed`

### D49: An earlier opening run is a push run on the `main` branch

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ask about every listed push run of `main.yml`,
  whatever its branch.
- **Why**: D21 confines the question to push runs on `main`, whose
  commits fetching `main` supplies. A push run on another branch is not
  a `main` run, cannot open the window, and its commit may be absent.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/window.py` —
  `and run.head_branch == MAIN_BRANCH`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_window.py::TestEarlierOpeningRuns::test_a_push_run_on_another_branch_is_never_asked_about`

### D50: Every required attempt that is copied must be in a list, whatever its record's time

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read each copied attempt between the first and the
  latest, as the plan described, and require a list only when its
  record's time falls in the window.
- **Why**: the model already refuses a succeeded fetch of a run in no
  list, so every copied attempt is in some list; one placed after the
  cut-off is left out as `after-the-cut-off`, which the window rules
  confirm from its record. Reading no record of an attempt no list names
  keeps `CopiedRuns` to the named runs.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/run_accounting.py` —
  `if attempt in evidence.copies and attempt not in choices.accounted_runs:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_run_accounting.py::TestUnaccountedListedRuns::test_a_middle_attempt_left_out_after_the_cut_off_is_accounted`

### D51: The saved evidence scans `contending-runs/` for pages no choice records

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read only the recorded contending runs' pages, as
  Phase 5 did (D39).
- **Why**: `UnrecordedContendingRunError` and `UnloggedEvidenceError`
  need the pages that are saved but not recorded. D39 foresaw that the
  root's naming rule arrives with Phase 6.
- **Cost**: a stray page under `contending-runs/` must be logged and,
  if it meets the horizon, recorded.
- **Enforced at**: `tasks/shared/baseline_inventory/saved_evidence.py` —
  `{*recorded, *_saved_jobs_pages(root)}, key=run_and_attempt`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_saved_evidence.py::TestTheSavedEvidence::test_a_saved_jobs_page_no_choice_records_is_loaded`

### D52: The fixture copies the retried baseline's first attempt and merges PP-1015 after the cut-off

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the fixture's runs as Phase 5 left them.
- **Why**: run 103's first attempt was created in the window, so the
  listing requires it; it is copied, on 5 CPUs, and left out as
  `does-not-qualify`. PP-1015's pull request #260, merged on
  2026-12-15 after the cut-off, gives the first-improvement-merge check
  a saved merge to agree with, and PP-1024 `[16]` gives the pattern
  check a second improvement.
- **Cost**: the index lists one more run off 3 CPUs, and the expected
  files were regenerated.
- **Enforced at**: `tests/unit/tasks/fixtures/baseline-inventory/choices.json` —
  `{"run": "103/1", "reason": "does-not-qualify"},`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_the_fixture_regenerates_byte_for_byte`

### D53: The budget's brute force sweeps whole minutes over reads on whole minutes

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: sweep every second, as the plan said.
- **Why**: over 200 cases of up to 20 reads across 9 hours, a sweep of
  every second takes minutes. When every read starts and ends on a whole
  minute, an hour that meets a set of reads can slide to a whole minute
  and still meet them, so the minute sweep finds the same busiest hour.
- **Cost**: the property is shown for minute-aligned reads; the
  second-level case of the plan is a test of its own.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/test_api_budget.py` —
  `start += timedelta(minutes=1)`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_api_budget.py::test_the_busiest_hour_is_the_busiest_of_every_hour`

### D54: A default-root refusal is tested over an evidence-only root

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the empty root those tests used.
- **Why**: the saved evidence is read before any copy, so an empty root
  is refused for its listings, never for its first run. The tests copy
  the fixture's evidence without its run copies, and drop the
  copy-manifest read, which names a copy the root no longer holds.
- **Cost**: none.
- **Enforced at**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py` —
  `def _evidence_without_copies(root: Path) -> Path:`
- **Pinned by**:
  `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_a_run_missing_from_the_default_root_is_fetched_with_ci_run`

### D55: The merges of PP-1051, PP-1049, PP-1052 and PP-1053 move nothing

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: treat any merge to `main` in the window as an
  improvement merge or a contract fix, and close or reset the window.
- **Why**: none carries an improvement number in the epic. PP-1051 and
  PP-1049 are tooling children the work item names as not improvements.
  PP-1052 fixes the experiment harness's attempt count and PP-1053 a
  docs dependency advisory; neither has a number, and neither changes
  how a job prints its CPU count or a lane names its tests, so neither
  fixes PP-1045's contract. The window still opens with
  `50686327383/1`, and `first_improvement_merge` is null.
- **Cost**: none.
- **Enforced at**: `meta/measurements/PP-1014-baseline-inventory.md` —
  `The window opens with run 50686327383/1, the first to contain PP-1045, at 2026-12-20T22:06:51Z.`
- **Pinned by**: `refuse_misrecorded_improvement_merges` and
  `refuse_superseded_opening_marker` over the committed choices

### D56: A run that does not qualify is left out as `does-not-qualify`, whatever else it breaks

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave a failed run of a pull request that names an
  improvement out as `pull-request-names-an-improvement`.
- **Why**: the work item accepts the tool's reasons or the window rule.
  The tool's reasons are the plainer fact and need no pull-request
  evidence. Only qualifying runs take `pull-request-names-an-improvement`.
  PR #319's four early heads are the exception the coordinator set: all
  four, qualifying or not, are left out as `unverifiable-pull-request-head`.
- **Cost**: the failed runs of #315, #316 and #317 do not show that their
  pull requests name an improvement.
- **Enforced at**:
  - `meta/measurements/PP-1014-baseline-inventory.md` —
    `| 50689280246/1 | does-not-qualify |`
  - `meta/measurements/PP-1014-baseline-inventory.md` —
    `| 50710060563/1 | unverifiable-pull-request-head |`
- **Pinned by**: `refuse_qualifying_runs_left_out` and
  `refuse_unverifiable_pull_request_heads` over the committed choices

### D57: Save every listing slice again under a new name, over the same dates

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: save fresh slices only for the dates that gained
  runs, and keep naming the first pass's older slices.
- **Why**: every slice `listing.files` names must be read after the
  set's latest job completion, 2026-12-22T19:04:50Z, so the first pass's
  slices were all stale. Repeating the first pass's date ranges kept each
  slice under GitHub's 1,000-run cap.
- **Cost**: 23 requests; the first pass's 9 slices stay in the root,
  logged and named by no choice.
- **Enforced at**: `meta/measurements/PP-1014-baseline-inventory.md` —
  `Listings read: all-runs-5, all-runs-6, all-runs-7, all-runs-8, main-runs-5`
- **Pinned by**: `refuse_stale_listings` and
  `refuse_uncovered_listing_ranges` over the committed choices

### D58: An A/A run is a harness run; an E1 run is an experiment run

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: call every `ci-experiment/` run an experiment.
- **Why**: the `aa*` branches check PP-1015's harness against itself,
  while the `e1-*` branches are PP-1043's release-guard experiment.
- **Cost**: none; the kind is shown, not checked.
- **Enforced at**:
  - `meta/measurements/PP-1014-baseline-inventory.md` —
    `| 50765005041/1 | harness | 2026-12-21T08:58:10Z | 2026-12-21T08:58:27Z |`
  - `meta/measurements/PP-1014-baseline-inventory.md` —
    `| 50932548156/1 | experiment | 2026-12-22T00:11:39Z | 2026-12-22T00:59:56Z |`
- **Pinned by**: nothing; a reviewer's reading of the branches

### D59: PP-1033 is judged unmerged from `main`'s history after the cut-off

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read its pull request, which does not exist.
- **Why**: `main`, fetched at 19:27 UTC, holds no commit naming PP-1033,
  and its work item there is `draft` with no pull request. No improvement
  child is `done`. The check came after the cut-off, so `checked_at` is
  2026-12-22T19:28:00Z for both the marker and the children.
- **Cost**: the standing rests on the history and the work items, not a
  saved pull request.
- **Enforced at**: `meta/measurements/PP-1014-baseline-inventory.md` —
  `| PP-1033 | not merged by the cut-off, checked 2026-12-22T19:28:00Z |  |  |`
- **Pinned by**: `refuse_stale_checks` over the committed choices

### D60: Commit the 22 MiB inventory with jj's snapshot limit raised for the command

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: commit with the plan's command as written, which jj
  refuses to snapshot; change the repository's jj configuration.
- **Why**: `PP-1014-baseline-inventory.json` is 23,498,606 bytes, over
  jj's 2 MiB `snapshot.max-new-file-size`. Raising it for the one command
  changes no configuration.
- **Cost**: anyone who snapshots the file anew needs the same flag.
- **Enforced at**: nothing in the repository; the commit command
- **Pinned by**: nothing

### D61: Run PP-1049's check from a temporary workspace at `main`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: merge `main` into this stack first.
- **Why**: `measure:check-coverage` merged in PR #327 after this stack
  last took in `main`. A throwaway jj workspace at `main@origin`, pointed
  at this stack's inventory and the sealed root, ran it offline without
  changing the stack. The workspace was forgotten and removed after.
- **Cost**: the result is shown against `main`'s code of 2026-12-22, not
  this stack's.
- **Enforced at**: nothing in the repository; the check's command
- **Pinned by**: nothing

### D62: Store each baseline test once and derive its per-OS references

- **Decided in**: plan (user, 2026-12-22)
- **Status**: active
- **Alternatives**: keep format 1, whose `tests` section is 93% of a
  23,498,606-byte file; compress the file; drop `references` but keep
  each reference's run.
- **Why**: every `SourcedReference` repeated its test's leaf and
  `ExecutedTest`, and its `run` was always the `source` of its lane,
  which `lanes` records (format 1's validator refused any other run). A
  test's leaf, name, pass label and OSes are therefore stored once, and
  `BaselineInventory.references()` derives each reference from the test,
  each of its OSes and its lane's source, in format 1's order. No fact is
  lost: everything format 1 held is recoverable. The format 1 references
  of the fixture and of the real inventory are pinned before the change
  and must still match after it. PP-1049's report and JSON document must
  stay byte for byte the same.
- **Cost**: `BaselineTest` loses its `references` field. Its builders in
  PP-1051's and PP-1049's tests change, and four invariant tests, which
  guarded the stored copies, go.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `def references(self) -> tuple[SourcedReference, ...]:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_inventory/test_format_1_references.py::test_the_fixtures_references_are_its_format_1_references`
  - `tests/unit/tasks/shared/baseline_inventory/test_format_1_references.py::test_the_committed_inventorys_references_are_its_format_1_references`

### D63: A small inventory file, and one test file per leaf with its digest recorded

- **Decided in**: plan (user, 2026-12-22)
- **Status**: active
- **Alternatives**: one normalised file; one file per `(leaf, os)` lane,
  which would store a test on two OSes twice; files without digests.
- **Why**: the user asked for a small inventory file holding the format
  metadata, the baseline commit and run, the runs, the
  `runtime-pin-guard.yml` run, the lanes, the pipelines, the checks and
  the list of test files with each one's digest, plus one test file per
  leaf. The phase is named "one file per lane". Its files are per leaf,
  as the user's example `tests/<leaf>.json` shows, because a test on
  both OSes is stored once. There is a file for every leaf `lanes`
  lists, so the set of files follows from the lanes. Each file lives
  under `<inventory stem>/tests/`. Each entry records its `leaf`, its
  `file` and its `digest`, so a reader with no Python can find and
  check it, and the inventory file's bytes pin every test file's
  content.
- **Cost**: the inventory is now 26 files, counting the index. Measured
  at 5,756,112 bytes in all against format 1's 23,498,606 (the
  inventory file 91,718 and the 24 test files 5,664,394), it still has
  one file, `test%3Aunit%3Atasks.json` at 2,295,474 bytes, over jj's
  2 MiB `snapshot.max-new-file-size`. So D60's per-command flag is still
  needed when it is snapshotted anew.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `class LeafTestFile(RecordModel):`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheStoredInventory`

### D64: A leaf's file name keeps `[a-z0-9-]` and percent-encodes every other byte

- **Decided in**: plan
- **Status**: active
- **Alternatives**: `escaped_field`, which keeps `:`, `/` and `.`; replace
  `:` with `.` or `__`, which is not reversible for every leaf; a digest
  of the leaf, which a reader cannot read.
- **Why**: the user asked for a name derived from the leaf safely and
  reversibly. Keeping only lower-case letters, digits and hyphens gives
  a pure ASCII name with no `/`, `.` or `..` of its own. No filesystem
  normalises it. It cannot collide on a case-insensitive filesystem,
  because upper-case letters are always escaped and escapes are always
  upper-case hex after a `%`. Reading a name back refuses any
  non-canonical form, through the same `_unescaped` that reference
  fields use. A name over 251 bytes is refused, so the `.tmp` sibling
  the atomic write makes first stays within the 255-byte name limit.
- **Cost**: names read as `test%3Aunit%3Atasks.json`; the inventory
  file's `leaf` beside each name keeps them readable.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `def leaf_file_name(leaf: str) -> str:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestALeafsTestFileName`

### D65: Inventory format version 2; the loader reads only version 2

- **Decided in**: plan (user, 2026-12-22, on the format version; the
  loader's reach decided in planning, as the user preferred)
- **Status**: active
- **Alternatives**: read version 1 as well, converting it on load.
- **Why**: version 1 has merged, so version 2 is added with its own
  digest in `format-digests.toml`, and version 1's digest is never
  edited. That digest is taken over both documents' schemas. No reader
  needs version 1. The only version 1 inventories are the real one, the
  fixture's and the model's example, and all three are regenerated in
  the same commit. PP-1049 reads the committed inventory only. The pins
  of D62 hold format 1's references as a listing and a digest, so no
  test needs a version 1 reader. The loader refuses version 1 with
  `UnreadableBaselineInventoryError`, naming `format_version` and the
  regenerate remedy. It refuses a later version as newer than the
  checkout, as before.
- **Cost**: an inventory written by an older checkout must be
  regenerated, not read.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `format_version: Literal[2] = INVENTORY_FORMAT_VERSION`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheStoredInventory`,
    the "an earlier version" refusal and the `format_version` test
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_every_merged_format_keeps_its_digest`

### D66: Take in `main` before the format change

- **Decided in**: plan
- **Status**: active
- **Alternatives**: change the format on this stack alone, and leave
  PP-1049 to adapt after PP-1027 merges.
- **Why**: PP-1049's coverage check merged in PR #327 after this stack
  last took in `main` (D61). A shared-model change has to adapt its
  tests, and has to be shown to leave its answers unchanged. That needs
  the check in the stack, run once before the change and once after.
- **Cost**: a merge commit. PP-1049's test builders may need adapting to
  Phases 4–6's builders, while its production code stays unchanged.
- **Enforced at**: the merge commit "Merge main into PP-1027 after
  PP-1049 merged"
- **Pinned by**: `mise run` on the merge

### D67: The writer removes, and `--check` refuses, a test file the inventory does not list; the inventory file is written last

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave stray files; have the loader refuse them.
- **Why**: a leaf that leaves the lanes would otherwise leave a stale
  file that nothing reads, and that the byte-for-byte check would never
  see. The loader reads only listed files, so a stray cannot change an
  answer. `write_inventory`, which owns the stored layout, removes a
  stray after writing the inventory file, so every writer leaves the
  same files. The generator's `--check` refuses one, and a CI test
  refuses one committed. Only regular files directly in the test
  directory are touched, and names starting with `.`, such as Finder's
  `.DS_Store`, are ignored. The inventory file is written after the
  test files, so a write cut short leaves digests that refuse the
  half-written files.
- **Cost**: writing an inventory deletes files in its test directory.
- **Enforced at**:
  - `tasks/shared/ci_timing/baseline_inventory.py` —
    `def write_inventory(` and `def stray_test_files(`
  - `tasks/shared/baseline_inventory/regeneration.py` —
    `def check_inventory_files(`
- **Pinned by**:
  - `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheStoredInventory`
    (the recording fake of the writing order)
  - `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration`
    and `::TestCheck`

### D68: Index format 2 is re-pinned in place again for the inventory version its header prints

- **Decided in**: plan
- **Status**: active
- **Alternatives**: bump `INDEX_FORMAT_VERSION` to 3.
- **Why**: the index's header prints the inventory format version, so
  the probe's digest changes. Index format 2 has still not merged, so
  D46's reasoning holds. Nothing else in the index changes: the real
  index differs from its format 1 rendering in that one line.
- **Cost**: as D46.
- **Enforced at**: `tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml` —
  `2 = "sha256:1a7346aff38f3207d6b73eee76f125db3f9e1e490fd2d0c997a56297c92d70ae"`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_index_format_is_its_probes_digest`

### D69: Capture PP-1049's format 1 answers in the session's scratch directory

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: write them to `$SCRATCH`, beside the sealed copies
  root, as the plan's commands do.
- **Why**: the implementation was limited to the workspace and
  read-only use of the copies root. The captures,
  `coverage-format-1.txt`, `coverage-format-1.json` and
  `index-format-1.md`, and their format 2 counterparts, went to a
  temporary directory of the implementing session instead. Each run
  printed `API requests: 0`, with every HTTP proxy pointed at a closed
  port and a dummy `GH_TOKEN`.
- **Cost**: the captures do not outlive the session; the comparison's
  result is recorded in this plan and in the commit that changed the
  format.
- **Enforced at**: nothing in the repository; the capture commands
- **Pinned by**: nothing

### D70: The generator writes the texts it derived once, through `write_inventory_texts`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: have the generator call `write_inventory`, as the
  plan says, which derives the inventory's texts a second time.
- **Why**: `InventoryFiles` holds the texts once, and `--check` compares
  those same bytes. `write_inventory_texts` writes given texts in
  `in_writing_order` and removes the strays, so `write_inventory` and the
  generator share one writer and one writing order without deriving the
  texts twice.
- **Cost**: one more public function in the model module.
- **Enforced at**:
  - `tasks/shared/ci_timing/baseline_inventory.py` —
    `def write_inventory_texts(texts: InventoryTexts, inventory_path: Path) -> None:`
  - `tasks/shared/baseline_inventory/regeneration.py` —
    `write_inventory_texts(files.stored, directory / INVENTORY_FILE_NAME)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRegeneration::test_strays_are_removed_after_the_inventory_and_before_the_index`

### D71: The writer builds the inventory document without validating it

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: validate the document as it is written, which would
  refuse a test on a leaf no lane lists at the write rather than the
  read.
- **Why**: the plan has `_refused`'s second leg write a broken inventory
  and read it back, so the reader's refusal is what is tested. Every
  inventory the generator writes has passed `BaselineInventory`'s
  validator, so the document's own check can only fail for inventories
  that skipped it, such as `model_copy`'s.
- **Cost**: a writer handed an unvalidated inventory writes a document
  the reader refuses.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `document = InventoryDocument.model_construct(`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestTheInventorysInvariants::test_a_test_on_a_leaf_no_lane_lists_is_refused`

### D72: The derived references are set on the frozen model with a pyrefly suppression

- **Decided in**: implementation
- **Status**: superseded by D75
- **Alternatives**: hold them in a mutable holder object in the private
  attribute; derive them on every call.
- **Why**: pydantic sets a private attribute of a frozen model at
  runtime, but pyrefly reports any assignment to an attribute of a frozen
  model as read-only. A holder would be shared between an instance and
  its `model_copy`, and deriving on every call costs PP-1049's loops.
- **Cost**: one `pyrefly: ignore[read-only]` in the model module.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `self._references = _derived_references(self)  # pyrefly: ignore[read-only]`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestReadingTheInventory::test_the_references_are_derived_once`

### D73: A leaf's file name shares the decoder, and checks its canonical form with its suffix

- **Decided in**: implementation
- **Status**: superseded by D76
- **Alternatives**: give `_unescaped` the must-escape rule as a keyword,
  as the plan says.
- **Why**: a refusal names the canonical form of the whole file name,
  `.json` included, which `_unescaped` cannot know. So `_decoded` holds the
  one decoder, `_refuse_non_canonical` the one canonical-form check, and
  `_unescaped` and `leaf_of_file_name` each compose them with their own
  rule. `escaped_field` takes the rule as a keyword that defaults to the
  reference rule, so its one-argument callers are unchanged.
- **Cost**: none beyond the plan's.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `def _decoded(field: str, *, refuse: Callable[[str], Exception]) -> str:`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestALeafsTestFileName::test_a_refusal_names_the_canonical_form`

### D74: State the work item's change-set criterion as the decided scope, and its `mise run` on its own

- **Decided in**: validation
- **Status**: active
- **Alternatives**: leave the criterion as written, unticked, with its
  exceptions named in Phase 7's walk
- **Why**: the criterion named the code the plan changes, but the stack
  also carries the test of `macos_cpu_reason`, the tests of
  `tasks/README.md`'s prose in `test_measure.py`, the research document,
  the plan's validation and the Linear sync state that syncing PP-1027
  and PP-1029 writes, as every merged pull request of PP-1014 has. Those
  are decided scope, not drift, so the criterion names each of them, as
  PP-1051's D65 did, and is judged against `main`. Its closing clause,
  that `mise run` exits 0, is a criterion of its own, so the scope can be
  ticked while the bare task waits on a fix outside this item.
- **Cost**: none.
- **Enforced at**: PP-1027's Acceptance Criteria
- **Pinned by**: `jj diff --name-only --from 'trunk()' --to @`

### D75: The derived references are cached against the tests and lanes they came from

- **Decided in**: review (PR #329)
- **Status**: active
- **Alternatives**: D72's private attribute set once by the validator;
  derive them on every call.
- **Why**: `model_copy(update=...)` runs no validator but copies private
  attributes, so D72's references went stale on a copy with other tests
  or lanes. Deriving on every call takes about 0.3 s on the real
  inventory, which PP-1049 calls once a lane. A holder that re-derives
  when the model's `tests` or `lanes` are not the tuples it derived from
  is both cheap and correct, even when a copy shares it.
- **Cost**: none; the pyrefly suppression is gone.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `_DerivedReferences.of`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestReadingTheInventory`

### D76: A leaf's test file name has no decoder

- **Decided in**: review (PR #329)
- **Status**: active
- **Alternatives**: keep `leaf_of_file_name`, with a test of its length
  refusal.
- **Why**: nothing in production read a name back: the reader derives
  each entry's expected name from its leaf and refuses any other. The
  names' distinctness, case-insensitively, stays pinned by the sweep.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/baseline_inventory.py` —
  `_expected_test_file`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_baseline_inventory.py::TestALeafsTestFileName::test_every_swept_leaf_has_a_distinct_portable_name`

### D77: Index format 2 is re-pinned in place for its preamble

- **Decided in**: review (PR #329)
- **Status**: active
- **Alternatives**: bump `INDEX_FORMAT_VERSION` to 3.
- **Why**: the index gains a preamble naming its generating task, its
  `--check` mode and where the per-leaf test files live. Index format 2
  has still not merged, so D46's reasoning holds. The committed index
  was regenerated offline from the sealed root; only the preamble
  changed.
- **Cost**: as D46.
- **Enforced at**: `tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml` —
  `2 = "sha256:25e0d3966900213412b3572c7d2d9b2e7dfd455083f597ed26aef28106b016ab"`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_index_format_is_its_probes_digest`

### D78: A refusal from recording the inventory itself stops it

- **Decided in**: review (PR #329)
- **Status**: active
- **Alternatives**: wrap each `ci_timing` refusal at its call site;
  narrow the README's promise.
- **Why**: `inventory_files` translates any `CiTimingRefusedError` that
  names no remedy kind into `UnrecordableBaselineInventoryError`, whose
  kind is `stop`: the model's validators and the file-name codec refuse
  an inventory the generator built, which no edit to the choices or
  copies closes. A specific translation, such as `UnreadableJobOsError`,
  still applies first.
- **Cost**: none.
- **Enforced at**: `tasks/shared/baseline_inventory/regeneration.py` —
  `_refused_with_a_remedy`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestRefusalsFromRecordingTheInventory`
