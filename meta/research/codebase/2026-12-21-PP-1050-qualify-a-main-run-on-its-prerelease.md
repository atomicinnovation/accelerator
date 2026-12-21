---
type: "codebase-research"
id: "2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease"
title: "Qualifying a main run on its prerelease: how qualification, the record, provisional copies and the accuracy check fit together"
date: "2026-12-21T09:18:46+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1050"
parent: "work-item:PP-1050"
relates_to: ["codebase-research:2026-12-20-PP-1020-ci-timing-tool", "codebase-research:2026-12-20-PP-1045-ci-cpu-count-and-test-identities"]
topic: "Qualifying a main run on its prerelease, not on its release approval"
tags: ["research", "codebase", "build-system", "ci", "measurement", "ci-timing", "qualification"]
revision: "c102b8f5d77615de238893eadd492ecdd82a394a"
repository: "accelerator"
last_updated: "2026-12-21T09:18:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Qualifying a main run on its prerelease: how qualification, the record, provisional copies and the accuracy check fit together

**Date**: 2026-12-21 09:18 UTC
**Author**: Toby Clemson
**Git Commit**: c102b8f5d77615de238893eadd492ecdd82a394a
**Branch**: (jj workspace `main-qualify`, detached)
**Repository**: accelerator

## Research Question

For the bug work item PP-1050 (`meta/work/PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release.md`, status ready), the research covers:

- how qualification is computed and tested;
- how the record exposes job conclusions, needs and the prerelease;
- how required jobs (D83) and the CPU-count reason are derived;
- how provisional copies of runs awaiting approval are saved, re-read and replaced (D81 and D82);
- how the accuracy check uses qualification;
- which saved copies or fixtures already contain `main` runs awaiting approval;
- where PP-1029 is expected to preserve copies;
- what fixtures a synthetic workflow test would need.

## Summary

- **`qualify()` knows nothing of the event or the workflow.** It takes the run's conclusion, every `JobRecord`, and the required set (`qualification.py:90-96`). A fix must pass in a set of judged job names for a `main` run. `read_run` already holds the inputs for that set: the parsed `Workflow` and `attempt.event` (`reading.py:236-275`).
- **Nothing computes a transitive needs closure today.**
  - `WorkflowJob.needs` holds the direct needs (`workflow.py:127-129,145`).
  - `JobGraph.needs_of` returns direct needs among the *listed* jobs only (`job_graph.py:143-147`).
  - `required_jobs` reads only the gate's direct needs (`qualification.py:25`).
  - The judged-job closure has to walk `Workflow.jobs` by key, which also covers jobs missing from the listing.
  - The listed-name or matrix-instance-name logic in `required_jobs` (`qualification.py:25-35`) is the natural way to turn the closure's keys into the names a missing judged job is reported under.
- **The golden `main` copy's committed record should not change.**
  - The fixture is `layout-v1/48501144593/attempt-1/record.json`, pinned byte for byte by `test_a_preserved_copy_reads_back_to_its_record`.
  - Its listing has only 5 jobs. Many judged needs are missing, so the judged result is still red.
  - Its two macOS CPU reasons are both on judged jobs (`Run integration tests (macos-latest)`, `Create prerelease`). `Approve release` (cancelled, Ubuntu, did not run) gives no reason today.
  - This holds only if the red-result reason is still yielded **once**, with `job=None`, **first**.
- **The accuracy check never reads qualification.** No figure selector touches `record.qualification` (`accuracy.py:287-356,408-421`). "140/140 with `API requests: 0`" can therefore change only if reading raises. That criterion is a regression guard, not a signal about the fix.
- **D81's replacement deletes the copy whole.**
  - An online read of a marked copy whose run has completed `rmtree`s the attempt directory, including `record.json`, and fetches it again (`run_copy.py:402-411,423-425`).
  - The evidence runs' provisional copies must therefore be taken now, while they are still `waiting`, and copied into a separate root. A non-default `--copies` root is read-only and never fetched into (`read_path.py:21-27`, `measure.py:3944-3948`).
  - No copy of the four evidence runs exists anywhere in the tree. `.accelerator-measure/` is gitignored (`.gitignore:84`) and absent.
- **No `main` run awaiting approval exists in any fixture.**
  - The only golden copy awaiting approval is the synthetic `layout-v1/7/attempt-2`, which is a **pull_request** run, so the fix leaves it unchanged.
  - The only real `main` push copy is 48501144593. It completed with `failure`, and its `Approve release` was cancelled.
  - New `main`-awaiting-approval fixtures have to be built, for example with `FixtureRun(event="push", status="waiting", ...)`.
- **PP-1029 is still a draft skeleton**, so where preserved copies live is undecided.
  - The PP-1020 plan assumes "PP-1029 commits preserved copies" in the layout-1 (decision 5) format (plan L205-206).
  - PP-1050 requires the evidence copies to be "kept wherever PP-1029 keeps the reference runs".

## Detailed Findings

### Qualification today (`tasks/shared/ci_timing/qualification.py`)

**`required_jobs(workflow, api_names)` (L19-35)**
- It returns `None` when there is no job listed as `CI passed` (`Workflow.required_checks_gate`, `workflow.py:214-222`; `REQUIRED_CHECKS_GATE`, `workflow.py:18`).
- Otherwise it returns, for each *direct* need of the gate, the names that need is listed under in the run. When it is not listed, it falls back to its matrix `instance_names`; that fallback is D83.

**`_cpu_reason(job)` (L38-48)**
- It applies only when `job.os == Reported(MACOS)` and `job.ran`.
- A job that reports 3 CPUs passes. One that reports another count gives `MACOS_JOB_OFF_THREE_CPUS`. One with no reported count gives `MACOS_CPU_COUNT_NOT_REPORTED`.
- `MACOS_INTEL` comes from a label ending `-intel` (`reading.py:50-60`) and is exempt.

**`_result_reason(conclusion)` (L51-61)**
- `SUCCESS` gives no reason.
- `NotReported` (awaiting approval) gives `AWAITING_APPROVAL`.
- Any other reported conclusion gives `RED_RESULT`.
- The reason always has `job=None`, per D53.

**`_reasons` (L64-87): the order of reasons**
1. The result reason.
2. For each job in listing order: first a required-not-completed reason, then its CPU reason.
3. Either `NO_REQUIRED_CHECKS_GATE` (followed by a return), or the missing required jobs, sorted.

**The record's state predicates (`record.py`)**
- `JobRecord.completed` means a conclusion of `success` or `failure` (`record.py:95-98,251-253`). Cancelled, skipped and awaiting jobs are not completed.
- `JobRecord.ran` means `execution_seconds` is neither "did not run" nor "awaiting approval" (`record.py:99-103,247-249`).
- PP-1050's "green" (a conclusion of exactly `success`) is a third predicate. No such property exists yet.

### How `read_run` wires it (`tasks/shared/ci_timing/reading.py:236-275`)

- `workflow = Workflow.parse(copy.workflow_text)`, and every `ApiJob` is turned into a `JobRecord`.
- The run's `conclusion` comes from `_conclusion(attempt.conclusion, awaiting_approval=attempt.awaiting_approval)` (L147-152, L250-252). It is `AWAITING_APPROVAL` when the attempt's `status == "waiting"` (`api_resources.py:84-86`). Detection uses the status only.
- `critical_path=critical_path_record(JobGraph.from_workflow(workflow, copy.jobs, queue_splits), attempt)`.
- `qualification=qualify(conclusion, jobs, required_jobs(workflow, job names))`. The event is available as `attempt.event`, but `qualify` does not receive it.

### Job graph and prerelease (`tasks/shared/ci_timing/job_graph.py`)

- `PRERELEASE_JOB = "prerelease"` (L22) matches by workflow **key**.
- `JobGraph.prerelease()` finds the *listed* job keyed `prerelease` (L127-128).
- `needs_of` returns direct needs among listed jobs (L143-147). `_chain_to` recurses, so the critical path is transitive (L149-160).
- `_main_path` (L231-261) computes `wall_to_gate` from the prerelease's direct needs, and `wall_to_prerelease` only when the prerelease succeeded.
- `critical_path_record` (L264-280) chooses the main path when `event == "push"` and a prerelease is *listed*.
- PP-1050 defines a `main` run by the *workflow* defining `prerelease`. That needs a lookup on `Workflow`, which has `job_named(api_name)` but no lookup by key.
- The critical path depends only on the prerelease and its needs, so the gated jobs' outcomes cannot change it. That is the "unchanged" requirement.

### `.github/workflows/main.yml` today

- Triggers are `push` to `main` and `pull_request`. The same file serves PR runs, so the `push` event is what tells a `main` run apart. In PR runs, `prerelease` has `if: github.event_name == 'push'`.
- **`prerelease`** ("Create prerelease", `runs-on: macos-latest`, environment `publish`) needs:
  - `check-docs`, `test-unit`, `test-integration`, `test-e2e`, `test-visual-regression`, `check-build-system`, `check-visualiser-server`, `check-visualiser-frontend`, `check-cli`, `check-supply-chain`, `check-architecture`, `check-attribution`, `assemble-runtime` and `smoke-runtime`;
  - `smoke-runtime` needs `assemble-runtime`, so the closure equals the direct needs.
- **Judged macOS jobs** (the 3-CPU rule applies):
  - `prerelease` itself;
  - the macOS lanes of `test-unit`, `test-integration` and `test-e2e`;
  - `Smoke vendored runtime (darwin-arm64, macos-latest)`.
  - `Smoke vendored runtime (darwin-x64, macos-15-intel)` reads as `macos-intel` and is exempt.
- **`ci-passed`** needs the 12 check and test jobs, which excludes `assemble-runtime` and `smoke-runtime`. All 12 are also judged.
- **Unjudged jobs:**
  - `ci-passed`;
  - `check-measure-harness` (an Ubuntu and a macOS lane; `continue-on-error`, push only);
  - `approve-release` (environment `release`, needs `prerelease`);
  - `release` (needs `approve-release`, `assemble-runtime` and `smoke-runtime`);
  - `build-docs` (needs `release`);
  - `deploy-docs` (needs `build-docs`).
- **Evidence runs.** Checked with `gh run view`, all four have the same shape: status `waiting`, event `push`, branch `main`.
  - All 24 listed jobs are `completed/success`.
  - `Approve release` is `waiting`.
  - `Create release`, `Build documentation site` and `Deploy documentation site` are **absent from the listing**.
  - So the CPU rule over judged jobs is the only thing between them and `qualifying: true`, and it depends on the CPU counts PP-1045 logs.

### Provisional copies: D81 and D82 (`tasks/shared/ci_timing/run_copy.py`)

**Layout**
- A copy lives at `<root>/<run>/attempt-<n>/` and holds:
  - `attempt.json`;
  - `jobs/page-k.json`;
  - `jobs-all/` (only when a job was carried over);
  - logs: `logs/attempt-<m>.zip` when the run completed, or `logs/job-<id>.txt` for each job that ran when it awaits approval (`_log_file`, L116-121);
  - `workflow/<commit>.yml`;
  - concurrency lookups;
  - the manifest `copy.json`.
- The manifest is `CopyManifest` (L57-65), including `taken_awaiting_approval: bool = False`, and is written last and atomically (L476-479).
- The default root is `.accelerator-measure/ci` (`locations.py:8`), and the default `record.json` sits **inside** the attempt directory (`locations.py:11-17`).

**`_fetch_readable_attempt` (L414-435)**
- A saved attempt that is completed needs no request.
- Otherwise the attempt is fetched again.
  - If the run has now completed, `_take(..., replacing=saved)` `rmtree`s the directory (L402-411) and fetches it afresh. This loses the old per-job logs and `record.json`.
  - If it is waiting with any other unfinished job, the read is refused (`RunNotCompletedError`) and the copy is kept.
  - If it is still waiting with an equal jobs listing, the copy is kept as it is. A changed listing replaces it.

**Roots**
- `_run_copy_for` fetches only when `source.writable and not offline` (`read_path.py:21-26`).
- A `--copies` root other than the default is `writable=False` (`measure.py:3944-3948`).
- A run missing from that root gives `NoSavedCopyError`, and an incomplete copy gives `IncompleteRunCopyError`.
- Without an attempt number, the highest saved attempt is used (`run_reference.py:67-86`).

**Provisional reads**
- `CiRunRecord.provisional` is `conclusion == AWAITING_APPROVAL` (`record.py:324-326`). It is derived from `attempt.json`, not from the manifest flag.
- `measure:ci-run` prints `Provisional: ...` (`measure.py:4018-4022`).

**Records**
- Records are rebuilt from the copy on every read, and `record.json` is output only (decision 4).
- The rebuild is checked by `test_read_path.py:57-79` (model equality) and `test_run_copy.py:989-996` (byte for byte against the golden `record.json`).

**Tests of the provisional path**
- `test_run_copy.py:614-756` `TestAwaitingApproval` covers saving, marking, refusal, a re-fetch once the run completes, and keeping a copy that still awaits approval.
- `test_reading.py:597-653` `TestARunAwaitingApproval` asserts `AWAITING_APPROVAL` is present and `RED_RESULT` absent. This uses a **pull_request** run, which the fix leaves unchanged.
- `test_measure.py:4448-4483` reads online, then offline as provisional.

### Accuracy check (`tasks/shared/ci_timing/accuracy.py`, `reference_figures.toml`)

- `mise run measure:check-ci-accuracy` (`mise.toml:517-520`) runs `check_ci_accuracy` (`measure.py:4121-4169`).
- It reads every measured run through `record_for`, so qualification *is computed*, but no `OutputSelector` (`accuracy.py:287-305`) reads it.
- The check counts 140 `[[figure]]` entries: 119 measured and 21 `left_out` with an allowance.
- `API requests: N` is printed by `counted_refusals()` (`measure.py:3920-3929`).
- The reference `main` prerelease runs (8 for the critical path, plus 7 race-window failures) predate PP-1045.
- Per the PP-1020 Phase 8 notes, six of them were read provisionally under D81: 49681181761, 48971018390, 48438126905, 48289911300, 47709790479 and 47553420469.

### Saved copies and fixtures (`tests/unit/tasks/fixtures/ci-timing/`)

| Fixture | Run | Event | State | Relevance |
|---|---|---|---|---|
| `copies/main/`, `layout-v1/48501144593/attempt-1/` | 48501144593/1 | push/main | completed/failure; `Approve release` cancelled; 5 jobs listed | Only real `main` copy. Its golden `record.json` qualification should be unchanged by the fix (see Summary) |
| `layout-v1/7/attempt-2/` | synthetic 7/2 | pull_request | `waiting`; `taken_awaiting_approval: true` | Only golden copy awaiting approval. Not a `main` run, so unchanged |
| `copies/pull-request/`, `record-example.json` | 49881498629/1 | pull_request | completed/success | Unchanged |
| `copies/experiment/` | synthetic 50000000001 | workflow_dispatch | completed/success | Not push; `NO_REQUIRED_CHECKS_GATE`; unchanged |
| `copies/main/concurrency/.../runs-page-1.json` | listing | push | lists 48438126905 as `waiting` | A listing snapshot only, not a copy |

The four evidence runs have **no copies anywhere**. Their IDs appear only in Markdown under `meta/`.

### Tests and what a synthetic `main`-run test needs

**`test_qualification.py`**
- Every test calls `qualify()` or `required_jobs()` directly. The local helpers are `_job(name, *, os, cpus, conclusion, ran)`, `_macos(...)` and `_green_run()` (L26-67).
- The tests cover: green, 5 CPUs, no CPU count, red, cancelled, skipped, failed-but-completed, missing, all missing, every reason at once, failing non-required job, not-run and Intel macOS, awaiting approval, and no gate.
- `TestRequiredJobs` (L225-293) uses an inline `pull_request` workflow.
- **No test there covers a push run, a `prerelease`, or transitive needs.**

**Elsewhere in the suite**
- No test anywhere asserts a push or `main` run's qualification.
- `test_reading.py` `TestAMainRun` (L509-547) asserts only the critical path.
- The only synthetic push run built end to end is `test_reading.py:569-594`, which uses `FixtureRun(event="push", attempt=2, workflows={HEAD_SHA: GROUP_WORKFLOW})`.

**Doubles available (`doubles.py`)**
- `FixtureRun` (L280-340), `api_job` (L158-184), `awaiting_approval_job` (L187-195) and `attempt_document(event=, status=)` (L134-155). A push attempt gets `head_branch=main`.
- `GROUP_WORKFLOW` (L115-127) is a push workflow with `prerelease` but **no `CI passed` gate**.

**Inline workflow fixtures with a `prerelease`**
- `test_job_graph.py` `MAIN` (L263): `prerelease` needs `[check, assemble-runtime]`, and `ci-passed` needs `check`.
- `test_workflow.py` `GRAPH_WORKFLOW` (L208) has the only transitive shape (`single-need` needs `build`), and it is tested for parsing only.

**What the transitive fixture needs**
- An inline push workflow in which `prerelease` needs `a`, `a` needs `b`, and `b` is not a direct need of `prerelease`. A `ci-passed` gate is also needed, so that the gate reason does not muddy the result.
- To make `b` judged but not required, the gate should need `a` only, or another job.
- Unit level: `qualify` or a new judged-jobs function, called with `_job` records.
- End to end, following `test_reading.py:569-590`:
  - `FixtureRun(event="push", pages=((api_job(...), ...),), workflows={HEAD_SHA: <bytes>})`. Push runs fetch the workflow at the head commit (`workflow_commit.py:36-39`).
  - No `concurrency:` on the prerelease, which avoids holder lookups.
  - Ubuntu labels, or macOS jobs with a CPU-count log line.
  - A skipped job as `api_job(n, name, runner_name=None, conclusion="skipped")`.
  - Then `fetch_run_copy` into `CopySource(tmp_path, writable=True)` and `read_run(RunCopy.open(...), SIGNATURES)`.
- An awaiting-approval `main` run adds `status="waiting"`, an `awaiting_approval_job(n, "Approve release")` and `job_logs={id: log}`, in place of `archives`.
- The approval-outcome fixtures (rejected, timed out, approved then `release` succeeded or failed) need `status="completed"`, the gated jobs' conclusions, and a run conclusion that differs from success. `attempt_document` hard-codes `conclusion="success"` when completed, so it needs a `conclusion` parameter.

## Code References

- `tasks/shared/ci_timing/qualification.py:19-35`: `required_jobs` (D83 listed or instance names)
- `tasks/shared/ci_timing/qualification.py:38-61`: `_cpu_reason`, `_result_reason`
- `tasks/shared/ci_timing/qualification.py:64-96`: `_reasons` order; `qualify`
- `tasks/shared/ci_timing/reading.py:147-152`: `_conclusion` (awaiting approval gives a NotReported conclusion)
- `tasks/shared/ci_timing/reading.py:236-275`: `read_run`, which calls `qualify` and `critical_path_record`
- `tasks/shared/ci_timing/record.py:95-103,247-253`: `completed`, `ran`
- `tasks/shared/ci_timing/record.py:287-293,324-326`: `NonQualifyingKind`, `provisional`
- `tasks/shared/ci_timing/job_graph.py:22,127-128,143-147,231-280`: prerelease key, direct needs, main path selection
- `tasks/shared/ci_timing/workflow.py:127-129,139-165,205-222`: `needs`, `WorkflowJob`, `job_named`, `required_checks_gate`
- `tasks/shared/ci_timing/run_copy.py:57-65,116-121,402-435,454-479`: manifest, per-job logs, replacement, refusal, marking
- `tasks/shared/ci_timing/read_path.py:10-44`: `writable` and `offline` gating; `record_for`
- `tasks/measure.py:3920-3929,3944-3948,4018-4022,4121-4169`: request count, copy source, Provisional line, accuracy task
- `tasks/shared/ci_timing/accuracy.py:287-356,408-421,777-817`: selectors (no qualification), figure fields, evaluation
- `tests/unit/tasks/shared/ci_timing/test_qualification.py:26-67,225-293`: helpers; `TestRequiredJobs`
- `tests/unit/tasks/shared/ci_timing/test_reading.py:509-653`: main-run path, push `FixtureRun` pattern, awaiting-approval reading
- `tests/unit/tasks/shared/ci_timing/test_run_copy.py:614-756,972-1020`: `TestAwaitingApproval`; `TestLayoutVersion1` golden copies
- `tests/unit/tasks/shared/ci_timing/doubles.py:115-340`: `GROUP_WORKFLOW`, builders, `FixtureRun`
- `tests/unit/tasks/fixtures/ci-timing/layout-v1/48501144593/attempt-1/record.json:40-60`: the golden main-run qualification
- `.github/workflows/main.yml:819-1395`: `ci-passed`, `assemble-runtime`, `smoke-runtime`, `prerelease`, `approve-release`, `release`, `build-docs`, `deploy-docs`

## Architecture Insights

- **Event, workflow and jobs are separate concerns at the moment.** The critical path is the only consumer that branches on event and workflow key; qualification is event-blind. Putting the `main`-run test (push plus a workflow with `prerelease`) in one domain function avoids a third, divergent test. The critical path's listed-prerelease test is explicitly left as it is.
- **Qualification rests on two job sets.** The *required* set (the gate's direct needs, D52 and D83) drives the completion reasons. The new *judged* set (the prerelease's needs closure) drives the result and CPU reasons. Both need the same mapping from key to reported name.
- **Byte-for-byte invariants pin behaviour.** Golden `record.json` files are compared as text, so reason order and multiplicity are part of the contract. The fix should keep `RED_RESULT` as one `job=None` reason, emitted first.
- **D81's design makes provisional state transient on disk.** Only an out-of-tree copy (a non-default `--copies` root) survives completion. PP-1027's baseline from `main` runs therefore depends on preserved copies read offline, or on runs read after completion, where the fix makes the gated outcomes irrelevant.

## Historical Context

All entries below are in `meta/plans/2026-12-20-PP-1020-build-the-ci-timing-tool.md` unless another file is named.

**Plan decisions**
- Decision 4 (L246-255): one read path, the copy is the only input, and `record.json` is output.
- Decision 5 (L256-338): the copy layout (the PP-1029 contract), roots, and the D81 exception.
- Decision 8 (L380-388): OS from labels; the CPU rule applies to macOS jobs that ran.
- Decision 9 (L389-399): required jobs are `CI passed`'s needs; a missing gate gives `NO_REQUIRED_CHECKS_GATE`.

**Decision Log entries**
- D46: path kind by event and listed jobs; `PRERELEASE_JOB`.
- D51 (L2897-2913): qualify only when green, complete and on 3 CPUs, listing every reason.
- D52 (L2915-2933): required jobs are `CI passed`'s needs.
- D53 (L2935-2946): the red result names no job.
- D54: whether a job ran comes from its execution time.
- D81 (L3438-3467): a run waiting only on an environment approval is read provisionally.
- D82 (L3469-3491): the request bound for provisional runs.
- D83 (L3493-3520): a required job missing from the run did not complete.
- D88 and D89: path reported only when every job on it succeeded; no gate job finished.
- D94 (L3745-3775): golden layout-1 copies.

**Log conventions**
- The log is append-only (L2077-2079), and the last entry is D100.
- PP-1050 asks for D81's entry to point at the new decision. No entry has a "refined by" field, so the closest fit is an amendment to D81's **Status** line.

**Other documents**
- `tasks/README.md` L958-1208 ("CI timing"): saved copy, unfinished runs, roots, the record, comparing runs, and the accuracy check (log expiry, early to mid March 2027). It does not state the qualification rules.
- `meta/work/PP-1014-...md` L113-118 has the qualifying-run definition: "for the merge target it is a `main` run with its prerelease".
- `meta/work/PP-1029-preserve-the-reference-runs-logs.md` is a draft. Preserved runs are kept "as a tool record or an archive under `meta/`", with no path fixed.
- `meta/work/PP-1027-record-the-ci-baseline-inventory.md` is a draft and is blocked by PP-1050.

## Related Research

- `meta/research/codebase/2026-12-20-PP-1020-ci-timing-tool.md`
- `meta/research/codebase/2026-12-20-PP-1045-ci-cpu-count-and-test-identities.md`
- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md` (reference runs appendix)
- `meta/research/codebase/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`

## Open Questions

1. **Where the evidence copies are preserved.** PP-1029 is a draft, so it fixes no location. Should they be committed now under a provisional path (for example a `meta/` or test-fixture root in layout 1), or held outside the repo until PP-1029 decides? They must be taken while the runs are still `waiting`. GitHub fails the approvals about 30 days after creation, in mid to late January 2027.
2. **The evidence runs' judged macOS CPU counts.** The prerelease itself runs on `macos-latest`. Each judged macOS job's log must show 3 logical CPUs, which PP-1045 logs, for the first acceptance criterion to hold. This can only be confirmed once the copies are taken.
3. **The approval-outcome fixtures** need a completed `attempt_document` whose conclusion is not success. `doubles.attempt_document` would need a `conclusion` parameter.
4. **The D81 pointer.** The work item requires editing D81's entry, which departs from the log's append-only convention. The suggested form is a Status-line amendment.
