---
type: "plan"
id: "2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease"
title: "Qualify a Main Run on Its Prerelease Implementation Plan"
date: "2026-12-21T09:24:59+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1050"
parent: "work-item:PP-1050"
derived_from: ["codebase-research:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease"]
relates_to: ["work-item:PP-1020", "work-item:PP-1027", "work-item:PP-1029", "work-item:PP-1035", "work-item:PP-1036"]
tags: ["build-system", "ci", "measurement", "ci-timing", "qualification"]
revision: "311a0e32267e235a5ef19e840c8af0f38f7b7dc2"
repository: "accelerator"
last_updated: "2026-12-21T09:24:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Qualify a Main Run on Its Prerelease Implementation Plan

## Overview

The CI timing tool judges every run's qualification on the run's
conclusion. A green `main` run now waits on the `Approve release`
environment approval, so its conclusion reads as awaiting approval and it
never qualifies. This plan judges a **`main` run** on its **merge
target**: the `prerelease` job and every job it needs, transitively, by the
workflow's `needs`. It first preserves the four evidence runs while they are
still `waiting`, because GitHub fails their approvals in mid to late
January 2027.

## Current State Analysis

- `qualify(conclusion, jobs, required)` is event-blind and workflow-blind
  (`tasks/shared/ci_timing/qualification.py:90-96`). `_result_reason`
  judges the run's conclusion (L51-61): awaiting approval gives
  `AWAITING_APPROVAL`, any other non-success gives `RED_RESULT`.
  `_reasons` (L64-87) yields the result reason once and first, with
  `job=None`, then per job in listing order a required-not-completed reason
  and a CPU reason, then the gate or missing-required reasons.
- `required_jobs` (L19-35) maps the gate's direct needs, by workflow key, to
  the names the run lists them under, falling back to the matrix
  `instance_names` for a key that is not listed (D83).
- `Workflow` (`workflow.py:197-230`) has `job_named(api_name)` and
  `required_checks_gate()`, but no lookup by key and no transitive needs.
  `WorkflowJob.needs` holds direct needs (L127-129, L145).
- `PRERELEASE_JOB = "prerelease"` lives in `job_graph.py:22`, used by
  `JobGraph.prerelease()` (L127-128) for the main critical path.
- `read_run` (`reading.py:236-275`) parses the workflow, parses the event
  (`api_value(RunEvent, "event", attempt.event)`) and calls `qualify`.
- `JobRecord` has `ran` and `completed` (`record.py:247-253`) but no
  "green" (conclusion exactly `success`).
- The golden `layout-v1/48501144593/attempt-1/record.json` is a real
  `main` run (completed `failure`, five jobs listed). Under the fix its
  judged jobs are mostly missing, so it is still red; its two CPU reasons
  are on judged jobs; `Approve release` gives none. Its record stays
  byte-identical only if `RED_RESULT` is still yielded once, first, with no
  job.
- No copy of the four evidence runs (50686327383, 50708091811,
  50710528049, 50716900970) exists. All four are `waiting`, `push`, `main`;
  all 24 listed jobs are `completed/success`; `Approve release` is
  `waiting`; `Create release` and the docs jobs are absent. A sample of
  their judged macOS logs (`Create prerelease`, `Run E2E tests
  (macos-latest)`, `Run unit tests (macos-latest)`, `Smoke vendored runtime
  (darwin-arm64, macos-latest)` of 50686327383) each carries
  `logical CPUs (psutil): 3`. Job logs run to about 4 MB each.
- D81 (`run_copy.py:402-435`): an online read of a marked copy whose run
  has completed deletes the attempt directory whole and fetches it again. A
  `--copies` root other than `.accelerator-measure/ci/` is read-only and
  never fetched into (`measure.py:3944-3948`, `read_path.py:21-27`).

## Desired End State

- A `push` run whose workflow defines a `prerelease` job is judged on its
  merge target: the result reason (`RED_RESULT`) is given when any judged
  job is not green, and CPU reasons only for judged jobs. It never gets
  `AWAITING_APPROVAL`.
- Every other run keeps today's qualification. The required-job and gate
  reasons are unchanged.
- The four evidence runs' full provisional copies sit in the evidence
  copies root `~/.local/share/accelerator/ci-copies/`, and each reads
  offline from there as `qualifying: true` with no reasons.
- A trimmed copy of 50686327383 is a layout-1 golden fixture whose
  committed record qualifies.
- The golden `48501144593` record is byte-identical.
- This plan's Decision Log holds the decision; D81's Status line in the
  PP-1020 plan points to it; `tasks/README.md` states the rule; each coupled
  item notes how the rule constrains it.

Verify with `mise run` (the bare default task) exiting 0, plus the manual
checks in each phase.

### Key Discoveries

- `required_jobs`' key-to-reported-name mapping (`qualification.py:25-35`)
  is exactly what the merge target needs for jobs missing from the
  listing; extract it and use it for both sets.
- `TestLayoutVersion1` (`test_run_copy.py:972-1020`) pins each layout-1
  copy twice: its record rebuilds byte-for-byte, and a fetch replaying its
  manifest saves the same files. Adding the trimmed evidence copy to
  `LAYOUT_V1_RUNS` brings it under both.
- `attempt_document` (`doubles.py:134-155`) hard-codes `conclusion:
  "success"` for a completed run; the approval-outcome fixtures need a
  `conclusion` parameter.
- `measure:ci-run --record <path>` writes the record wherever it is told,
  which is how a golden `record.json` is regenerated.

## What We're NOT Doing

- Not changing `critical_path_record`'s main-path test (the *listed*
  prerelease job): a `main` run missing its prerelease never qualifies,
  whichever path its record reports.
- Not changing D83's required-job rule or the gate reason.
- Not adding or rewording a `NonQualifyingKind`; not changing the record
  schema; the run-level `conclusion` keeps the run's own conclusion.
- Not deciding where PP-1029 keeps preserved copies. PP-1029 should adopt
  the full evidence copies from the evidence copies root.
- Not approving any release.

## Implementation Approach

Preserve first, then fix, then document. The preservation is live and
read-only on GitHub, and nothing else in the item may happen before it. The
trimmed golden copy is committed with today's (non-qualifying) record, so
the fix's diff to that record shows the bug's correction. The fix
introduces one domain concept, the `MergeTarget` (the judged jobs of a
`main` run), built from the workflow by key, and scopes the result and CPU
reasons to it.

## Phase 1: Preserve the evidence runs and pin one as a golden copy

### Overview

Take full provisional copies of the four evidence runs while they are
`waiting`, keep them in a durable read-only root, and commit a trimmed copy
of 50686327383 as a layout-1 golden fixture. No production code changes.

### Changes Required

#### 1. Take and preserve the full copies (first, live, before anything else)

Run from the workspace root. Each online read only `GET`s; it writes under
the workspace's `.accelerator-measure/ci/`.

```bash
EVIDENCE=~/.local/share/accelerator/ci-copies
SCRATCH=$(mktemp -d)
mkdir -p "$EVIDENCE"
chmod -R u+w "$EVIDENCE"
unpreserved=""
for run in 50686327383 50708091811 50710528049 50716900970; do
  status=$(gh api "repos/atomicinnovation/accelerator/actions/runs/$run" \
    --jq .status)
  if [ "$status" = waiting ] \
    && mise run measure:ci-run -- "$run" \
    && jq -e '.taken_awaiting_approval' \
      ".accelerator-measure/ci/$run/attempt-1/copy.json" >/dev/null \
    && cp -R ".accelerator-measure/ci/$run" "$EVIDENCE/"; then
    :
  else
    unpreserved="$unpreserved $run($status)"
  fi
done
(cd "$EVIDENCE" && find . -type f ! -name record.json ! -name SHA256SUMS \
  -print0 | sort -z | xargs -0 shasum -a 256 > "$SCRATCH/SHA256SUMS")
mv "$SCRATCH/SHA256SUMS" "$EVIDENCE/SHA256SUMS"
chmod -R a-w "$EVIDENCE"
echo "unpreserved:${unpreserved:- none}"
```

A run is preserved only if it is still `waiting`, its read succeeds and
its copy was taken awaiting approval; any other run is skipped, the loop
carries on so every run still waiting is preserved, and the skipped runs
are reported at the end. Never point an online read at `$EVIDENCE`, and
never read the copies under `.accelerator-measure/ci/` online again after
this step: D81 would replace them once the runs complete. The evidence
root is left read-only on disk; the trim in §3 works only on
the fixture copy under `tests/unit/tasks/fixtures/ci-timing/layout-v1/`.

#### 2. Pin 50686327383 as a golden copy, red first

**File**: `tests/unit/tasks/shared/ci_timing/test_run_copy.py`

Add the address before the copy exists, and see both parametrised
`TestLayoutVersion1` tests fail for it; §3 then adds the copy.

```python
LAYOUT_V1_RUNS = [
    RunAddress("atomicinnovation/accelerator", 48501144593, 1),
    RunAddress("atomicinnovation/accelerator", 50686327383, 1),
    RunAddress(REPOSITORY, RUN_ID, 2),
]
```

#### 3. Trimmed golden copy of 50686327383

**Directory**:
`tests/unit/tasks/fixtures/ci-timing/layout-v1/50686327383/attempt-1/`

Copy the attempt directory from `$EVIDENCE`, without `record.json`, make
the copy writable (`chmod -R u+w`), then trim it:

- `attempt.json`, `copy.json`, `jobs/page-*.json` and
  `workflow/<commit>.yml`: kept whole.
- `logs/job-<id>.txt`: for each judged macOS job (`Create prerelease`, the
  macOS lanes of unit, integration and E2E tests, `Smoke vendored runtime
  (darwin-arm64, macos-latest)`) and for `Check measurement harness
  (macos-latest)`, keep only the stamped `logical CPUs (psutil): <n>` line;
  every other job's log keeps only its first line.
- `concurrency/`: kept whole if the attempt directory stays under 250 KB
  (`48501144593` is 200 KB); otherwise trim each listing to the entries
  whose lookups are saved, and keep the trim only if both
  `TestLayoutVersion1` tests pass with it.

Then regenerate its record from the trimmed copy with today's tool:

```bash
L=tests/unit/tasks/fixtures/ci-timing/layout-v1
mise run measure:ci-run -- 50686327383 --offline --copies "$L" \
  --record "$L/50686327383/attempt-1/record.json"
```

### Success Criteria

#### Automated Verification

- [x] Golden copies pass:
      `mise run test:unit:tasks -- --filter TestLayoutVersion1`
- [x] Build-system checks pass: `mise run build-system:check`

#### Manual Verification

- [x] The loop reports `unpreserved: none`.
- [x] `$EVIDENCE` holds `<run>/attempt-1/` for all four runs, each
      `copy.json` has `"taken_awaiting_approval": true`, and
      `shasum -a 256 -c SHA256SUMS` passes from `$EVIDENCE`.
- [x] For each run, `mise run measure:ci-run -- <run> --offline --copies
      "$EVIDENCE" --record "$SCRATCH/<run>.json"` prints `API requests: 0`
      and the `Provisional:` line, and the record's `qualification.reasons`
      is exactly `[{"kind": "an environment approval is still pending",
      "job": null}]` (the bug reproduced).
- [x] In each of those records every judged macOS job's `cpu_count` is
      `{"standing": "reported", "value": 3}`:
      `jq '.jobs[] | select(.os.value=="macos") | [.name, .cpu_count]'`.
- [x] The committed golden record of 50686327383 carries the same
      qualification as the full copy's.

---

## Phase 2: Judge a main run on its merge target

### Overview

Introduce the merge target and scope the result and CPU reasons to it for a
`main` run. Every test below is written and seen red before the code that
passes it.

### Changes Required

#### 1. Workflow: the prerelease and a needs closure

**File**: `tasks/shared/ci_timing/workflow.py`

Move `PRERELEASE_JOB` here beside `REQUIRED_CHECKS_GATE`; `job_graph.py`
imports it. The workflow exposes its prerelease as it exposes its gate.

```python
PRERELEASE_JOB = "prerelease"


    def prerelease(self) -> WorkflowJob | None:
        return self._job_keyed(PRERELEASE_JOB)

    def needs_closure(self, job: WorkflowJob) -> frozenset[str]:
        closure: set[str] = set()
        pending = [job.key]
        while pending:
            current = pending.pop()
            if current in closure:
                continue
            closure.add(current)
            if (needed := self._job_keyed(current)) is not None:
                pending.extend(needed.needs)
        return frozenset(closure)

    def _job_keyed(self, key: str) -> WorkflowJob | None:
        return next((job for job in self.jobs if job.key == key), None)
```

**Tests** (`tests/unit/tasks/shared/ci_timing/test_workflow.py`), on an
inline workflow where `prerelease` needs `a`, `a` needs `b`:

- `test_a_needs_closure_holds_the_job_and_every_job_it_needs_transitively`
- `test_a_workflow_that_defines_no_prerelease_has_none`

#### 2. Record: a green job

**File**: `tasks/shared/ci_timing/record.py`

```python
    @property
    def green(self) -> bool:
        return self.conclusion == Reported(value=JobConclusion.SUCCESS)
```

**Tests** (`test_record.py` or alongside `completed`'s tests): green only
for `success`; not for `failure`, `cancelled`, `skipped`, or awaiting
approval.

#### 3. Qualification: the merge target

**File**: `tasks/shared/ci_timing/qualification.py`

```python
@dataclass(frozen=True, slots=True)
class MergeTarget:
    judged_names: frozenset[str]

    def judges(self, job: JobRecord) -> bool:
        return job.name in self.judged_names

    def result_reason(
        self, jobs: Sequence[JobRecord]
    ) -> NonQualifyingReason | None:
        green = {job.name for job in jobs if job.green}
        if self.judged_names <= green:
            return None
        return NonQualifyingReason(
            kind=NonQualifyingKind.RED_RESULT, job=None
        )


def _reported_names(
    workflow: Workflow, keys: Iterable[str], api_names: Sequence[str]
) -> frozenset[str]:
    listed_by_key: dict[str, set[str]] = {key: set() for key in keys}
    for name in api_names:
        listed = listed_by_key.get(workflow.job_named(name).key)
        if listed is not None:
            listed.add(name)
    return frozenset(
        name
        for job in workflow.jobs
        if job.key in listed_by_key
        for name in listed_by_key[job.key] or job.instance_names
    )


def required_jobs(
    workflow: Workflow, api_names: Sequence[str]
) -> frozenset[str] | None:
    gate = workflow.required_checks_gate()
    if gate is None:
        return None
    return _reported_names(workflow, gate.needs, api_names)


def merge_target_of(
    workflow: Workflow, event: RunEvent, api_names: Sequence[str]
) -> MergeTarget | None:
    if event is not RunEvent.PUSH:
        return None
    if (prerelease := workflow.prerelease()) is None:
        return None
    return MergeTarget(
        _reported_names(
            workflow, workflow.needs_closure(prerelease), api_names
        )
    )


def _whole_run_result_reason(
    conclusion: Reading[JobConclusion],
) -> NonQualifyingReason | None:
    match conclusion:
        case Reported(value=JobConclusion.SUCCESS):
            return None
        case NotReported():
            kind = NonQualifyingKind.AWAITING_APPROVAL
        case Reported():
            kind = NonQualifyingKind.RED_RESULT
    return NonQualifyingReason(kind=kind, job=None)
```

`_whole_run_result_reason` is today's `_result_reason`, renamed. `_reasons`
and `qualify` take a required keyword `merge_target: MergeTarget | None`.
`_reasons` takes its result reason from `merge_target.result_reason(jobs)`
when there is a merge target and from `_whole_run_result_reason(conclusion)`
otherwise, and yields a CPU reason only when `merge_target is None or
merge_target.judges(job)`. The order of reasons is unchanged. Existing
`qualify` calls in tests pass `merge_target=None` (mechanical).

**Tests** (`tests/unit/tasks/shared/ci_timing/test_qualification.py`), in a
new `TestAMainRun` class over an inline main-shaped workflow mirroring
`main.yml`: `check`, a macOS-and-Ubuntu `test-integration` matrix,
`assemble-runtime`, `smoke-runtime` (needs `assemble-runtime`),
`prerelease` (macOS, needs exactly `check`, `test-integration`,
`assemble-runtime` and `smoke-runtime`),
`ci-passed` (needs `check` and `test-integration`), a macOS-and-Ubuntu
`check-measure-harness`, `approve-release`, `release`, `build-docs`,
`deploy-docs`. Each test name states its behaviour:

- `merge_target_of`:
  - `test_a_main_run_judges_the_prerelease_and_every_job_it_needs`:
    asserts equality with the full `MergeTarget` (every reported name of
    `prerelease`, both `test-integration` legs, `assemble-runtime`,
    `smoke-runtime` and `check`, written out literally), as
    `TestRequiredJobs` does for `required_jobs`
  - `test_the_main_workflow_judges_its_prerelease_but_not_its_release`:
    over the real `.github/workflows/main.yml` (read as
    `tests/unit/tasks/test_workflows.py` reads it), a push run's merge
    target exists, holds `Create prerelease`, and holds neither
    `Approve release` nor `CI passed` (an empty listing, so each judged
    job is named by its instance names)
  - `test_a_job_needed_only_through_another_need_is_judged` (a separate
    inline workflow: `prerelease` needs `a`, `a` needs `b`; `ci-passed`
    needs `a`)
  - `test_a_judged_job_missing_from_the_listing_is_judged_under_its_instance_names`
  - `test_a_pull_request_run_has_no_merge_target`
  - `test_a_push_run_whose_workflow_defines_no_prerelease_has_no_merge_target`
- `qualify` with a merge target:
  - `test_a_main_run_awaiting_approval_with_a_green_merge_target_qualifies`
  - `test_a_red_skipped_or_missing_prerelease_gives_only_the_red_result`
    (parametrised: `failure`, `skipped` not ran, missing)
  - `test_a_judged_need_that_is_not_green_gives_the_red_result`
    (parametrised: `failure`, `cancelled`, `skipped`, missing
    `smoke-runtime`)
  - `test_a_job_judged_only_through_another_need_that_failed_gives_the_red_result`
    (over the `a`/`b` workflow, `b` failed)
  - `test_an_unjudged_job_gives_no_reason_whatever_its_outcome`
    (parametrised: `approve-release` failed or awaiting, `release`
    failed, `build-docs` timed out, `deploy-docs` cancelled, `ci-passed`
    failed, the macOS `check-measure-harness` on 5 CPUs and with no CPU
    count)
  - `test_a_judged_macos_job_off_three_cpus_gives_its_cpu_reason`
    (parametrised: 5 CPUs, no count)
  - `test_a_required_linux_job_that_did_not_complete_gives_the_red_result_then_the_required_reason`
    (the Ubuntu `test-integration` leg, judged and required;
    parametrised: cancelled, missing; reasons exactly `[RED_RESULT,
    REQUIRED_JOB_DID_NOT_COMPLETE(job)]`)
  - `test_a_main_run_with_no_gate_gives_only_the_gate_reason`
- Whole-run judgement kept:
  - `test_a_push_run_without_a_prerelease_that_is_not_green_gives_the_red_result`

#### 4. Wire it into reading

**File**: `tasks/shared/ci_timing/reading.py`

```python
    listed = tuple(job.name for job in copy.jobs)
    event = api_value(RunEvent, "event", attempt.event)
    ...
        qualification=qualify(
            conclusion,
            jobs,
            required_jobs(workflow, listed),
            merge_target=merge_target_of(workflow, event, listed),
        ),
```

**Doubles** (`tests/unit/tasks/shared/ci_timing/doubles.py`):
`attempt_document` and `FixtureRun` take `conclusion: str | None =
"success"`, used when the run is completed.

**Tests** (`tests/unit/tasks/shared/ci_timing/test_reading.py`), in a new
`TestAMainRunAwaitingItsReleaseApproval`, using push `FixtureRun`s with an
inline workflow (`check-cli`; `prerelease` needs `check-cli`; `ci-passed`
needs `check-cli`; `approve-release` needs `prerelease`; `release` needs
`approve-release`; no `concurrency:`), fetched into a writable
`CopySource` as at `test_reading.py:569-594`:

- `test_the_evidence_copy_awaiting_approval_qualifies`: reads
  `layout-v1/50686327383/attempt-1` and asserts `Qualification(
  qualifying=True, reasons=())`.
- `test_the_approval_outcome_changes_neither_qualification_nor_main_critical_path`: one
  waiting copy (`status="waiting"`, `awaiting_approval_job`, `job_logs`)
  and completed copies after the approval was rejected (`approve-release`
  failed, run `failure`), timed out (`approve-release` `timed_out`, run
  `failure`), approved with `release` succeeding (run `success`) and
  approved with `release` failing (run `failure`). Every record's
  `qualification` and `critical_path` are equal and qualifying; each
  record's `conclusion` is its own run's.
- `test_an_online_read_of_a_main_run_rebuilds_byte_for_byte_offline`:
  `record_for` online into a writable root, then offline, compared with
  `record_text` (pattern: `test_read_path.py:57-79`).

#### 5. Regenerate the evidence golden record

After the fix, `test_a_preserved_copy_reads_back_to_its_record` fails for
50686327383 only. Keep the old record, regenerate it with the Phase 1
command, and check that it differs only in `qualification` (now
`qualifying: true`, no reasons):

```bash
R=tests/unit/tasks/fixtures/ci-timing/layout-v1/50686327383/attempt-1/record.json
BEFORE=$(mktemp)
cp "$R" "$BEFORE"
L=tests/unit/tasks/fixtures/ci-timing/layout-v1
mise run measure:ci-run -- 50686327383 --offline --copies "$L" --record "$R"
cmp <(jq -S 'del(.qualification)' "$BEFORE") \
  <(jq -S 'del(.qualification)' "$R")
```

The `48501144593` and `7` records must not change.

### Success Criteria

#### Automated Verification

- [x] CI timing tests pass:
      `mise run test:unit:tasks -- --filter ci_timing`
- [x] Golden records: `jj diff --stat` shows no change under
      `layout-v1/48501144593/` or `layout-v1/7/`
- [x] The regenerated 50686327383 record differs only in `qualification`
      (the `cmp` in §5 exits 0)
- [x] Build-system checks pass: `mise run build-system:check`
- [x] Full suite passes: `mise run`

#### Manual Verification

Run these with `SCRATCH=$(mktemp -d)` set in the shell.

- [x] For each evidence run, `mise run measure:ci-run -- <run> --offline
      --copies ~/.local/share/accelerator/ci-copies --record
      "$SCRATCH/<run>.json"` prints `API requests: 0`, and the record's
      `qualification` is `{"qualifying": true, "reasons": []}` while its
      `conclusion` is still `not reported (awaiting approval)`.
- [x] Running it twice gives byte-identical records (`cmp`).
- [x] `mise run measure:check-ci-accuracy -- --offline --copies <root
      holding the reference runs>` reports 140/140 with `API requests: 0`.
- [x] A recent completed pull-request run read with `measure:ci-run`
      keeps the qualification it had before the fix.

---

## Phase 3: Record the rule where it is read

### Overview

Documentation only: the D81 pointer, the README's rule, and a line in each
coupled work item.

### Changes Required

#### 1. D81's pointer

**File**: `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`

Amend only D81's **Status** line (the log is otherwise append-only):

```markdown
- **Status**: active; supersedes decision 5's refusal of every attempt not
  `completed`, for this one case only; refined for qualification by D1 of
  `meta/plans/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
```

#### 2. The README's rule

**File**: `tasks/README.md`, under "The record" in "CI timing"

Add: a run qualifies when its required jobs all completed, its macOS jobs
all ran on 3-CPU runners, and it ended green. A `main` run (a `push` run
whose workflow defines a `prerelease` job) is judged on its prerelease and
every job it needs: they must all have succeeded, and only their macOS jobs
are held to 3 CPUs; an approval it waits on, and every job after or beside
the prerelease, does not count. Its record is therefore final for
qualification while it still awaits approval.

#### 3. The coupled work items

Add one bullet under **Dependencies** in each item:

- `meta/work/PP-1035-stop-re-running-every-suite-on-main-after-a-merge.md`:
  "Coupled: PP-1050 judges a `main` run on its `prerelease` and every job
  it needs. A judged job this item skips on `main` is not green, so every
  such run would stop qualifying: keep the prerelease's needs closure
  running green on `main`, or change qualification with it."
- `PP-1026`, `PP-1023`, `PP-1019`, `PP-1033`, `PP-1042`, `PP-1016`,
  `PP-1030`: "Coupled: PP-1050 judges a `main` run on its `prerelease` and
  every job it needs. Renaming or splitting `prerelease` drops `main` runs
  to the whole-run judgement, where a run awaiting approval never
  qualifies; a job the prerelease newly needs becomes judged. Keep a
  `prerelease` job whose needs closure is the merge target and runs green
  on `main`, or change qualification with it." Tailor the second sentence
  to what each item changes (PP-1030 merges check jobs the prerelease
  needs; PP-1026 and PP-1016 add jobs it would need).

### Success Criteria

#### Automated Verification

- [x] Frontmatter stays valid: `accelerator corpus frontmatter validate
      --file <each edited meta file>`
- [x] Docs and checks pass: `mise run check`

#### Manual Verification

- [x] D81's entry differs from before only in its Status line.
- [x] Each of the eight coupled items has exactly one new PP-1050 line.

---

## Testing Strategy

### Unit Tests

- `Workflow.prerelease`, `needs_closure`; `JobRecord.green`;
  `merge_target_of`, `MergeTarget.result_reason`; `qualify` with and without a merge target, covering
  every acceptance criterion's outcomes, the reason order and the single
  `job=None` red reason.

### Integration Tests

- `read_run` over the trimmed evidence golden copy, over push
  `FixtureRun`s for each approval outcome, and an online-then-offline
  byte-for-byte rebuild.
- The unchanged golden records of `48501144593` and `7`, and every
  existing pull-request and workflow-kind qualification assertion.

### Manual Testing Steps

1. Offline read of each full evidence copy from the evidence copies root
   qualifies with `API requests: 0`.
2. The accuracy check reports 140/140 offline.

## Performance Considerations

None: the closure is computed once per read over a few dozen jobs.

## Migration Notes

Records are rebuilt from copies on every read, so saved copies need no
migration; a record written before the fix shows the old qualification
until it is read again.

## Decision Log

Kept by implement-plan as this plan is implemented. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: A `main` run is judged on its prerelease and every job it needs

- **Decided in**: plan (the coordinator's decision, recorded in PP-1050)
- **Status**: active; refines PP-1020's D81 (and D51, D53) for
  qualification
- **Alternatives**: approve releases (forbidden); judge every job except
  `approve-release` (a rejected or timed-out approval would still turn the
  run red through its conclusion); exclude a named list of gated jobs
  (breaks silently when a job is added after the prerelease)
- **Why**: the epic's merge target is "a `main` run with its prerelease".
  The judged jobs have all finished before the approval waits, so a
  provisional copy's qualification and main critical path are final, and a
  re-fetch after the approval resolves changes only the run's conclusion
  and the gated jobs.
- **Cost**: the macOS lane of `check-measure-harness` no longer gives a CPU
  reason on `main`; renaming or splitting `prerelease`, or skipping a
  judged job on `main`, changes which runs qualify.
- **Enforced at**: `tasks/shared/ci_timing/qualification.py` —
  `def judgement_of(` (named `merge_target_of` until D8)
- **Pinned by**: `test_qualification.py::TestAMainRun`,
  `test_reading.py::TestAMainRunAwaitingItsReleaseApproval`

### D2: The evidence copies are preserved outside the repository, with a trimmed golden copy committed

- **Decided in**: plan (the coordinator's decision)
- **Status**: active until PP-1029 adopts the full copies
- **Alternatives**: commit the full copies (tens of MB of job logs); keep
  them under `.accelerator-measure/ci/` (an online read would replace them
  once the runs complete)
- **Why**: the full copies are the only evidence a run awaiting approval
  qualifies, and GitHub fails the approvals in mid to late January 2027.
  `~/.local/share/accelerator/ci-copies/` is a non-default, read-only
  `--copies` root that no workspace clean removes; the trimmed
  `layout-v1/50686327383` copy keeps the case under test.
- **Cost**: the full copies live on one machine until PP-1029 moves them.
- **Enforced at**: `tests/unit/tasks/shared/ci_timing/test_run_copy.py` —
  `RunAddress("atomicinnovation/accelerator", 50686327383, 1),`
- **Pinned by**: `test_run_copy.py::TestLayoutVersion1`

### D3: The golden copy trims only its concurrency runs listing

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - also trim the saved jobs lookup of the holder candidates
  - leave the 497 KB runs listing whole
- **Why**: the plan expected the trimmed attempt directory under 250 KB, but
  the evidence copy's jobs page, its duplicate concurrency jobs lookup, its
  workflow and its record are larger than `48501144593`'s. Trimming the runs
  listing to the one run whose lookup is saved, its `total_count` left as
  GitHub gave it, keeps both `TestLayoutVersion1` tests green; trimming the
  jobs lookup would change the holder candidates the record is built from.
- **Cost**: the attempt directory is 334 KB, 221 KB without its record.
- **Enforced at**:
  `tests/unit/tasks/fixtures/ci-timing/layout-v1/50686327383/attempt-1/concurrency/job-156427137119/runs-page-1.json`
  — `{"total_count":37,"workflow_runs":[{"id":50686327383,`
- **Pinned by**: `test_run_copy.py::TestLayoutVersion1`

### D4: A judged job is named as the run lists it, by D83's rule for required jobs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - judge every instance name of each job in the needs closure, listed or
    not
  - judge only the names the run lists, so a judged job missing from the
    listing judges nothing
- **Why**: the merge target and the required jobs name a workflow job the
  same way, so one extraction serves both and a job cannot be required
  under one name and judged under another. A job missing from the listing
  is judged under its instance names, so a missing judged job turns the
  run red; a skipped matrix job GitHub lists once, unexpanded, is judged
  under that name and is not green.
- **Cost**: a single matrix leg missing while another leg of the same job
  is listed is neither required nor judged; GitHub lists every leg, so
  the plan's "missing Ubuntu `test-integration` leg" case is tested as a
  missing `check` job instead.
- **Enforced at**: `tasks/shared/ci_timing/qualification.py` —
  `for name in listed_by_key[job.key] or job.instance_names`
- **Pinned by**:
  `test_qualification.py::TestAMainRun::test_a_judged_job_missing_from_the_listing_is_judged_by_instance_name`,
  `test_qualification.py::TestRequiredJobs`

### D5: A `main` run also judges every job the `CI passed` gate needs

- **Decided in**: PR #321 review (the coordinator's decision)
- **Status**: active; refines D1
- **Alternatives**:
  - judge only the prerelease's needs closure and leave the gate's needs
    checked for completion alone (a job only the gate needs could fail and
    the run still qualify)
  - limit the required-job check to the merge target on `main` runs
    (drops D83's rule for `main` runs)
- **Why**: the required jobs and the merge target are two needs lists that
  decide a `main` run. Judging their union means every required job must
  be green on `main`, so a check added to `ci-passed` alone cannot let a
  failed `main` run qualify. Today the gate's needs sit inside the
  prerelease's closure, so the judged jobs, and every evidence run's
  qualification, are unchanged.
- **Cost**: a judged job the gate alone needs is held to 3 CPUs on macOS;
  a check that stays in `ci-passed` but becomes pull-request-only would
  stop `main` runs qualifying, which D6's contract test turns into a
  failing unit test first.
- **Enforced at**: `tasks/shared/ci_timing/qualification.py` —
  `judged_keys = workflow.needs_closure(prerelease).union(`
- **Pinned by**:
  `test_qualification.py::TestAMainRun::test_a_failed_job_only_the_gate_needs_gives_a_red_result`

### D6: A unit test holds `main.yml`'s gate needs inside the prerelease's closure

- **Decided in**: PR #321 review (the coordinator's decision)
- **Status**: active
- **Alternatives**:
  - rely on D5 alone (a gate-only check that does not run green on `main`
    would silently stop every `main` run qualifying)
  - let `main` runs judge the gate's needs only for completion (reopens
    the path D5 closes)
- **Why**: the merge target is the prerelease and what it needs. A check
  `ci-passed` needs but the prerelease does not would decide `main`
  qualification from outside the merge target, so the drift fails a unit
  test that names the check and says why, before it reaches a `main` run.
- **Cost**: adding a check to `ci-passed` means adding it to `prerelease`
  too, or changing this rule.
- **Enforced at**: `tests/unit/tasks/shared/ci_timing/test_qualification.py`
  — `def test_the_main_workflow_gate_needs_only_jobs_the_prerelease_needs(`
- **Pinned by**: the same test, against the live `.github/workflows/main.yml`

### D7: The workflow alone decides whether a run is a `main` run

- **Decided in**: PR #321 review (the coordinator's decision)
- **Status**: active; supersedes the plan's "Not changing
  `critical_path_record`'s main-path test"
- **Alternatives**:
  - keep two tests, `merge_target_of`'s (event and workflow definition)
    and `critical_path_record`'s (raw `"push"` string and the listed
    prerelease)
  - build a run-kind value once in `read_run` and pass it to both
- **Why**: a change such as PP-1026 splitting the prerelease could update
  one test and not the other, so a record would describe a main path but
  be qualified by the whole-run rule, or the reverse.
  `Workflow.main_run_prerelease(event)` answers for both, and the job
  graph only looks the answer up in the listing. A run whose prerelease is
  defined but not listed keeps its workflow path, exactly as before, so no
  record changes.
- **Cost**: the job graph now holds the workflow, and parses the attempt's
  event into a `RunEvent`, refusing an event it does not know.
- **Enforced at**: `tasks/shared/ci_timing/workflow.py` —
  `def main_run_prerelease(self, event: RunEvent) -> WorkflowJob | None:`
- **Pinned by**: `test_workflow.py::test_a_push_run_of_a_workflow_with_a_prerelease_is_a_main_run`,
  `test_workflow.py::test_a_run_not_pushed_is_not_a_main_run`,
  `test_job_graph.py::TestAMainRun`

### D8: A run is judged by an explicit `Judgement`, whole or by its merge target

- **Decided in**: PR #321 review (the coordinator's decision)
- **Status**: active; refines D1's enforcement
- **Alternatives**:
  - keep `MergeTarget | None`, with `None` meaning "judge the whole run"
    (`_reasons` branched on it twice, and every older test passed
    `merge_target=None`)
- **Why**: `WholeRun(conclusion)` and `MergeTarget(judged_names)` both
  answer `result_reason(jobs)` and `judges(job)`, so `_reasons` asks the
  judgement and never asks which kind it is. `judgement_of` replaces
  `merge_target_of`, and `qualify` takes the run's conclusion only through
  a `WholeRun`.
- **Cost**: none beyond the changed signatures of `qualify` and
  `judgement_of`; no record changes.
- **Enforced at**: `tasks/shared/ci_timing/qualification.py` —
  `type Judgement = WholeRun | MergeTarget`
- **Pinned by**: `test_qualification.py`

### D9: The workflow conventions' constants say how each job is identified

- **Decided in**: PR #321 review
- **Status**: active
- **Alternatives**:
  - identify both jobs the same way (the gate by key, or the prerelease
    by display name), which would change which workflows are read as
    having a gate or a prerelease
- **Why**: the prerelease is found by its YAML key and the gate by its
  display name, so `PRERELEASE_JOB_KEY` and `REQUIRED_CHECKS_GATE_NAME`
  tell a maintainer which rename in `main.yml` would break the tool.
- **Cost**: none.
- **Enforced at**: `tasks/shared/ci_timing/workflow.py` —
  `PRERELEASE_JOB_KEY = "prerelease"`
- **Pinned by**: `test_workflow.py`, `test_qualification.py`

## References

- Work item: `meta/work/PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release.md`
- Research: `meta/research/codebase/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- PP-1020 plan (D51, D53, D81, D83, D94):
  `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md`
- `tasks/shared/ci_timing/qualification.py:19-96`,
  `tasks/shared/ci_timing/reading.py:236-275`,
  `tasks/shared/ci_timing/workflow.py:197-230`,
  `tasks/shared/ci_timing/job_graph.py:22,127-128`
- Patterns: `tests/unit/tasks/shared/ci_timing/test_reading.py:569-594`,
  `tests/unit/tasks/shared/ci_timing/test_read_path.py:57-79`,
  `tests/unit/tasks/shared/ci_timing/test_run_copy.py:972-1020`
