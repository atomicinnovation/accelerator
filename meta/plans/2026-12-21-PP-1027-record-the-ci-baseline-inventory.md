---
type: "plan"
id: "2026-12-21-PP-1027-record-the-ci-baseline-inventory"
title: "Record the CI Baseline Inventory Implementation Plan"
date: "2026-12-21T14:03:47+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1027"
parent: "work-item:PP-1027"
derived_from: ["codebase-research:2026-12-21-PP-1027-recording-the-ci-baseline-inventory"]
relates_to: ["work-item:PP-1051", "work-item:PP-1049", "work-item:PP-1050", "work-item:PP-1029", "work-item:PP-1020"]
tags: ["build-system", "ci", "measurement", "ci-timing", "baseline-inventory"]
revision: "3d0277a616c468098e86f88ccec994e711e8dd86"
repository: "accelerator"
last_updated: "2026-12-21T18:55:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record the CI Baseline Inventory Implementation Plan

## Overview

PP-1027 records the PP-1014 baseline inventory. It chooses and fetches
the runs, writes the operator's recorded choices, runs PP-1051's
`measure:baseline-inventory` over the saved copies, and commits the
three files under `meta/measurements/`.

The research found that, with PP-1051's generator as planned, the
recording cannot meet the work item:

- Its recorded choices hold several required facts only as free text,
  or not at all.
- The tool's macOS rule is looser than the work item's.
- Nothing checks the listing, the window, the request budget or the
  choice of scheduled run.

The coordinator settled those questions (Decision Log D1 to D3), so
this plan does two kinds of work:

1. **Operator work that can start now.** Amend the work items. Gather
   one copies root holding PP-1050's four evidence copies. List the
   window. Save the listing and pull-request evidence verbatim. Fetch
   every named run once. All of this runs through one fail-closed
   operator script.
2. **Code that waits for PP-1051 to merge.** A format version 2 of the
   recorded choices, and generator checks that refuse anything the
   inventory cannot vouch for. Then the real recording and the commit.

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
  `PP-1014-baseline-inventory.json` and
  `PP-1014-baseline-inventory-choices.json` (format version 2), exactly
  as `measure:baseline-inventory` wrote them.
- `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check`
  exits 0 offline and prints `API requests: 0`.
- The generator refuses, with a named error, any recorded choices
  document or copies root that breaks a rule this plan lists under
  "Checks the generator makes".
- The copies root is read-only on disk and has a `SHA256SUMS`. A dated
  archive of it is kept in a second location. PP-1029's work item names
  the root in its scope.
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
  (`api_resources.py:40-74`) already parses a workflow run's `id`,
  `run_attempt`, `created_at` and `run_started_at`.
- PP-1051's `WorkflowJobSpec` resolves `runs-on: ${{ matrix.os }}` per
  instance (`workflow_jobs.py:63-68`). Most of `main.yml`'s macOS jobs
  take their label that way (`.github/workflows/main.yml:25-26`,
  `110-111`, `739`, `926`). One job uses a compound expression
  (`main.yml:210`).
- PP-1051's index renders the recorded choices (its plan, Phase 7). Its
  `format-digests.toml` pins the fixture index's digest for each
  `INDEX_FORMAT_VERSION` (its plan, Phase 8). Any change to the index
  bumps that version and adds an entry.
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
  inventory path only. The single change under
  `tasks/shared/ci_timing/` is renaming `_cpu_reason` to the public
  `macos_cpu_reason`, with no change in behaviour (Decision Log D14).
- Fetching the four evidence runs online, re-reading them online, or
  modifying `~/.local/share/accelerator/ci-copies/`.
- Approving, rejecting or cancelling a release approval, or running a
  release job.
- A tool that lists runs. The listing is an operator script whose saved
  output the generator checks (Decision Log D6).
- PP-1049's check, or editing PP-1049's work item here. Its updates are
  in its own branch.
- Preserving copies beyond the operator's machine and its archive.
  PP-1029 does that.
- Fixing the `--record` help text of `measure:ci-run`
  (`tasks/measure.py:3966-3970`). It is a follow-up (Decision Log D12).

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
the real log's, if Phase 3 has run, otherwise the Phase 2 rehearsal's,
with one line of every request form. The fixture is replaced by real
lines once they exist.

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
$BASELINE/pp-1014-baseline.sh                 # the operator script below
$ARCHIVE/pp-1014-baseline-<UTC stamp>.tar     # a second copy, on another disk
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
  made through Phase 3, "Reopening the root".
- **regenerate**: run the task without `--check` and commit its output.
- **stop**: raise a bug, or report to the coordinator; recording waits.

Where the generator derives the value the choices should hold, the
message prints it in JSON, ready to paste.

`regeneration.py` works in this order:

1. **parse**: `read_choices`.
2. `saved_evidence.read_saved_evidence(root, choices)` loads everything
   the root holds beside the run copies into one `SavedEvidence` value:
   the copies present and their manifests, the listings, the pull
   requests, the contending runs' jobs pages and the read log. It owns
   the root's naming rule: a directory named by a run id is a run copy,
   and `listings/`, `pull-requests/`, `contending-runs/` and `reads/`
   are evidence. No check reads a file.
3. **inputs**: `verification.refuse_unvouched_inputs(choices, evidence)`,
   the checks that need only the choices and the saved evidence.
4. Records are built. Each set run's jobs page is read once, beside its
   record, into a `CopiedRuns` value that holds the records, each set
   run's `ApiJob`s, the derived runs and the ancestry port.
5. `BaselineWindow.of(choices, copied_runs)` derives the window once:
   its start (the opening run's attempt time), the cut-off, the first
   improvement merge and the overlap horizon's end (the latest
   `completed_at` among the set's jobs). It answers whether an attempt
   time falls in the window, and which dates each listing scope must
   cover.
6. **runs**: `verification.refuse_unvouched_runs(choices, evidence, copied_runs, window)`.
7. Assembly takes the same values through `InventoryInputs`, and stays
   pure.

Every row but the two reader rows has its own error. Each row's task
case asserts its error and remedy kind. A reader row's case also
asserts the path of the file the message names.

| Rule | Check | Error | Remedy | Stage | Phase |
|---|---|---|---|---|---|
| Choices are format version 2 and well formed; every pydantic error is listed | `parse_choices` | `UnreadableRecordedChoicesError` | choices | parse | 4 |
| Every `ApiRead`'s run is in some list; an unmerged marker is never recorded as contained; every run in the set records every marker; the window's opening run and marker are listed and the marker is merged; every run left out for `before-opening-marker` records the opening marker | `RecordedChoices` validator | `IncompleteRecordedChoicesError` | choices | parse | 4 |
| Every recorded contending run has a readable saved jobs page | `read_saved_evidence` | `UnreadableSavedEvidenceError` | evidence | load | 4 |
| Children and an unmerged marker were checked at or after the cut-off | `refuse_stale_checks` | `StaleCheckError` | evidence | inputs | 5 |
| The opening marker is the latest contract fix, if any | `refuse_superseded_opening_marker` | `SupersededOpeningMarkerError` | choices | inputs | 5 |
| Every run in the set qualifies, and ran every `macos` job that ran on 3 CPUs | `refuse_unqualified_runs_in_the_set` | `UnqualifiedRunInSetError` | choices | runs | 5 |
| A run left out as `does-not-qualify` does not qualify for the baseline | `refuse_qualifying_runs_left_out` | `QualifyingRunLeftOutError` | choices | runs | 5 |
| Every `Main` run named is a `main.yml` run, and the scheduled run is a `runtime-pin-guard.yml` run | `refuse_runs_of_another_workflow` | `ForeignWorkflowRunError` | choices | runs | 5 |
| Every run in the set contains the opening marker and started before the first improvement merge | `refuse_runs_outside_the_window` | `RunOutsideWindowError` | choices | runs | 5 |
| The cut-off is the latest attempt time in the set | `refuse_misrecorded_cut_off` | `MisrecordedCutOffError` | choices | runs | 5 |
| Every job instance's `runs-on` resolves to labels | `refuse_changed_runner_labels`, through `labels_of` | `UnresolvableRunnerLabelsError` | stop | runs | 5 |
| The baseline workflow's resolved runner labels equal each set run's workflow's labels, and each set run's recorded job labels | `refuse_changed_runner_labels` | `RunnerLabelsChangedError` | stop | runs | 5 |
| Every listing named, the read log, and the pull request of every pull-request run named are present and readable | `read_saved_evidence` | `UnreadableSavedEvidenceError` | evidence | load | 6 |
| Every listing holds every run its `total_count` says, and at most 1,000 | `refuse_incomplete_listings` | `IncompleteListingError` | evidence | inputs | 6 |
| `listing.taken_at` is the latest end among the listing files' reads | `refuse_misrecorded_listing_time` | `MisrecordedListingTimeError` | choices | inputs | 6 |
| Every copy and saved file has exactly one succeeded read naming it | `refuse_unlogged_evidence` | `UnloggedEvidenceError` | stop | inputs | 6 |
| `api_reads` holds every line of the read log, unchanged, plus the D8 reads | `refuse_unrecorded_api_reads` | `UnrecordedApiReadError` | choices | inputs | 6 |
| A `copy-manifest` read names a copy with no logged fetch, at most once, and counts its saved responses plus 2 | `refuse_unfounded_copy_manifest_reads` | `UnfoundedCopyManifestReadError` | choices | inputs | 6 |
| No 60-minute window holds more than 1,000 requests | `refuse_api_request_limit_breach` | `ApiRequestLimitBreachedError` | stop | inputs | 6 |
| Each listing's runs lie in its read's scope and `created` range, and each scope's ranges cover its required dates with no gap | `refuse_uncovered_listing_ranges` | `UncoveredListingRangeError` | evidence | runs | 6 |
| Every listing file was read after the set's latest job completion | `refuse_stale_listings` | `StaleListingError` | evidence | runs | 6 |
| Every listed `Main` attempt the window requires has a copy | `refuse_unfetched_listed_runs` | `UnfetchedListedRunError` | evidence | runs | 6 |
| Every listed `Main` attempt in the window that has a copy is in some list | `refuse_unaccounted_listed_runs` | `UnaccountedListedRunError` | choices | runs | 6 |
| No listed push run on `main` from the opening marker's merge to before the opening run contains the marker | `refuse_earlier_opening_runs` | `EarlierOpeningRunError` | choices | runs | 6 |
| The scheduled run is the latest listed `runtime-pin-guard.yml` run created before the baseline `main` run | `refuse_superseded_scheduled_run` | `NotLatestScheduledRunError` | evidence | runs | 6 |
| Every pull-request run in the set, or left out for `pull-request-names-an-improvement`, has `pull_request_evidence`, whose number its listing gives and whose saved head branch is the run's | `refuse_unattributed_pull_request_runs` | `UnattributedPullRequestRunError` | choices | runs | 6 |
| No saved pull request, branch or commit message of a run in the set names an improvement | `refuse_improvements_named_in_pull_requests` | `ImprovementNamedInPullRequestError` | stop | runs | 6 |
| Every listed experiment, probe or harness run meeting the overlap horizon has a saved jobs page | `refuse_unsaved_contending_runs` | `UnsavedContendingRunError` | evidence | runs | 6 |
| Every such run with a saved jobs page is recorded in `contending_runs` | `refuse_unrecorded_contending_runs` | `UnrecordedContendingRunError` | choices | runs | 6 |
| A run left out for a window rule breaks that rule, for each of the five rules | `refuse_unconfirmed_window_rules` | `UnconfirmedWindowRuleError` | choices | runs | 6 |

PP-1051's own refusals take a kind as well. Its choices, ancestry
contradiction, baseline-run and pull-request-run refusals are
**choices**. `UnreadableAncestryError` is **evidence**.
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

- [ ] `accelerator corpus frontmatter validate --file meta/work/PP-1027-record-the-ci-baseline-inventory.md`
      exits 0, and so does the same command for PP-1029's file.
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] The PP-1027 text reads consistently. No "every macOS job" remains
      without the Intel exclusion, and no "adds no code" remains without
      the stated exception.
- [ ] PP-1049's work item in `workspaces/pp-1049` holds the updates that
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
export ARCHIVE=${ARCHIVE:?set ARCHIVE to a directory on another disk}
readonly EVIDENCE=${EVIDENCE:-$HOME/.local/share/accelerator/ci-copies}
readonly EVIDENCE_RUNS="50686327383 50708091811 50710528049 50716900970"
readonly EVIDENCE_SUMS_DIGEST=ddf30127ccb0fec93a89487ff2e2381ac4313ec2c47a8c1f0b7258c62c300a45
readonly HOURLY_CEILING=800

refuse() { echo "refused: $*" >&2; exit 1; }

is_evidence_run() { [[ " $EVIDENCE_RUNS " == *" $1 "* ]]; }

is_count() { [[ $1 =~ ^[0-9]+$ ]]; }

claim() {
  local target=$1 nearest=$1
  [[ ! -e $target ]] || refuse "$target exists; saved files are never replaced"
  while [[ ! -e $nearest ]]; do nearest=$(dirname "$nearest"); done
  [[ -w $nearest ]] ||
    refuse "$nearest is read-only; run reopen, and reopen_run <id> for a run already saved"
}

gh_api_into() {
  local output=$1
  shift
  gh api "$@" >| "$output"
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
    pages) jq length "$SCRATCH/last-output" ;;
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
  local exit_status=0
  refuse_over_budget "$expected"
  read -r used_before reset_before <<< "$(rate_limit)"
  is_count "$used_before" || refuse "the rate limit could not be read; nothing was read"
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
  outcome=$( (( exit_status == 0 )) && echo succeeded || echo failed)
  append_read "$started" "$ended" "$request" "$outcome" "$count" "$counted_by" "$fetched" "$detail"
  (( exit_status == 0 )) || refuse "$request failed; see $READ_LOG"
}

save_pages() {
  local request=$1 path=$2 target=$3 shape=$4 expected=$5
  claim "$target"
  rm -f "$SCRATCH/last-output"
  log_read "$request" pages "" "$expected" \
    gh_api_into "$SCRATCH/last-output" --paginate --slurp "$path"
  jq -e "$shape" "$SCRATCH/last-output" > /dev/null ||
    refuse "$request did not return the expected pages"
  mkdir -p "$(dirname "$target")"
  cp "$SCRATCH/last-output" "$target"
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
  (cd "$staging" && shasum -a 256 -c --quiet "$EVIDENCE/SHA256SUMS")
  for run in $EVIDENCE_RUNS; do chmod -R a-w "$staging/$run"; done
  mv "$staging" "$COPIES"
  cp "$EVIDENCE/SHA256SUMS" "$BASELINE/evidence-SHA256SUMS"
  chmod a-w "$BASELINE/evidence-SHA256SUMS"
}

"$@"
```

The steps that Phase 3 uses are added to the same file in Phase 3.

`log_read` reads as gate, sample, run, count, append. Nothing between a
read's return and its log line can stop the script. The rate limit
after the read, the stderr echo and the count each fall back rather
than fail. A count reaches `jq` only once `is_count` has accepted it,
so `--argjson` cannot fail.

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
export ARCHIVE=<directory on another disk>
bash "$BASELINE/pp-1014-baseline.sh" gather_evidence
```

Before `gather_evidence`, rehearse the script once against a scratch
`BASELINE`, `WORKSPACE` and `ARCHIVE`, with stub `gh` and `mise`
executables first on `PATH` and a scratch copy of the evidence
directory. The stubs fail a read, fail the rate limit after a read,
print no `API requests:` line, change the reset time, and return a
listing whose `total_count` passes 1,000. Each branch must write the
expected log line, every refused step must leave its target absent, and
`seal` then `reopen`, `reopen_run` and `claim` must behave as described.
The rehearsal makes no request to GitHub.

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

- [ ] `shasum -a 256 -c` over `evidence-SHA256SUMS` passes from
      `$COPIES` for all 129 files.
- [ ] For each of the four runs,
      `mise run measure:ci-run -- <run>/1 --offline --copies "$COPIES" --record "$SCRATCH/<run>.json"`
      prints `API requests: 0`, and the record's qualification is
      `{"qualifying": true, "reasons": []}`.
- [ ] For each of the four runs, `find "$COPIES/<run>" -perm -u+w`
      prints nothing.

#### Manual Verification

- [ ] The rehearsal above passed every branch before the real
      `gather_evidence`.
- [ ] `~/.local/share/accelerator/ci-copies/` is unchanged: its
      `SHA256SUMS` digest is still the one above, and its modes are
      still read-only.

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

save_pull_request() {
  local number=$1 directory=$COPIES/pull-requests/$1
  [[ ! -e $directory/pull.json || ! -e $directory/commits.json ]] ||
    refuse "pull request $number is already saved"
  if [[ ! -e $directory/pull.json ]]; then
    claim "$directory/pull.json"
    rm -f "$SCRATCH/pull.json"
    log_read "pull request $number" single-request "" 1 \
      gh_api_into "$SCRATCH/pull.json" "$REPOSITORY/pulls/$number"
    jq -e 'type == "object" and has("merged_at") and has("head")' \
      "$SCRATCH/pull.json" > /dev/null ||
      refuse "pull request $number did not return a pull request"
    mkdir -p "$directory"
    cp "$SCRATCH/pull.json" "$directory/pull.json"
  fi
  save_pages "pull request $number commits" \
    "$REPOSITORY/pulls/$number/commits?per_page=100" \
    "$directory/commits.json" 'type == "array" and all(.[]; type == "array")' 5
}

save_contending_jobs() {
  local id=$1 attempt=$2
  save_pages "jobs of $id/$attempt" \
    "$REPOSITORY/actions/runs/$id/attempts/$attempt/jobs?per_page=100" \
    "$COPIES/contending-runs/$id/attempt-$attempt/jobs.json" \
    'type == "array" and all(.[]; has("jobs"))' 1
}

save_listing() {
  local name=$1 scope=$2 from=$3 to=$4 path
  is_date "$from" || refuse "$from is not a date"
  is_date "$to" || refuse "$to is not a date"
  ! jq -e --arg prefix "listing $name " \
    'select(.outcome == "succeeded" and (.request | startswith($prefix)))' \
    "$READ_LOG" > /dev/null ||
    refuse "a listing named $name was already read; give the slice a new name"
  case $scope in
    all) path=$REPOSITORY/actions/runs ;;
    main.yml | runtime-pin-guard.yml) path=$REPOSITORY/actions/workflows/$scope/runs ;;
    *) refuse "unknown listing scope $scope" ;;
  esac
  path="$path?created=$from..$to&per_page=100"
  save_pages "listing $name $path" "$path" "$COPIES/listings/$name.json" \
    'type == "array" and all(.[]; has("workflow_runs") and .total_count <= 1000)' 10
}

fetch_run() {
  local id=$1 attempt=$2 target=$COPIES/$1/attempt-$2
  ! is_evidence_run "$id" || refuse "$id is an evidence run; it is never read online"
  claim "$target"
  log_read "measure:ci-run $id/$attempt" tool "$id/$attempt" 40 \
    mise --cd "$WORKSPACE" run measure:ci-run -- "$id/$attempt"
  mkdir -p "$COPIES/$id"
  cp -Rp "$WORKSPACE/.accelerator-measure/ci/$id/attempt-$attempt" "$target"
  chmod -R a-w "$target"
}

reopen() {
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
  ! is_evidence_run "$id" || refuse "$id is an evidence run; it is never reopened"
  [[ -d $COPIES/$id || -d $COPIES/contending-runs/$id ]] ||
    refuse "nothing of $id is saved; reopen is enough"
  [[ ! -d $COPIES/$id ]] || chmod u+w "$COPIES/$id"
  [[ ! -d $COPIES/contending-runs/$id ]] || chmod u+w "$COPIES/contending-runs/$id"
}

seal() {
  local directory
  shopt -s nullglob
  for directory in "$COPIES"/pull-requests/*/; do
    [[ -e $directory/pull.json && -e $directory/commits.json ]] ||
      refuse "$directory lacks pull.json or commits.json; run save_pull_request again"
  done
  (cd "$COPIES" && find . -type f ! -name record.json -print0 | sort -z |
    xargs -0 shasum -a 256) >| "$BASELINE/SHA256SUMS"
  chmod -R a-w "$COPIES"
  chmod a-w "$BASELINE/SHA256SUMS"
  [[ -z $(find "$COPIES" -perm -u+w -print) ]] || refuse "$COPIES is not read-only"
  mkdir -p "$ARCHIVE"
  tar -cpf "$ARCHIVE/pp-1014-baseline-$(date -u +%Y%m%dT%H%M%SZ).tar" \
    -C "$(dirname "$BASELINE")" "$(basename "$BASELINE")"
}
```

`reopen_run` makes writable only the run's own directory and its
contending-runs directory, so a new attempt can be added beside the old
ones. The attempt directories already saved stay read-only.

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
   `save_pull_request <n>` saves its merge commit and `merged_at`. The
   earliest improvement merge is the first improvement merge. This step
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
   it. Then run `fetch_run <id> <n>` for the scheduled run.
8. **Lane contract.** For every `main` attempt in the set, run
   `mise run measure:ci-run -- <id>/<n> --offline --copies "$COPIES" --record "$SCRATCH/<id>-<n>.json"`
   and confirm that no lane reports its identities as not reported. A
   break in the run that will be a lane source run is raised as a bug
   and added to PP-1027's `blocked_by`. Recording then waits for its
   fix, and the window restarts from the fix's merge (see "Which phases
   wait for PP-1051").
9. **Seal the root.** Run `seal`. It refuses a pull request saved only
   in part. It then writes `$BASELINE/SHA256SUMS`, makes all of
   `$COPIES` read-only, checks that nothing in it is writable, and
   archives the whole baseline directory to `$ARCHIVE`.

### Reopening the root

When a refusal's remedy is **evidence** (for example, an unfetched
attempt, a stale listing, or another scheduled run), the operator works
through these steps:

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
5. Run `seal` again. It rewrites `SHA256SUMS`, makes every directory
   read-only again, and takes a new archive.

### Success Criteria

#### Automated Verification

- [ ] `jq -s 'all(.[]; .requests_made != null and .counted_by != null)' "$READ_LOG"`
      prints `true`.
- [ ] Every `$COPIES/<id>/attempt-<n>/` apart from the four evidence
      runs has a log line with `outcome: "succeeded"` whose `fetched` is
      `<id>/<n>`.
- [ ] Every saved listing, pull request and jobs page has a succeeded
      log line whose `request` is the one `saved_evidence.py`'s table
      gives it.
- [ ] Every saved listing slice's pages hold at most 1,000 runs:
      `jq -s 'all(.[][]; .total_count <= 1000)' "$COPIES"/listings/*.json`
      prints `true`.
- [ ] `shasum -a 256 -c "$BASELINE/SHA256SUMS"` passes from `$COPIES`.
- [ ] `find "$COPIES" -perm -u+w` prints nothing.
- [ ] The latest archive in `$ARCHIVE` lists the same files as `$BASELINE`.

#### Manual Verification

- [ ] `requests_in_the_last_hour` never refused a read. If it did, the
      read was retried later and the log shows both attempts.
- [ ] Every attempt that step 6 requires has a copy in `$COPIES`.
- [ ] For each scope, the slices' date ranges, read from their log
      lines, cover the dates step 3 gives with no gap.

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

`choices_document(...)` gains v2 defaults: `window`, `listing`,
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
- An `ApiRead` whose `fetched` names a run in no list raises
  `IncompleteRecordedChoicesError`, naming the run.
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
    (`read_saved_evidence`), asserting the page's path.
- Stage order: a missing contending jobs page together with an
  unreadable run copy refuses with `UnreadableSavedEvidenceError`, not
  `UnreadableRunCopyError`, which shows that no record is built before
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


class MergedMarker(RecordModel):
    standing: Literal["merged"] = "merged"
    commit: CommitSha
    merged_at: datetime


class UnmergedMarker(RecordModel):
    standing: Literal["unmerged"] = "unmerged"
    checked_at: datetime


class AncestryMarker(RecordModel):
    name: str
    merge: Annotated[
        MergedMarker | UnmergedMarker, Field(discriminator="standing")
    ]


class Window(RecordModel):
    opened_by: AttemptId
    opening_marker: str


class RunListing(RecordModel):
    taken_at: datetime
    files: tuple[str, ...] = Field(min_length=1)
    contending_workflows: tuple[str, ...]


class Improvement(RecordModel):
    item: str
    number: Annotated[int, Field(gt=0)]


class ChildrenChecked(RecordModel):
    items: tuple[str, ...]
    improvements: tuple[Improvement, ...]
    checked_at: datetime


class RecordedChoices(RecordModel):
    format_version: Literal[2] = CHOICES_FORMAT_VERSION
    repository: str
    window: Window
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

`_confirm_containment` passes over an `UnmergedMarker`. The model has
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
`UnreadableSavedEvidenceError` (evidence).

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

`CopiedRuns`, a frozen value holding the records, each set run's
`ApiJob`s, the derived runs and the ancestry port. `regeneration.py`
builds it once: it reads each set run's jobs page through
`RunCopy.open(...).jobs` beside its record. Its `latest_completion`
is the latest `completed_at` among the set's jobs.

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

- [ ] `mise run test:unit:tasks --filter "baseline_inventory or MeasureNamespaceDocs"`
      passes.
- [ ] `mise run measure:baseline-inventory -- --copies tests/unit/tasks/fixtures/baseline-inventory/copies --choices tests/unit/tasks/fixtures/baseline-inventory/choices.json --output tests/unit/tasks/fixtures/baseline-inventory/expected --check`
      exits 0 and prints `API requests: 0`.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] A hand-written v2 document is no harder to edit than v1, and each
      new refusal's message names what to correct.
- [ ] In a Markdown preview, the fixture index shows the unmerged
      marker, the read spans, and the contending run's overlap.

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
requests, so all four are confirmed in Phase 6, in one module.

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
- `MACOS_CPU_KINDS` holds every `NonQualifyingKind` whose name begins
  `MACOS_`, so a macOS reason the tool adds later is held once too.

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
  expression raises `UnresolvableRunnerLabelsError`, naming the job and
  the text. An unknown instance raises `ValueError`. `os_of` is
  unchanged and its tests pass.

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
- `BaselineWindow.contains` includes its start and its cut-off, and
  excludes one second either side.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_staleness.py`

- A `children_checked.checked_at` before the cut-off raises
  `StaleCheckError`. Exactly at the cut-off passes.
- An unmerged marker whose `checked_at` precedes the cut-off raises
  `StaleCheckError`. Exactly at the cut-off passes.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_workflow_identity.py`

- A `Main` run whose `workflow_path` is not `.github/workflows/main.yml`
  raises `ForeignWorkflowRunError`. So does a scheduled run whose path
  is not `.github/workflows/runtime-pin-guard.yml`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_runner_labels.py`

Each of these raises `RunnerLabelsChangedError`, naming the run, the job
instance and both labels:

- a set run's workflow gives a job a different literal `runs-on:` from
  the baseline `main` run's workflow;
- a set run's workflow changes only `strategy.matrix.os` (for example,
  `macos-latest` to `macos-15`);
- a set run's workflow adds or removes a matrix combination;
- a set run's recorded `JobRecord.runner_labels` for a job instance
  differ from that instance's resolved labels in the baseline workflow.

In addition:

- A set run whose E2E job ran on `ubuntu-24.04` and `macos-latest`,
  under the compound expression at `main.yml:210`, passes.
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
  (`refuse_runs_of_another_workflow`);
- a set run that does not contain the opening marker
  (`refuse_runs_outside_the_window`);
- a cut-off one second early (`refuse_misrecorded_cut_off`);
- a workflow with an unresolvable `runs-on:` expression
  (`UnresolvableRunnerLabelsError`, through `labels_of`);
- an opening marker older than a recorded contract fix
  (`refuse_superseded_opening_marker`);
- a set run whose workflow changes a matrix label
  (`refuse_changed_runner_labels`).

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
conditional form above. `os_of` calls it, and `_labels` stays private
behind it.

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

PP-1051's "The macOS sections off 3 CPUs" reads
`macos_jobs_off_three_cpus` and `macos_jobs_without_cpu_count`, so a job
outside the tool's judged set appears there too.

**File**: `tasks/shared/baseline_inventory/window.py`

`refuse_runs_outside_the_window(choices, window, copied_runs)` covers
the opening marker's containment and the first improvement merge.
`refuse_misrecorded_cut_off(choices, copied_runs)` covers the cut-off.
`refuse_superseded_opening_marker(choices)` covers the latest contract
fix.

**File**: `tasks/shared/baseline_inventory/staleness.py`

`refuse_stale_checks(choices)`.

**File**: `tasks/shared/baseline_inventory/workflow_identity.py`

`refuse_runs_of_another_workflow(choices, records)`.

**File**: `tasks/shared/baseline_inventory/runner_labels.py`

`refuse_changed_runner_labels(baseline_workflow, set_runs)` compares,
per job instance, the labels that `WorkflowJobSpec.labels_of` resolves.
It compares them both with each set run's workflow and with each set
run's recorded `JobRecord.runner_labels`.

**File**: `tasks/shared/baseline_inventory/verification.py`

`refuse_unvouched_inputs` gains `refuse_stale_checks` and
`refuse_superseded_opening_marker`, which need only the choices.
`refuse_unvouched_runs` gains, in the checks table's order, every other
check this phase adds.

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

- [ ] `mise run test:unit:tasks --filter "baseline_inventory or MeasureNamespaceDocs"`
      passes.
- [ ] `mise run test:unit:tasks --filter ci_timing` passes, showing that
      the tool's qualification is unchanged.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] Each new refusal's message names the run, the job or the time,
      and ends with its remedy kind.
- [ ] `jj diff --name-only --from 'trunk()' --to @` shows, under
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
- `read_pull_request(directory)` reads the title, body, head branch and
  every commit message across all pages of `commits.json`. Each of
  these raises `UnreadableSavedEvidenceError`, naming the file:
  - a missing `pull.json` or `commits.json`;
  - a malformed `pull.json`;
  - a malformed `commits.json`.
- `read_log(path)` reads the JSON lines into `ApiRead`s. A line that is
  not an `ApiRead` raises `UnreadableSavedEvidenceError`, naming the
  line number.
- `read_saved_evidence(root, choices)` loads the listings that
  `listing.files` names, the pull request of every `pull_request_evidence`
  entry, and the read log. A file's read is the one succeeded read
  whose `request` names it.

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

- `refuse_earlier_opening_runs` covers the listed push runs of
  `main.yml` whose first attempt time falls from the opening marker's
  `merged_at` up to, but not including, the opening run's attempt time.
  One whose head commit contains the marker raises
  `EarlierOpeningRunError` naming that run. A recording fake port shows
  that:
  - the opening run itself is never asked about, and passes;
  - a run whose head commit does not contain the marker passes;
  - a run created before `merged_at` is never asked about;
  - a pull-request run is never asked about;
  - a head commit the repository lacks raises `UnreadableAncestryError`,
    whose remedy is to fetch `main`.

  Pull-request runs are left out because the marker's own merge creates
  a push run on `main` at `merged_at`. A pull-request run contains the
  marker only once its branch has taken in that merge, after that push
  run was created, so it can never be the earlier run. Its head commit
  may also be absent from any checkout.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_scheduled_run.py`

- `refuse_superseded_scheduled_run`: either of the following raises
  `NotLatestScheduledRunError`, naming the latest such run:
  - a scheduled run that is not the latest `runtime-pin-guard.yml` run
    created before the baseline `main` run's attempt time;
  - a `workflow_dispatch` run that is latest and is not the one chosen.

  A run created at or after the baseline `main` run is passed over.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_contending_runs.py`

For a listed run on a `ci-experiment/` branch, or of a workflow in
`listing.contending_workflows`, whose `[created_at, updated_at]` meets
the window's start to its horizon end:

- with no saved jobs page, `refuse_unsaved_contending_runs` raises
  `UnsavedContendingRunError`;
- with a saved jobs page but absent from `contending_runs`,
  `refuse_unrecorded_contending_runs` raises
  `UnrecordedContendingRunError`.

The same run one second outside that span is not required. A run
created 20 days before the window's start and re-run inside it is
required.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_window_rules.py`

`refuse_unconfirmed_window_rules(choices, window, copied_runs, evidence)`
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
  raise `ApiRequestLimitBreachedError`, naming the window's start and
  the reads.
- A read spanning the boundary of two windows counts in full in both.
- The candidate windows are `[e, e + 60 minutes]` for each read's end
  time `e`.
- Read A spans `[00:00, 00:01]` with 600 requests. Read B spans
  `[01:01, 03:20]` with 401. These raise `ApiRequestLimitBreachedError`,
  because the window `[00:01, 01:01]` meets both. Moving B to start at
  `01:01:01` passes. This is the case that windows `[t − 60, t]` miss.
- Over 200 cases from a seeded `random.Random`, each of up to 20 reads
  with spans of up to 3 hours and counts up to 400, the busiest window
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
- the busiest 60-minute window with its request total.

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
- a listing read before the horizon end (`refuse_stale_listings`);
- a `listing.taken_at` one second early
  (`refuse_misrecorded_listing_time`);
- a listed in-window attempt with no copy
  (`refuse_unfetched_listed_runs`);
- a copied in-window attempt in no list
  (`refuse_unaccounted_listed_runs`);
- an earlier listed push run containing the opening marker
  (`refuse_earlier_opening_runs`);
- a scheduled run older than the latest
  (`refuse_superseded_scheduled_run`);
- a pull-request run in the set with no `pull_request_evidence`
  (`refuse_unattributed_pull_request_runs`);
- a set run's pull request naming `PP-1024`
  (`refuse_improvements_named_in_pull_requests`);
- a listed contending run with no saved jobs page
  (`refuse_unsaved_contending_runs`);
- a saved contending run absent from `contending_runs`
  (`refuse_unrecorded_contending_runs`);
- each of the five window rules, unconfirmed
  (`refuse_unconfirmed_window_rules`);
- a saved listing with no logged read (`refuse_unlogged_evidence`);
- a log line missing from `api_reads` (`refuse_unrecorded_api_reads`);
- a `copy-manifest` read counting one too few
  (`refuse_unfounded_copy_manifest_reads`);
- reads totalling 1,001 in an hour
  (`refuse_api_request_limit_breach`).

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/saved_evidence.py`

Adds the `listings/`, `pull-requests/<n>/` and `reads/api-reads.jsonl`
paths, the request texts of the Locations table, `ListingRequest`, and
the readers above:

- Workflow runs are parsed through `RunAttempt`'s mapping parse, plus
  the head branch, head commit, event, pull-request numbers and
  `updated_at`.
- Pull requests are parsed with strict pydantic models of only the
  fields read.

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

`refuse_superseded_scheduled_run`.

**File**: `tasks/shared/baseline_inventory/contending_runs.py`

`refuse_unsaved_contending_runs` and `refuse_unrecorded_contending_runs`.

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
`names_an_improvement`.

**File**: `tasks/shared/baseline_inventory/read_log_audit.py`

`refuse_unlogged_evidence`, `refuse_unrecorded_api_reads` and
`refuse_unfounded_copy_manifest_reads`. A copy's saved responses are the
`files` its `copy.json` lists.

**File**: `tasks/shared/baseline_inventory/api_budget.py`

`refuse_api_request_limit_breach`. For each read's end time `e`, it sums
the requests of every read whose span meets `[e, e + 60 minutes]`. The
maximum over those `e` is the busiest window. Any window can slide
later, without losing a read, until its start reaches the earliest end
among the reads it meets.

**File**: `tasks/shared/baseline_inventory/verification.py`

Each stage gains this phase's checks in the checks table's order:
`refuse_unvouched_inputs` those marked inputs, and
`refuse_unvouched_runs` those marked runs.

**File**: `tasks/shared/baseline_inventory/errors.py`

Adds `IncompleteListingError`, `UncoveredListingRangeError`,
`StaleListingError`, `UnfetchedListedRunError`,
`UnsavedContendingRunError` and `NotLatestScheduledRunError` (evidence);
`MisrecordedListingTimeError`, `UnaccountedListedRunError`,
`EarlierOpeningRunError`, `UnattributedPullRequestRunError`,
`UnrecordedContendingRunError`, `UnconfirmedWindowRuleError`,
`UnrecordedApiReadError` and `UnfoundedCopyManifestReadError`
(choices); and `ImprovementNamedInPullRequestError`,
`UnloggedEvidenceError` and `ApiRequestLimitBreachedError` (stop).

**File**: `tasks/shared/baseline_inventory/index_document.py`

`INDEX_FORMAT_VERSION` becomes 3. The runs section gains:

- the saved evidence digests (each file's `sha256:`, as `copy_digest`
  takes a directory's);
- the listing slices, with their scopes, dates and read times;
- the derived patterns;
- the busiest window.

**File**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`

`inventory_fixture_runs()` also writes listings, pull requests and the
read log into the fixture root. It does so through the builders
`saved_listing`, `saved_pull_request` and `saved_read_log`, which use
`saved_evidence.py`'s paths and `ListingRequest.render`. The fixture is
written to satisfy every Phase 6 rule:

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
- each pull-request run in the set has `pull_request_evidence` tied to
  it by number and head branch, and none names an improvement;
- every listed contending run meeting the horizon has a saved jobs page
  and is recorded;
- each left-out run's window rule is confirmed by its record, listing
  or pull request;
- no hour holds more than 1,000 requests.

The expected files are regenerated and committed, and an `[index]`
version 3 entry is added.

**File**: `tasks/README.md`

The `##### Baseline inventory` subsection gains the saved evidence
layout under the copies root, and the request text of each saved file's
read. It also states that the task checks the listing, the pull
requests, the window rules, the overlaps, the read log and the request
budget. `TestMeasureNamespaceDocs` asserts the phrases `listings/`,
`reads/api-reads.jsonl` and `1,000 requests`.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "baseline_inventory or MeasureNamespaceDocs"`
      passes.
- [ ] The fixture `--check` command exits 0 with `API requests: 0`.
- [ ] `mise run check` and `mise run` exit 0.

#### Manual Verification

- [ ] Against the real copies root from Phase 3, run a draft choices
      file through the task. It produces the refusals expected of its
      gaps, and each message says exactly what to record and which kind
      of remedy applies.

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
  its commit and time, or unmerged with the time that was checked. Each
  contract fix.
- `the_set`: every attempt the listing shows, from the window's start
  to the cut-off, that qualifies for the baseline and that no window
  rule excludes. The operator does not choose among them.
- `runs_left_out`: every other attempt fetched. Each has its
  `LeftOutReason`: one of the five window rules, or `does-not-qualify`
  when it is left out only because it does not qualify for the
  baseline.
- `api_reads`: `jq -s . "$READ_LOG"`, plus the four PP-1050 fetches
  described in Decision Log D8.
- `listing`: `files` names every listing slice the generator reads,
  `taken_at` is the latest end among their reads in the log, and
  `contending_workflows` names the workflows of step 5.
- `ancestry`: for every run in the set and every run left out for
  `before-opening-marker`, a containment for every marker.
- The remaining fields: `cut_off`, `children_checked` (with each
  improvement's number), `first_improvement_merge` or `null`,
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
  label, a pull request that names an improvement, or a budget breach.
  Raise a bug that blocks PP-1027, as the work item says, or report to
  the coordinator.

Then commit with
`jj commit meta/measurements/PP-1014-baseline-inventory.md meta/measurements/PP-1014-baseline-inventory.json meta/measurements/PP-1014-baseline-inventory-choices.json meta/work/PP-1027-record-the-ci-baseline-inventory.md meta/work/PP-1029-preserve-the-reference-runs-logs.md meta/plans/2026-12-21-PP-1027-record-the-ci-baseline-inventory.md -m "Record the PP-1014 baseline inventory"`.

#### 3. Preservation

- The copies root stays read-only on the operator's machine, with
  `$BASELINE/SHA256SUMS` and the archive in `$ARCHIVE`, until PP-1029's
  baseline part is done.
- PP-1029's work item already names the root (Phase 1). Add to it the
  oldest run's date, and so the deadline, and update its `last_updated`
  and `last_updated_by`.

### Success Criteria

#### Automated Verification

- [ ] `mise run measure:baseline-inventory -- --copies "$COPIES" --check`
      exits 0 with the network off, and prints `API requests: 0`.
- [ ] `read_inventory` of the committed JSON succeeds. PP-1051's task
      tests read it when it exists.
- [ ] `jj diff --name-only -r @-` shows only the three files under
      `meta/measurements/`, PP-1027's and PP-1029's work items, and this
      plan.
- [ ] `shasum -a 256 -c "$BASELINE/SHA256SUMS"` passes from `$COPIES`,
      and `find "$COPIES" -perm -u+w` prints nothing.
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] Walk every PP-1027 acceptance criterion against the committed
      index, ticking each one.
- [ ] Each `main` run in the set states whether it contains PP-1033's
      merge.
- [ ] A fresh clone of the commit, given `$COPIES` and no network,
      regenerates both files byte for byte.
- [ ] The latest archive in `$ARCHIVE` matches `$BASELINE/SHA256SUMS`.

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
- Run accounting, the earliest opening run, the scheduled run, the
  contending runs and the pull-request attribution, over listed runs
  built in the test.
- Each refusal's remedy kind against the checks table.
- Overlaps over spans, at their boundaries.
- Saved-evidence readers and their checks over synthetic files,
  including the error paths.
- The budget over hand-placed reads at window boundaries, the long-span
  case, and a brute-force property test.

### Task tests

- The committed fixture regenerates byte for byte, offline, through the
  real read path, after each phase.
- One case per row of the checks table, so one per separately wired
  check function, plus one per saved-evidence reader and one per window
  rule. Each is built in `tmp_path` with `saved_runs.py` and asserts
  the row's error and remedy kind. The cases are parametrised over the
  table's rows, so a check missing from `verification.py` or
  `regeneration.py` fails a test, even where several checks share an
  error.

### Manual testing steps

1. Point the task at the real copies root with a deliberately incomplete
   choices file, and read each refusal.
2. Turn the network off and run `--check` against the committed files.
3. Change one byte of a saved listing in a scratch copy of the root.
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

## Migration Notes

- Choices v1 documents are refused. None is committed outside PP-1051's
  fixture, which Phase 4 migrates.
- The `[inventory]` format digest is unchanged throughout, so PP-1049's
  reading of the JSON is unaffected.

## References

- Work item: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`
- Research: `meta/research/codebase/2026-12-21-PP-1027-recording-the-ci-baseline-inventory.md`
- Review: `meta/reviews/plans/2026-12-21-PP-1027-record-the-ci-baseline-inventory-review-1.md`
- PP-1051 plan (read-only, `workspaces/pp-1051`):
  `meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
- PP-1050 plan: `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- PP-1049 work item (in `workspaces/pp-1049`):
  `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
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
  every window it meets, so the bounds are conservative.
- **Cost**: these four reads are bounds, not measurements, and say so in
  `detail`. They are the only `api_reads` entries not in the read log.
  The generator accepts a `copy-manifest` read only for a copy with no
  logged fetch, at most once per copy, and only when its count is the
  copy's listed files plus 2.

### D9: Every left-out run records why, and a run left out as `does-not-qualify` must not qualify

- **Decided in**: plan (amended in review 3)
- **Status**: active
- **Alternatives**: a free-text `window_rule`; a null rule meaning "does
  not qualify".
- **Why**: the operator does not choose among qualifying runs.
  `LeftOutReason` names every reason as a member: the five window rules
  and `does-not-qualify`. The generator refuses a qualifying run left
  out as `does-not-qualify`, and confirms every window rule. A null
  would have carried that meaning silently.
- **Cost**: none.

### D10: An unmerged ancestry marker has a standing, not a placeholder commit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave PP-1033's marker out while it is unmerged.
- **Why**: each `main` run must say whether it contains PP-1033's
  merge. An unmerged standing, with when it was checked, says "no" for
  every run and cannot be recorded as "yes". The discriminator is named
  `standing`, as in the codebase's other present-or-absent readings.
- **Cost**: none.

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
  rename.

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

### D20: Experiment, probe and harness runs are named contending runs

- **Decided in**: plan (review 3)
- **Status**: active
- **Alternatives**: `ExperimentRun`, as PP-1051's `OverlapKind` became.
- **Why**: the three kinds share one reason to be recorded: they ran
  beside the set and contended for runners and the API. `ExperimentRun`
  already names the harness's own runs in `tasks/ci_experiment/`.
- **Cost**: the evidence directory is `contending-runs/`, and the
  choices field is `contending_runs`.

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
