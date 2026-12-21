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
last_updated: "2026-12-21T14:03:47+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Record the CI Baseline Inventory Implementation Plan

## Overview

PP-1027 records the PP-1014 baseline inventory: it chooses and fetches
the runs, writes the operator's recorded choices, runs PP-1051's
`measure:baseline-inventory` over the saved copies, and commits the
three files under `meta/measurements/`.

The research found that recording cannot meet the work item with
PP-1051's generator as it is planned. Its recorded choices hold several
required facts only as free text or not at all, the tool's macOS rule is
looser than the work item's, and nothing checks the listing, the window,
the request budget or the scheduled run's choice. The coordinator settled
those questions (see Decision Log D1 to D3). So this plan does two kinds
of work:

1. **Operator work that can start now**: amend the work items, gather one
   read-only copies root holding PP-1050's four evidence copies, list the
   window, save the listing and pull-request evidence verbatim, and fetch
   every named run once.
2. **Code that waits for PP-1051 to merge**: a format version 2 of the
   recorded choices, and generator checks that refuse what the inventory
   cannot vouch for. Then the real recording and the commit.

## Current State Analysis

- `measure:ci-run` (PP-1020) saves a run's copy under
  `.accelerator-measure/ci/<run-id>/attempt-<n>/` and builds its record
  (`tasks/measure.py:3957-4024`). A non-default `--copies` root is read
  only (`tasks/shared/ci_timing/read_path.py:19-25`). It prints only
  `API requests: <n>`, with no times.
- A provisional copy, taken while `Approve release` waits, is replaced
  whole by any later online read once the run settles
  (`tasks/shared/ci_timing/run_copy.py:402-435`). Every green `main` run
  waits on that approval, so every `main` copy is provisional when
  fetched.
- PP-1050 qualifies a `main` run on its prerelease's needs closure
  (`tasks/shared/ci_timing/qualification.py:85-97`). Its CPU rule applies
  only to judged jobs whose OS reads `macos`
  (`qualification.py:100-128`, `reading.py:53-64`); `macos-15-intel`
  reads as `macos-intel` and is exempt.
- PP-1050's four evidence copies, `50686327383`, `50708091811`,
  `50710528049` and `50716900970`, sit read-only (`0555`/`0444`) in
  `~/.local/share/accelerator/ci-copies/`, with a `SHA256SUMS` of 129
  lines over every file but `record.json`. Each qualifies offline under
  today's tool, has a green `check-measure-harness`, and ran every
  `macos-latest` job on 3 CPUs. Each copy's `copy.json` records
  `taken_awaiting_approval: true`.
- PP-1051 (in `workspaces/pp-1051`, not merged) has committed Phases 1–4:
  the shared module, single-set figures, the recorded choices
  (`tasks/shared/baseline_inventory/choices.py`, format version 1),
  copy digests, ancestry, jobs and checks. Phase 5 is in progress; Phases
  6–8 (figures, assembly and the index, the task and its fixture) are
  not started.
- PP-1051's `RecordedChoices` v1 lacks: an API read's end time and
  request count; an overlapping run's attempt and span; the listing
  time; an unmerged ancestry marker; structured pull-request patterns.
  `LeftOutRun.window_rule` is required even for a run left out only for
  the tool's reasons.
- No tool lists runs, checks a run's workflow, checks the window, or
  checks the request budget.
- PP-1049's updates asked by PP-1027's Dependencies are already in
  PP-1049's work item in `workspaces/pp-1049` (lane and check source
  runs, the `runtime-pin-guard.yml` run, not-run markers, PP-1050).
  PP-1029's work item does not yet mention the baseline runs.

## Desired End State

- `meta/measurements/` holds `PP-1014-baseline-inventory.md`,
  `PP-1014-baseline-inventory.json` and
  `PP-1014-baseline-inventory-choices.json` (format version 2), exactly
  as `measure:baseline-inventory` wrote them.
- `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check`
  exits 0, offline, printing `API requests: 0`.
- The generator refuses, with a named error, a recorded choices document
  or copies root that breaks any rule this plan lists under "Checks the
  generator makes".
- The copies root is read-only on disk, with a `SHA256SUMS`, and PP-1029's
  work item names it in its scope.
- `mise run` exits 0.

### Key Discoveries

- Copy digests exclude `record.json`
  (`workspaces/pp-1051/tasks/shared/baseline_inventory/copy_digest.py:4`),
  so copying a copy, or re-reading it offline, keeps its digest.
- `CopySource.saved_attempts` looks only under `<root>/<run-id>/`
  (`tasks/shared/ci_timing/copy_source.py:24-35`), so evidence
  directories beside the run directories in the same root do not
  disturb it.
- `CiRunRecord` carries `workflow_path`, `head_sha`, `event`,
  `created_at` and `attempt_started_at`
  (`tasks/shared/ci_timing/record.py:310-326`). `JobRecord` carries `os`,
  `runner_labels` and `cpu_count` (`record.py:230-256`), but no job
  completion time; that is in the copy's jobs page.
- PP-1051's index renders the recorded choices (its plan, Phase 7), and
  its `format-digests.toml` pins the fixture index's digest per
  `INDEX_FORMAT_VERSION` (its plan, Phase 8). Any change to the index
  bumps that version and adds an entry.
- PP-1051 Decision Log D19 cross-checks the choices in their model;
  D22 trusts a recorded ancestry when a commit is absent.
- The evidence copies' modification times are the moments PP-1050's
  script copied them, immediately after each fetch:
  `09:41:04`, `09:41:44`, `09:42:22` and `09:43:02` UTC on 2026-12-21.
  Their copies hold 29, 32, 32 and 32 saved responses.

## What We're NOT Doing

- Changing PP-1051's in-flight plan or its workspace. The v2 change lands
  in PP-1027's branch after PP-1051 merges.
- Changing the CI timing tool's qualification
  (`tasks/shared/ci_timing/qualification.py`). The stricter macOS rule
  lives in the inventory path only.
- Fetching the four evidence runs online, re-reading them online, or
  modifying `~/.local/share/accelerator/ci-copies/`.
- Approving, rejecting or cancelling a release approval, or running a
  release job.
- A tool that lists runs. The listing is a documented procedure whose
  saved output the generator checks (Decision Log D6).
- PP-1049's check, or editing PP-1049's work item here; its updates are
  in its own branch.
- Preserving copies beyond the operator's machine; PP-1029 does that.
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
| 5. Baseline qualification, window and workflow checks | yes |
| 6. Listing, pull-request, overlap and budget checks | yes |
| 7. Record and commit the inventory | yes (and Phases 1–6) |

Phases 4–6 change `tasks/shared/baseline_inventory/` and PP-1051's
fixture, which exist only once PP-1051 merges. Each is a self-contained
change with `mise run` green, so each can merge on its own.

Phase 3 can be repeated. If a PP-1045 contract fix resets the window
(work item, "The runs"), the operator repeats Phase 3 from the new start.

### Locations

```
BASELINE=~/.local/share/accelerator/pp-1014-baseline
COPIES=$BASELINE/copies              # the one copies root the generator reads
$COPIES/<run-id>/attempt-<n>/        # run copies, PP-1020's copy.json layout
$COPIES/listings/<name>.json         # saved listing pages, verbatim
$COPIES/pull-requests/<n>/pull.json  # saved pull request, verbatim
$COPIES/pull-requests/<n>/commits.json
$COPIES/experiment-runs/<run-id>/attempt-<n>/jobs.json
$BASELINE/api-reads.jsonl            # the operator's read log, transcribed into the choices
```

New fetches land in the workspace's `.accelerator-measure/ci/`, the only
root `measure:ci-run` writes. Each is copied into `$COPIES` straight
after its one fetch and never read online again.

### Checks the generator makes

Each refusal is a `CiTimingRefusedError` subclass whose message names the
run, file or read, and ends `; <remedy>`.

| Rule | Error | Phase |
|---|---|---|
| Choices are format version 2 and well formed | `UnreadableRecordedChoicesError` | 4 |
| An unmerged marker is never recorded as contained | `IncompleteRecordedChoicesError` | 4 |
| Every run in the set records every marker | `IncompleteRecordedChoicesError` | 4 |
| Every run in the set qualifies, and ran every `macos` job on 3 CPUs | `UnqualifiedRunInSetError` | 5 |
| A run left out with no window rule does not qualify for the baseline | `IncompleteRecordedChoicesError` | 5 |
| Every `Main` run named is a `main.yml` run, and the scheduled run a `runtime-pin-guard.yml` run | `RunOfAnotherWorkflowError` | 5 |
| Every run in the set contains the window's opening marker, started before the first improvement merge, and the cut-off is the latest attempt time in the set | `RunOutsideTheWindowError` | 5 |
| Every run in the set ran on the baseline commit's runner labels | `RunnerLabelsChangedError` | 5 |
| Every listed `Main` attempt from the window's start to the cut-off is accounted for | `UnaccountedListedRunError` | 6 |
| The scheduled run is the latest listed before the baseline `main` run | `NotTheLatestScheduledRunError` | 6 |
| No saved pull request, branch or commit message names an improvement | `PullRequestNamesAnImprovementError` | 6 |
| Every listed experiment, probe or harness run is recorded, with the span its jobs page gives | `UnrecordedExperimentRunError` | 6 |
| Every copy with a digest has a succeeded fetch naming it | `UnfetchedCopyError` | 6 |
| No 60-minute window holds more than 1,000 requests | `ApiBudgetExceededError` | 6 |

---

## Phase 1: Amend the work items

### Overview

Bring PP-1027's text into line with Decision Log D1–D3, and make the
update PP-1027's Dependencies asks of PP-1029. Documents only.

### Changes Required

#### 1. PP-1027

**File**: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`

- **Qualifying run** (Context): replace "every macOS job in the run,
  judged or not, ran on a 3-CPU runner" with "every `macos-latest` job
  in the run that ran, judged or not, ran on a 3-CPU runner. The Intel
  runner class (`macos-15-intel`, the `macos-intel` smoke job, fixed at
  4 CPUs) is outside this rule. The tool's own qualification applies the
  rule to judged jobs only; the inventory generator applies it to every
  `macos-latest` job and refuses a run in the set that breaks it."
- "A run with a macOS job on 5 CPUs" becomes "a run with a
  `macos-latest` job on other than 3 CPUs".
- **Recording**: replace "adds no code" with "adds no code beyond the
  recorded choices' format version 2 and the generator's checks over the
  copies, which this item makes once PP-1051 has merged".
- The criterion that lists what the change touches adds
  `tasks/shared/baseline_inventory/`, PP-1051's fixture under
  `tests/unit/tasks/fixtures/baseline-inventory/`, and the tests under
  `tests/unit/tasks/shared/baseline_inventory/`.
- The API-read criterion: the reads include each saved listing page,
  pull request and experiment jobs page, and the four PP-1050 fetches as
  recorded under Decision Log D8.
- Open Questions: add the three coordinator decisions, dated 2026-12-21.
- `last_updated` and `last_updated_by` updated.

#### 2. PP-1029

**File**: `meta/work/PP-1029-preserve-the-reference-runs-logs.md`

- Requirements gain: "Cover every run PP-1027's inventory names (the
  set, the runs left out and the `runtime-pin-guard.yml` run) and the
  saved listings, pull requests and experiment jobs pages beside them,
  in the copies root PP-1027's index names, keeping their digests. The
  deadline is set by the oldest run named, about 90 days after it."
- `relates_to` gains `work-item:PP-1027`.

### Success Criteria

#### Automated Verification

- [ ] `accelerator corpus frontmatter validate --file meta/work/PP-1027-record-the-ci-baseline-inventory.md`
      exits 0, and the same for PP-1029's file.
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] The PP-1027 text reads consistently: no remaining "every macOS
      job" without the Intel exclusion, and no remaining "adds no code"
      without the stated exception.
- [ ] PP-1049's work item in `workspaces/pp-1049` holds the updates
      PP-1027's Dependencies asks of it; if not, report to the
      coordinator rather than editing it here.

---

## Phase 2: Gather the copies root with the evidence copies

### Overview

Create the one copies root and copy PP-1050's four evidence copies into
it, fixing their digests now. No repository change.

### Changes Required

```bash
BASELINE=~/.local/share/accelerator/pp-1014-baseline
COPIES=$BASELINE/copies
EVIDENCE=~/.local/share/accelerator/ci-copies
(cd "$EVIDENCE" && shasum -a 256 SHA256SUMS)
mkdir -p "$COPIES"
for run in 50686327383 50708091811 50710528049 50716900970; do
  cp -R "$EVIDENCE/$run" "$COPIES/"
done
cp "$EVIDENCE/SHA256SUMS" "$BASELINE/evidence-SHA256SUMS"
(cd "$COPIES" && shasum -a 256 -c "$BASELINE/evidence-SHA256SUMS")
chmod -R a-w "$COPIES"
```

The first line must print
`ddf30127ccb0fec93a89487ff2e2381ac4313ec2c47a8c1f0b7258c62c300a45`, the
digest of PP-1050's `SHA256SUMS` as this plan was written (Decision Log
D3). If it does not, stop and report to the coordinator.

The originals are only read. No `measure:ci-run` is ever pointed at
these four runs without `--offline`, in any root: an online read would
replace a provisional copy once its approval resolves, changing its
digest, and the inventory must keep the digests fixed here.

### Success Criteria

#### Automated Verification

- [ ] `shasum -a 256 -c` over `evidence-SHA256SUMS` passes from `$COPIES`
      for all 129 files.
- [ ] For each of the four runs,
      `mise run measure:ci-run -- <run>/1 --offline --copies "$COPIES" --record "$SCRATCH/<run>.json"`
      prints `API requests: 0`, and the record's qualification is
      `{"qualifying": true, "reasons": []}`.
- [ ] `find "$COPIES" -perm -u+w` prints nothing.

#### Manual Verification

- [ ] `~/.local/share/accelerator/ci-copies/` is unchanged: its
      `SHA256SUMS` digest is still the one above and its modes are still
      read-only.

---

## Phase 3: List the window, save the evidence and fetch every named run

### Overview

The operator's procedure, run before or after PP-1051 merges. It saves
every GitHub answer the generator will check, verbatim, and logs every
read with its start, end and request count. No repository change.

### The read log

Every read, failed ones included, appends one JSON line to
`$BASELINE/api-reads.jsonl`, through this shell function, which times
the command and records the count it was given:

```bash
log_read() {
  local request=$1 count_source=$2 started ended status count fetched=$3
  shift 3
  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  "$@" 2> "$BASELINE/last-stderr"; status=$?
  cat "$BASELINE/last-stderr" >&2
  ended=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  case $count_source in
    tool) count=$(sed -n 's/^API requests: //p' "$BASELINE/last-stderr") ;;
    pages) count=$(jq length "$BASELINE/last-output") ;;
    one) count=1 ;;
  esac
  jq -nc --arg s "$started" --arg e "$ended" --arg r "$request" \
    --argjson c "${count:-null}" --arg f "$fetched" --argjson x "$status" \
    '{started_at:$s, ended_at:$e, request:$r, requests_made:$c,
      fetched:($f|select(.!="")), outcome:(if $x==0 then "succeeded" else "failed" end)}' \
    >> "$BASELINE/api-reads.jsonl"
  return $status
}
```

A listing read whose page count is unknown because it failed is logged
with the rate-limit use before and after it, read from
`gh api rate_limit` (which costs no request), as its count.

### Budget

- Keep each hour's reads under 800 requests, leaving headroom below the
  1,000 budget for the epic's other readers (PP-1029, PP-1046, PP-1043,
  PP-1015's harness), whose fetches the operator schedules around.
- A completed pull-request run costs about 4 requests, a provisional
  `main` run about 30, and each listing page, pull request and jobs page
  one. Fetch in batches, and sum the log's last 60 minutes before each
  batch.

### Steps

1. **Children checked.** List PP-1014's children from `meta/work/`
   (parent `work-item:PP-1014`), with each improvement's bracket number
   from the epic, and record when. An improvement whose work item is
   not `done` and has no pull request has not merged. For any that has a
   merged pull request, read its merge commit and `merged_at` with
   `gh api repos/atomicinnovation/accelerator/pulls/<n>`, logged with
   `one`; the earliest is the first improvement merge.
2. **Choose the cut-off.** Wait until at least 5 qualifying `main`
   attempts and 5 qualifying pull-request attempts exist, every
   `macos-latest` job of each on 3 CPUs, with every attempt up to then
   settled (completed, or waiting with no other job running).
3. **Listings**, each saved with `--paginate --slurp` to
   `$COPIES/listings/`:
   - `main-runs.json`: `actions/workflows/main.yml/runs?created=>=<window start date>&per_page=100`;
   - `all-runs.json`: `actions/runs?created=>=<window start date>&per_page=100`;
   - `runtime-pin-guard-runs.json`: `actions/workflows/runtime-pin-guard.yml/runs?created=>=<window start date minus 2 days>&per_page=100`.

   Each through
   `log_read "<listing name>" pages "" sh -c 'gh api --paginate --slurp "<path>" | tee "$BASELINE/last-output" > "$COPIES/listings/<name>.json"'`.
   The listing time is the end time of the last of the three.
4. **Pull requests.** For each pull-request run in the window, save
   `repos/atomicinnovation/accelerator/pulls/<n>` to
   `$COPIES/pull-requests/<n>/pull.json` (logged with `one`) and
   `pulls/<n>/commits?per_page=100`, with `--paginate --slurp`, to
   `commits.json` (logged with `pages`).
5. **Experiment, probe and harness runs.** From `all-runs.json`, every
   run on a `ci-experiment/` branch and every run of a workflow PP-1043,
   PP-1015's harness or PP-1034 added. For each attempt of each, save
   `actions/runs/<id>/attempts/<n>/jobs?per_page=100` to
   `$COPIES/experiment-runs/<id>/attempt-<n>/jobs.json`.
6. **Fetch every named run once.** For every `Main` attempt the listing
   shows from the window's start to the cut-off, except the four
   evidence runs, and for the `runtime-pin-guard.yml` run:
   ```bash
   log_read "measure:ci-run <id>/<n>" tool "<id>/<n>" \
     mise run measure:ci-run -- <id>/<n>
   cp -R .accelerator-measure/ci/<id>/attempt-<n> "$COPIES/<id>/"
   chmod -R a-w "$COPIES/<id>/attempt-<n>"
   ```
   Always name the attempt. Never read a run again online once its copy
   is in `$COPIES`.
7. **The scheduled run.** Choose the latest `runtime-pin-guard.yml` run
   in `runtime-pin-guard-runs.json` created before the latest `main`
   attempt in the set whose `check-measure-harness` succeeded (the
   baseline `main` run PP-1051 derives). If the generator later derives
   another baseline, it names the run to use instead (Phase 6's
   `NotTheLatestScheduledRunError`).
8. **Seal the root.** `(cd "$COPIES" && find . -type f ! -name record.json ! -name SHA256SUMS -print0 | sort -z | xargs -0 shasum -a 256) > "$BASELINE/SHA256SUMS"`.
9. **Lane contract.** For every `main` attempt in the set, read its record
   and confirm no lane reports its identities as not reported. A break in
   the run that will be a lane source run is raised as a bug and added
   to PP-1027's `blocked_by`; recording waits for its fix, and the
   window restarts from the fix's merge.

### Success Criteria

#### Automated Verification

- [ ] Every line of `api-reads.jsonl` parses with `jq` and has a
      non-null `requests_made`.
- [ ] For every directory `$COPIES/<id>/attempt-<n>/`, the log holds a
      succeeded read whose `fetched` is `<id>/<n>`, apart from the four
      evidence runs.
- [ ] `shasum -a 256 -c "$BASELINE/SHA256SUMS"` passes from `$COPIES`.

#### Manual Verification

- [ ] No hour of the log exceeds 800 requests.
- [ ] Each listing's last page holds fewer than 100 runs, so nothing was
      cut off.
- [ ] Every attempt the `main-runs.json` listing shows up to the cut-off
      has a copy in `$COPIES`.

---

## Phase 4: Recorded choices format version 2

**Waits for PP-1051 to merge.**

### Overview

Extend `RecordedChoices` to `format_version: 2` so that it holds every
fact PP-1027 requires machine-readably, migrate PP-1051's fixture, and
render the new facts in the index.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py`

- A full v2 document round-trips, holding every field below.
- `format_version: 1` and `3` each raise
  `UnreadableRecordedChoicesError`; `get_args` of the annotation is
  `(2,)`.
- An `ApiRead` whose `ended_at` precedes its `started_at`, or whose
  `requests_made` is negative, raises `UnreadableRecordedChoicesError`.
- An `ApiRead` whose `fetched` names a run in no list raises
  `IncompleteRecordedChoicesError`, naming it.
- An unmerged marker recorded `contained: true` for any run raises
  `IncompleteRecordedChoicesError`, naming the run and marker.
- A run in the set that records no containment for one of the markers
  raises `IncompleteRecordedChoicesError`, naming both.
- A window opened by a marker that `ancestry_markers` does not list, or
  by a run in no list, raises `IncompleteRecordedChoicesError`.
- An experiment run whose span ends before it starts raises
  `UnreadableRecordedChoicesError`.
- Pull-request evidence with no patterns raises
  `UnreadableRecordedChoicesError`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_ancestry.py`

- An unmerged marker is never asked of the repository; a recording fake
  port asserts that `is_ancestor` is not called for it.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_assembly.py`

- The index shows each API read's start, end, request count and the run
  it fetched; the listing time beside the cut-off; each experiment run
  with its attempt, kind and span; an unmerged PP-1033 as "not merged by
  the cut-off, checked <time>"; each pull-request run's patterns
  searched; and the window's opening run and marker.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`

- The fixture regenerates byte for byte with the v2 choices.
- `format-digests.toml` gains `[index]` version 2; the `[inventory]`
  entry is unchanged, which shows the JSON's shape did not change.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/choices.py`

```python
CHOICES_FORMAT_VERSION: Final = 2


class TimeSpan(RecordModel):
    started_at: datetime
    ended_at: datetime


@unique
class RequestCountSource(StrEnum):
    TOOL = "tool"
    PAGES = "pages"
    RATE_LIMIT = "rate-limit"
    COPY_MANIFEST = "copy-manifest"


class ApiRead(RecordModel):
    span: TimeSpan
    request: str
    outcome: ApiReadOutcome
    requests_made: NonNegativeInt
    counted_by: RequestCountSource
    fetched: AttemptId | None
    detail: str | None


class LeftOutRun(RecordModel):
    run: AttemptId
    window_rule: str | None


class ExperimentRun(RecordModel):
    run: AttemptId
    kind: OverlapKind
    span: TimeSpan


class PullRequestEvidence(RecordModel):
    run: AttemptId
    pull_request: PositiveInt
    patterns_searched: tuple[NonEmptyStr, ...]  # at least one
    evidence: str


class MergedMarker(RecordModel):
    state: Literal["merged"] = "merged"
    commit: CommitSha
    merged_at: datetime


class UnmergedMarker(RecordModel):
    state: Literal["unmerged"] = "unmerged"
    checked_at: datetime


class AncestryMarker(RecordModel):
    name: str
    merge: Annotated[
        MergedMarker | UnmergedMarker, Field(discriminator="state")
    ]


class Window(RecordModel):
    opened_by: AttemptId
    opening_marker: str


class Listing(RecordModel):
    taken_at: datetime
    experiment_workflows: tuple[str, ...]


class RecordedChoices(RecordModel):
    format_version: Literal[2] = CHOICES_FORMAT_VERSION
    repository: str
    window: Window
    the_set: tuple[AttemptId, ...]
    runs_left_out: tuple[LeftOutRun, ...]
    runtime_pin_guard_run: AttemptId
    cut_off: datetime
    listing: Listing
    first_improvement_merge: ImprovementMerge | None
    children_checked: ChildrenChecked
    api_reads: tuple[ApiRead, ...]
    pull_request_evidence: tuple[PullRequestEvidence, ...]
    contract_fixes: tuple[ContractFix, ...]
    contract_bugs: tuple[ContractBug, ...]
    experiment_runs: tuple[ExperimentRun, ...]
    ancestry_markers: tuple[AncestryMarker, ...]
    ancestry: tuple[RunAncestry, ...]
```

- `overlaps` is gone: which experiment runs overlapped a run in the set
  is derived from spans (Decision Log D7). `ChildrenChecked` gains
  `improvements: tuple[Improvement, ...]` where `Improvement` holds
  `item` and `number`, the bracket number in the epic, so the patterns
  can be derived in Phase 6.
- The model validator adds the cross-checks the tests name, beside
  D19's existing ones.

**File**: `tasks/shared/baseline_inventory/ancestry.py`

`_confirm_containment` passes over an `UnmergedMarker`; the model has
already refused it recorded as contained.

**File**: `tasks/shared/baseline_inventory/index_document.py`

`INDEX_FORMAT_VERSION` becomes 2. The runs section renders the new facts
where the old ones were, and an "Experiment, probe and harness runs"
table with each run's attempt, kind and span. A run in the set's
overlaps are those experiment runs whose span meets its own span, read
from its copy's jobs page: from the attempt's time to the latest
`completed_at` any job reports.

**Fixture**: `tests/unit/tasks/fixtures/baseline-inventory/choices.json`
is rewritten to v2, with an unmerged PP-1033 marker, a read counted by
each source, and one experiment run overlapping one run of the set. The
expected files are regenerated by running the task with `--output`
pointing at `expected/`, inspected, and committed.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "baseline_inventory"` passes.
- [ ] `mise run measure:baseline-inventory -- --copies tests/unit/tasks/fixtures/baseline-inventory/copies --choices tests/unit/tasks/fixtures/baseline-inventory/choices.json --output tests/unit/tasks/fixtures/baseline-inventory/expected --check`
      exits 0 and prints `API requests: 0`.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] A hand-written v2 document is no harder to edit than v1, and each
      new refusal's message names what to correct.
- [ ] The fixture index shows the unmerged marker, the read spans and
      the experiment run's overlap in a Markdown preview.

---

## Phase 5: Baseline qualification, window and workflow checks

**Waits for PP-1051 to merge.**

### Overview

Checks over the copies that need no saved listing: the stricter macOS
rule, runs left out without a window rule, workflow paths, the window,
and runner labels.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_qualification.py`

Over records built with `doubles.py`:

- A run the tool qualifies, whose judged jobs ran on 3 CPUs but whose
  unjudged `check-measure-harness (macos-latest)` ran on 5, does not
  qualify for the baseline, naming that job and its count.
- A `macos` job whose CPU count is not reported does not qualify the
  run, with the record's reason.
- A `macos-intel` job on 4 CPUs leaves the run qualifying.
- A `macos` job that did not run is passed over.
- A run the tool does not qualify does not qualify for the baseline,
  with the tool's reasons.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_window.py`

- A run in the set whose ancestry records the opening marker as not
  contained raises `RunOutsideTheWindowError`.
- A run in the set whose attempt time is at or after
  `first_improvement_merge.merged_at` raises `RunOutsideTheWindowError`.
- A cut-off other than the latest attempt time in the set raises
  `RunOutsideTheWindowError`, naming both times.
- A `Main` run whose `workflow_path` is not `.github/workflows/main.yml`,
  and a scheduled run whose path is not
  `.github/workflows/runtime-pin-guard.yml`, each raise
  `RunOfAnotherWorkflowError`.
- A run in the set whose workflow text gives any job a `runs-on:`
  different from the baseline `main` run's raises
  `RunnerLabelsChangedError`, naming the run, job and both labels.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py`

Built with `saved_runs.py` in `tmp_path`, each exiting 1 with its error:

- a `main` run in the set with a 5-CPU unjudged `macos-latest` job
  (`UnqualifiedRunInSetError`);
- the same run left out with no window rule succeeds, and appears in the
  index's `macOS on 5 CPUs` section;
- a qualifying run left out with no window rule
  (`IncompleteRecordedChoicesError`);
- a `runtime-pin-guard.yml` run named in the set
  (`RunOfAnotherWorkflowError`).

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/baseline_qualification.py`

```python
BASELINE_MACOS_CPUS: Final = QUALIFYING_MACOS_CPUS


@dataclass(frozen=True, slots=True)
class BaselineQualification:
    tool_reasons: tuple[NonQualifyingReason, ...]
    macos_jobs_off_three_cpus: tuple[OffThreeCpuJob, ...]

    @property
    def qualifies(self) -> bool: ...


def baseline_qualification(record: CiRunRecord) -> BaselineQualification: ...
def refuse_unqualified_runs_in_the_set(...) -> None: ...
def refuse_qualifying_runs_left_out_without_a_rule(...) -> None: ...
```

PP-1051's D14 check calls `refuse_unqualified_runs_in_the_set` in place
of reading `record.qualification` alone. D20's `macOS on <n> CPUs`
section reads `macos_jobs_off_three_cpus`, so a job outside the tool's
judged set appears there too.

**File**: `tasks/shared/baseline_inventory/window.py`

`refuse_runs_outside_the_window(choices, records)`,
`refuse_runs_of_another_workflow(choices, records)` and
`refuse_changed_runner_labels(baseline_workflow, set_workflows)`, the
last comparing each job key's raw `runs-on:` through
`workflow_jobs.py`'s reading.

**File**: `tasks/shared/baseline_inventory/errors.py`

Adds `RunOfAnotherWorkflowError`, `RunOutsideTheWindowError` and
`RunnerLabelsChangedError`.

**File**: `tasks/shared/baseline_inventory/regeneration.py`

`inventory_files` runs the new checks after reading the records and
before assembly.

The committed fixture is unchanged: the unjudged 5-CPU case lives only
in the `tmp_path` task tests above, so the expected index, and
`INDEX_FORMAT_VERSION`, stay as Phase 4 left them.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "baseline_inventory"` passes.
- [ ] `mise run test:unit:tasks --filter ci_timing` passes, showing the
      tool's qualification is unchanged.
- [ ] `mise run build-system:check` and `mise run` exit 0.

#### Manual Verification

- [ ] Each new refusal's message names the run, the job or time, and
      what the operator should do.
- [ ] `jj diff --name-only` shows no change under
      `tasks/shared/ci_timing/`.

---

## Phase 6: Listing, pull-request, overlap and budget checks

**Waits for PP-1051 to merge.**

### Overview

Read the saved listings, pull requests and experiment jobs pages from
the copies root, and check the facts the choices record against them.
Check the request budget and that every copy was fetched.

### Changes Required

#### 1. Tests (red)

**File**: `tests/unit/tasks/shared/baseline_inventory/test_saved_evidence.py`

- `listed_runs(path)` reads a slurped listing (a list of pages, each with
  `workflow_runs`) into `ListedRun`s with id, latest attempt, workflow
  path, branch, event, `created_at` and `run_started_at`. A file that is
  not such a listing raises `UnreadableSavedEvidenceError`, naming it.
- `saved_pull_request(directory)` reads title, body, head branch and
  commit messages.
- `experiment_span(path)` reads a jobs page into the span from the
  earliest `created_at` to the latest `completed_at`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_listing_checks.py`

- A listed `main.yml` run created between the window's opening run and
  the cut-off, one of whose attempts is in no list, raises
  `UnaccountedListedRunError`, naming `<run-id>/<attempt>`. Attempts
  below the latest are each required; the latest is required when its
  `run_started_at` is at or before the cut-off.
- A listing taken before the cut-off raises
  `UnaccountedListedRunError`.
- A scheduled run that is not the latest `runtime-pin-guard.yml` run
  created before the baseline `main` run's attempt time raises
  `NotTheLatestScheduledRunError`, naming the latest.
- A listed run on a `ci-experiment/` branch, or of a workflow in
  `listing.experiment_workflows`, whose `[created_at, updated_at]` meets
  the window and that `experiment_runs` does not record, raises
  `UnrecordedExperimentRunError`; so does a recorded span that differs
  from its saved jobs page's.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_pull_request_checks.py`

- The patterns are derived from `children_checked.improvements`, other
  than [1] and [2]: `PP-NNNN` and `[n]`, matched case-insensitively.
- A saved pull request whose title, body, branch or any commit message
  matches raises `PullRequestNamesAnImprovementError`, naming the run,
  the source and the pattern.
- Recorded `patterns_searched` that differ from the derived patterns
  raise `IncompleteRecordedChoicesError`.
- A pull-request run with no saved pull request raises
  `UnreadableSavedEvidenceError`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_api_budget.py`

- Reads totalling 1,000 within 60 minutes pass; 1,001 raise
  `ApiBudgetExceededError`, naming the window's start and the reads.
- A read spanning the boundary of two windows counts in full in both.
- The busiest window is found among the windows `[t - 60 minutes, t]`
  for each read's end time `t`; a test with reads placed one second
  either side of a boundary confirms there is no off-by-one.
- A copy whose run has no succeeded read with `fetched` naming it raises
  `UnfetchedCopyError`.

**File**: `tests/unit/tasks/shared/baseline_inventory/test_assembly.py`

- The index lists the saved evidence files with their digests, the
  derived patterns per pull-request run, and the busiest 60-minute
  window with its request total.

#### 2. Code (green)

**File**: `tasks/shared/baseline_inventory/saved_evidence.py`

The readers above, over `<copies>/listings/`,
`<copies>/pull-requests/<n>/` and
`<copies>/experiment-runs/<id>/attempt-<n>/`, each parsed with strict
pydantic models of only the fields read.

**File**: `tasks/shared/baseline_inventory/listing_checks.py`,
`pull_request_checks.py`, `api_budget.py`

The checks above. The budget check is: for each read's end time `t`,
the requests of every read whose span meets `[t - 60 minutes, t]`; the
maximum over those `t` is the busiest window, since a window can always
slide later to the next end time without losing a read.

**File**: `tasks/shared/baseline_inventory/errors.py`

Adds `UnreadableSavedEvidenceError`, `UnaccountedListedRunError`,
`NotTheLatestScheduledRunError`, `PullRequestNamesAnImprovementError`,
`UnrecordedExperimentRunError`, `UnfetchedCopyError` and
`ApiBudgetExceededError`.

**File**: `tasks/shared/baseline_inventory/index_document.py`

`INDEX_FORMAT_VERSION` becomes 3; the runs section gains the saved
evidence digests (each file's `sha256:`, as `copy_digest` takes a
directory's) and the busiest window.

**File**: `tests/unit/tasks/shared/baseline_inventory/saved_runs.py`

`inventory_fixture_runs()` also writes listings, pull requests and one
experiment run's jobs page into the fixture root, through builders
`saved_listing`, `saved_pull_request` and `saved_experiment_jobs`.
Expected files regenerated and committed; `[index]` version 3 entry
added.

**File**: `tasks/README.md`

The `##### Baseline inventory` subsection gains the saved evidence
layout under the copies root, and that the task checks the listing, the
pull requests, the overlaps and the request budget.
`TestMeasureNamespaceDocs` asserts the phrases `listings/` and
`1,000 requests`.

### Success Criteria

#### Automated Verification

- [ ] `mise run test:unit:tasks --filter "baseline_inventory or MeasureNamespaceDocs"`
      passes.
- [ ] The fixture `--check` command exits 0 with `API requests: 0`.
- [ ] `mise run check` and `mise run` exit 0.

#### Manual Verification

- [ ] Against the real copies root from Phase 3, a draft choices file
      run through the task produces the refusals expected of its gaps,
      and each message says exactly what to record.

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

- `window`: opened by `50686327383/1`, marker `PP-1045` (commit
  `2022045a6bf7a158948bd9016b077f124921d831`), or the latest contract
  fix's marker if one has reset the window.
- `ancestry_markers`: `PP-1045` merged; `PP-1033` merged with its commit
  and time, or unmerged with when that was checked; each contract fix.
- `the_set`: every attempt the listing shows from the window's start to
  the cut-off that qualifies for the baseline and that no window rule
  excludes. Not chosen among.
- `runs_left_out`: every other such attempt, with its window rule, or
  `null` when it is left out only because it does not qualify for the
  baseline.
- `api_reads`: transcribed from `api-reads.jsonl`, plus the four PP-1050
  fetches under Decision Log D8.
- `listing`, `cut_off`, `children_checked` with each improvement's
  number, `first_improvement_merge` or `null`, `pull_request_evidence`
  with the derived patterns, `experiment_runs`, `contract_fixes`,
  `contract_bugs`, `ancestry` for every run in the set and every marker,
  and `runtime_pin_guard_run`.

#### 2. Generate and commit

```bash
mise run measure:baseline-inventory -- --copies "$COPIES"
```

Each refusal is resolved by correcting the choices, never the copies.
A refusal that shows a real gap (a lane contract break in a lane source
run, a failing harness on every `main` run) is raised as a bug blocking
PP-1027, per the work item. Then commit the three files with
`jj commit -m "Record the PP-1014 baseline inventory"`.

#### 3. Preservation

- The copies root stays read-only on the operator's machine, with
  `$BASELINE/SHA256SUMS`, until PP-1029's baseline part is done.
- PP-1029's work item already names the root (Phase 1); add the oldest
  run's date and so the deadline to it.

### Success Criteria

#### Automated Verification

- [ ] `mise run measure:baseline-inventory -- --copies "$COPIES" --check`
      exits 0 and prints `API requests: 0`, with the network off.
- [ ] `read_inventory` of the committed JSON succeeds (the Phase 8 test
      in PP-1051's task tests reads it when it exists).
- [ ] `jj diff --name-only -r @-` shows only the three files under
      `meta/measurements/`, the work item and this plan.
- [ ] `mise run` exits 0.

#### Manual Verification

- [ ] Walk every PP-1027 acceptance criterion against the committed
      index, ticking each.
- [ ] Each `main` run in the set states whether it contains PP-1033's
      merge.
- [ ] A fresh clone of the commit, given `$COPIES` and no network,
      regenerates both files byte for byte.
- [ ] The copies root remains read-only and its `SHA256SUMS` passes.

---

## Testing Strategy

### Unit tests

- Choices v2: round trip, version refusal, each new cross-check.
- Baseline qualification over records, including unjudged and Intel jobs.
- Window, workflow and runner-label checks over records and workflow
  text.
- Saved-evidence readers and their checks over synthetic files.
- The budget over hand-placed reads at window boundaries.

### Task tests

- The committed fixture regenerates byte for byte, offline, through the
  real read path, after each phase.
- One case per new refusal a copies root can produce, built in
  `tmp_path` with `saved_runs.py`.

### Manual testing steps

1. Point the task at the real copies root with a deliberately incomplete
   choices file and read each refusal.
2. Turn the network off and run `--check` against the committed files.
3. Change one byte of a saved listing in a scratch copy of the root and
   see the index's evidence digest, and `--check`, change.

## Performance Considerations

The real copies root holds a few dozen runs, a few hundred saved
evidence files and about 20,000 identities per OS. The new checks are
linear in runs and reads; record building still dominates.

## Migration Notes

- Choices v1 documents are refused. None is committed outside PP-1051's
  fixture, which Phase 4 migrates.
- The `[inventory]` format digest is unchanged throughout, so PP-1049's
  reading of the JSON is unaffected.

## References

- Work item: `meta/work/PP-1027-record-the-ci-baseline-inventory.md`
- Research: `meta/research/codebase/2026-12-21-PP-1027-recording-the-ci-baseline-inventory.md`
- PP-1051 plan (read-only, `workspaces/pp-1051`):
  `meta/plans/2026-12-21-PP-1051-build-the-baseline-inventory-model-and-generator.md`
- PP-1050 plan: `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- PP-1049 work item (in `workspaces/pp-1049`):
  `meta/work/PP-1049-check-coverage-against-the-baseline-inventory.md`
- Code: `tasks/measure.py:3957-4024`,
  `tasks/shared/ci_timing/qualification.py:100-128`,
  `tasks/shared/ci_timing/reading.py:53-64`,
  `tasks/shared/ci_timing/run_copy.py:402-435`

## Decision Log

Kept by implement-plan as this plan is implemented. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Extend the recorded choices to format version 2, in PP-1027, after PP-1051 merges

- **Decided in**: plan (coordinator, 2026-12-21)
- **Status**: active
- **Alternatives**: ask PP-1051 to bump before merging; loosen PP-1027 to
  accept free text in `detail` and `evidence`
- **Why**: the facts PP-1027 requires (each read's span and request
  count, each overlapping run's attempt and span, the listing time, an
  unmerged marker) must be machine-readable so the generator can check
  them; PP-1051's plan is in flight and is not changed.
- **Cost**: Phases 4–7 wait for PP-1051; the fixture and index are
  regenerated; PP-1027's "adds no code" is amended.

### D2: Every `macos-latest` job in a run of the set ran on 3 CPUs, checked by the generator; the Intel class is outside the rule

- **Decided in**: plan (coordinator, 2026-12-21)
- **Status**: active
- **Alternatives**: the tool's judged-jobs-only rule; widen the tool's
  own qualification
- **Why**: the inventory's spreads must come from one runner size in
  every job; the tool's qualification serves the decision rule and stays
  as PP-1050 left it. The Intel class is fixed at 4 CPUs, so the rule
  cannot apply to it.
- **Cost**: a run the tool qualifies can be refused from the set and
  must be left out; the work item's definition is reworded.

### D3: Use PP-1050's four evidence copies as provisional copies, digests fixed now

- **Decided in**: plan (coordinator, 2026-12-21)
- **Status**: active
- **Alternatives**: wait for the release approvals to resolve and fetch
  again
- **Why**: nobody may approve or reject releases, and the copies already
  qualify offline. PP-1050's `SHA256SUMS`, digest
  `sha256:ddf30127ccb0fec93a89487ff2e2381ac4313ec2c47a8c1f0b7258c62c300a45`,
  fixes every file of the four copies as of this plan. They are copied,
  never modified, and no online re-read of those runs may replace them.
- **Cost**: their jobs awaiting approval appear not run with
  `AWAITED_APPROVAL`; regeneration needs these exact copies, not a later
  fetch.

### D4: One read-only copies root outside the workspace

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fetch into and generate from the workspace's
  `.accelerator-measure/ci/`
- **Why**: the default root is the one `measure:ci-run` writes and
  refetches provisional copies into; a separate read-only root cannot be
  replaced by an accidental online read, and survives the workspace.
- **Cost**: each fetch is followed by a copy and `chmod`.

### D5: Save every GitHub answer the inventory relies on, verbatim, beside the copies

- **Decided in**: plan
- **Status**: active
- **Alternatives**: record listing facts by hand in the choices
- **Why**: completeness, the scheduled run's choice, the pull-request
  evidence and the experiment spans can then be checked offline and
  regenerated byte for byte, like the runs.
- **Cost**: PP-1029 must preserve these files with the copies.

### D6: List runs through a documented procedure the generator checks, not a listing tool

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a `measure:ci-runs` task that lists and saves runs
- **Why**: the listing is run once; a saved `gh api --paginate --slurp`
  output plus offline checks over it gives the same assurance with less
  code.
- **Cost**: the operator runs the commands by hand and logs each read.

### D7: Derive overlaps from recorded experiment-run spans

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep PP-1051's hand-recorded `overlaps`
- **Why**: an overlap the generator can compute from two spans should
  not also be recorded, where it could contradict them; the choices still
  hold each experiment run's attempt and span, checked against its saved
  jobs page.
- **Cost**: each experiment run's jobs page is read once.

### D8: Record PP-1050's four fetches from the evidence copies

- **Decided in**: plan
- **Status**: active
- **Alternatives**: omit them, as reads made for another item
- **Why**: PP-1027's criterion needs a `measure:ci-run` fetch naming
  every run whose digest the index records. PP-1050 printed no times or
  counts. Each read is recorded with `counted_by: copy-manifest`,
  `requests_made` equal to its copy's saved responses (29, 32, 32, 32)
  plus 2 for PP-1050's status check and attempt lookup, ending at its
  evidence copy's modification time (`09:41:04`, `09:41:44`, `09:42:22`,
  `09:43:02` UTC, 2026-12-21) and starting at the previous one's, the
  first starting at `09:30:00`. The spans are wide, and the budget check
  counts each read in full in every window it meets, so the bounds are
  conservative.
- **Cost**: these four reads are bounds, not measurements, and say so in
  `detail`.

### D9: A run left out only for not qualifying records no window rule, and must not qualify

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a conventional `window_rule` string such as "does not
  qualify"
- **Why**: the operator does not choose among qualifying runs; a null
  rule lets the generator refuse a qualifying run left out without one.
- **Cost**: none.

### D10: An unmerged ancestry marker has a state, not a placeholder commit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: leave PP-1033's marker out while it is unmerged
- **Why**: each `main` run must say whether it contains PP-1033's merge;
  an unmerged state, with when it was checked, says "no" for every run
  and cannot be recorded as "yes".
- **Cost**: none.

### D11: The scheduled run is the work item's "latest before the baseline `main` run", whatever its outcome

- **Decided in**: plan
- **Status**: active
- **Alternatives**: the latest whose job completed, as PP-1049 would
  prefer
- **Why**: the work item's rule is "latest"; a run that did not complete
  carries not-run markers, which PP-1049 treats as not expected to run.
  The daily run normally completes.
- **Cost**: in the rare cancelled case, the scheduled checks are listed
  not run.

### D12: Leave the `measure:ci-run --record` help text as a follow-up

- **Decided in**: plan
- **Status**: active
- **Alternatives**: fix it here
- **Why**: the text says the record goes to "whichever root the copy was
  read from" while the code writes under the default root; it is
  PP-1020's tool, unrelated to the inventory, and this item's change
  set is already wider than its work item first allowed. Phase 2 and 3
  always pass `--record` explicitly when reading another root.
- **Cost**: the misleading text stays until a follow-up fixes it.
