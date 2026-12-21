---
type: "pr-review"
id: "321-review-1"
title: "[PP-1050] Judge a main run on its prerelease so runs awaiting release approval qualify"
date: "2026-12-21T12:32:10+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:321"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation"]
review_number: 1
pr_number: 321
tags: []
last_updated: "2026-12-21T12:32:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #321 - [PP-1050] Judge a main run on its prerelease so runs awaiting release approval qualify

**Verdict:** COMMENT

The rule is implemented correctly for today's `.github/workflows/main.yml`. A `push` run whose workflow has a `prerelease` job passes the result check only when every reported name in the prerelease's transitive needs closure is `success`. A judged job that is missing, skipped, cancelled or still running falls back to its expected instance names and fails `green`. Approval, release, docs and other jobs beside the prerelease are never judged. Pull-request runs keep the whole-run path. All lenses found the code small, pure and well tested. The one substantive concern is latent: for `main` runs, required-job outcomes now depend on the `CI passed` gate's needs and the prerelease's needs staying in step, and nothing enforces that.

### Cross-Cutting Themes
- **Two needs lists now decide a main run** (flagged by: correctness, architecture, documentation). The merge target replaces the whole-run conclusion, but required jobs (the gate's needs) are still checked only for `completed`, which accepts `failure`. Today `ci-passed.needs` (12 jobs) is a subset of `prerelease.needs` (14 jobs), so nothing can qualify wrongly. If a check were ever added to `ci-passed` alone, a `main` run where it failed would qualify. If a check stays in `ci-passed` but becomes PR-only (in the spirit of PP-1035), every `main` run would fail to qualify again. See the inline comment on `qualification.py` for options.
- **What counts as a main run is decided in two places** (flagged by: code quality, architecture). `merge_target_of` (enum + workflow definition) and `job_graph.critical_path_record` (raw `"push"` string + job listing) each decide whether a run is a main run.
- **The two workflow conventions identify jobs differently** (flagged by: code quality, architecture). `PRERELEASE_JOB` is a YAML key and `REQUIRED_CHECKS_GATE` is a display name, and neither constant's name says which.

### Strengths
- ✅ `qualify` and `merge_target_of` stay pure. Only `read_run` gathers inputs, so every case is unit-testable without I/O.
- ✅ `_reported_names` gives `required_jobs` and the merge target one key-to-name mapping, including the instance-name fallback. A judged job missing from the listing is still judged and fails, so an incomplete merge target cannot qualify.
- ✅ `JobRecord.green` is strict (`Reported(SUCCESS)` only), and `needs_closure` ends on cycles and unknown keys.
- ✅ `MergeTarget` is a small value object named in domain terms. Renaming the old function to `_whole_run_result_reason` makes the contrast clear.
- ✅ The tests are thorough. Their fixture mirrors main.yml (a matrix need, a diamond, approval and release, a harness beside the prerelease). Every unjudged failure is paired with its whole-run conclusion. A contract test parses the live `main.yml`. The approval outcome is shown to change neither qualification nor main path, and a golden copy of run 50686327383 checks the read end to end.
- ✅ The README states the rule, a doc test pins its wording, and the work items that could change the merge target are coupled to PP-1050.

### General Findings
- 🔵 **Documentation**: The README's main-run sentence has a small agreement slip ("An approval ..., and every job ..., does not count" should be "do not"), and "its record" could refer to the approval or to the run.


## Inline Comments

### `tasks/shared/ci_timing/qualification.py:107-115` — Required jobs outside the prerelease closure are checked only for completion on a main run
**Severity**: minor | **Confidence**: high | **Lens**: correctness, architecture

🔵 **Correctness / Architecture**

When a merge target exists, the whole-run conclusion is replaced by `merge_target.result_reason`, which covers only `needs_closure(prerelease)`. Required jobs (the `CI passed` gate's needs) are still checked, but only with `job.completed`, and `_COMPLETED_CONCLUSIONS` includes `FAILURE`. The gate job itself is not judged either (a test pins "gate failed" as giving no reason).

Today `ci-passed.needs` is a strict subset of `prerelease.needs`, so the outcome is right. Nothing pins that relationship, and it fails both ways:
- **Qualifying wrongly (correctness):** if a check is added to `ci-passed.needs` but not `prerelease.needs`, a `main` run where it *failed* qualifies.
- **Never qualifying (architecture):** if a suite stays in `ci-passed.needs` but becomes PR-only (in the spirit of PP-1035), every `main` run gets `REQUIRED_JOB_DID_NOT_COMPLETE` even though its merge target is green. This is the same class of failure PP-1050 fixes.

**Suggestion:** Choose one owner for main-run completeness. Either judge `needs_closure(prerelease) | needs_closure(gate)` when both exist, or limit the required-job check to the merge target on main runs and document that. Alternatively, add a contract test that `ci-passed.needs ⊆ needs_closure(prerelease)` in the live `main.yml`, so drift fails a unit test.

---

### `tasks/shared/ci_timing/qualification.py:62-71` — What counts as a main run is decided in two modules
**Severity**: minor | **Confidence**: high | **Lens**: code-quality, architecture

🔵 **Code Quality / Architecture**

`merge_target_of` treats a run as a main run when `event is RunEvent.PUSH` and `workflow.prerelease()` finds the key in the workflow definition. `job_graph.critical_path_record` makes the same decision separately: `attempt.event == _PUSH` (a raw string) and `JobGraph.prerelease()` over the listed jobs. Each module also walks the needs closure in its own way.

**Impact:** A change such as PP-1026 splitting the prerelease could update one of these and not the other. A record would then describe a main path but be qualified by the whole-run rule, or the reverse.

**Suggestion:** Give the concept one home, for example `Workflow.main_target(event)` or a small domain type built once in `read_run`, and use it in both places (with `RunEvent` rather than raw strings in `job_graph`).

---

### `tasks/README.md:1068-1069` — 'Required jobs' is undefined and the missing-gate rule is not stated
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

The paragraph says "its required jobs all completed" but never says that required jobs are the needs of the `CI passed` gate, or that a workflow without that gate never qualifies (`NO_REQUIRED_CHECKS_GATE`). "Completed" is also narrower than a reader may expect: success or failure counts, but skipped, cancelled or missing does not.

**Suggestion:** Add one clause, for example: "its required jobs (those the `CI passed` gate needs) all finished, succeeding or failing, and a workflow with no such gate never qualifies".

---

### `tasks/README.md:1072-1075` — "Every job after or beside the prerelease does not count" overstates the code
**Severity**: suggestion | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The merge target replaces only the result check and narrows the CPU check. Every required job must still finish, whether or not the prerelease needs it, and the gate rule still applies. Today the outcomes match because the gate's needs sit inside the prerelease's closure, but the sentence claims more than the code does. There is also an agreement slip: "An approval ..., and every job ..., does not count" should read "do not".

**Suggestion:** Limit the claim to the result and CPU checks, and say that the required jobs must still have finished.

---

### `tasks/shared/ci_timing/qualification.py:120` — `None` stands for 'judge the whole run', so `_reasons` branches on it twice
**Severity**: suggestion | **Confidence**: medium | **Lens**: code-quality

🔵 **Code Quality**

`merge_target: MergeTarget | None` uses `None` to mean "judge the whole run". `_reasons` checks it twice, once to choose the result reason and again here, and 14 older tests now pass `merge_target=None` explicitly.

**Suggestion:** Consider a named whole-run judgement, for example `WholeRun(conclusion)`, that has the same `result_reason(jobs)` and `judges(job)` methods as `MergeTarget`, so `_reasons` has no `None` branches.

---

### `tasks/shared/ci_timing/workflow.py:19` — `PRERELEASE_JOB` is a key, but its neighbour `REQUIRED_CHECKS_GATE` is a display name
**Severity**: suggestion | **Confidence**: high | **Lens**: code-quality, architecture

🔵 **Code Quality / Architecture**

`prerelease()` matches by YAML key (`_job_keyed`), and `required_checks_gate()` matches by display name (`listed_names`). The constants sit side by side, and neither name says which kind of identifier it is, so a maintainer cannot tell which rename in `main.yml` would break the tool.

**Suggestion:** Name them by kind, for example `PRERELEASE_JOB_KEY` and `REQUIRED_CHECKS_GATE_NAME`, or identify both jobs the same way.

---

### `tests/unit/tasks/shared/ci_timing/test_qualification.py:711` — Test name says 'as today', which will go stale
**Severity**: suggestion | **Confidence**: high | **Lens**: code-quality

🔵 **Code Quality**

After this merges, `..._gives_the_same_reason_as_today` has nothing to compare against. Name the behaviour instead, for example `test_a_judged_macos_job_off_three_cpus_gives_its_cpu_reason`.

---

### `tests/unit/tasks/shared/ci_timing/test_qualification.py:513-529` — The judged set is spelled out literally even though `JUDGED` exists
**Severity**: suggestion | **Confidence**: medium | **Lens**: code-quality

🔵 **Code Quality**

This test lists the six judged names as literals, while `test_a_judged_job_missing_from_the_listing_is_judged_by_instance_name` uses `MergeTarget(self.JUDGED)`. Pick one form, so the two copies of the expected set cannot drift apart.

---

## Per-Lens Results

### Correctness

**Summary**: The rule is sound for the current `main.yml`. Judged jobs that are missing, skipped, cancelled or still running fall back to instance names and fail `green`. Cycles and unknown keys in `needs_closure` end safely, and PR runs keep the whole-run path. One gap is latent: a required job outside the prerelease closure, or the gate itself, is no longer judged on its result for push runs.

**Strengths**: the instance-name fallback; a strict `green`; a cycle-safe closure; a prerelease success already implies its needs succeeded (implicit `success()`); no new UnmappedJobError path; the CPU rule narrowed only under a merge target.

**Comments**: qualification.py:62-71 (minor/high) — the gate and required jobs outside the closure are not judged on result (merged into the inline comment at 107-115).

### Architecture

**Summary**: Qualification stays a pure function, and the workflow conventions now live in one module. Risks: two modules decide what a main run is, a main run depends on two needs lists, and the two conventions identify jobs differently.

**Strengths**: functional core and imperative shell; a shared `_reported_names`; `PRERELEASE_JOB` moved to workflow.py; a contract test against the live main.yml; couplings recorded in the work items.

**Comments**: qualification.py:62-71 (minor/high) — the main-run test is duplicated. qualification.py:107-115 (minor/medium) — main-run qualification depends on the gate's needs. workflow.py:225-226 (suggestion/high) — the conventions identify jobs differently (merged into the workflow.py:19 comment).

### Code Quality

**Summary**: The production change is small and well factored. Concerns: the main-run rule appears twice, and `None` stands for the whole-run judgement.

**Comments**: qualification.py:62-71 (minor) — duplicate main-run rule. qualification.py:107-111 (suggestion) — the None sentinel, posted at line 120. workflow.py:19 (suggestion) — constant naming. test_qualification.py:711 (suggestion) — "as today". test_qualification.py:513-529 (suggestion) — literal set vs `JUDGED`.

### Test Coverage

**Summary**: The tests pin the rule well: the transitive closure (chain and diamond), red, skipped, cancelled and missing judged jobs, unjudged jobs whatever their outcome, unchanged CPU, required and gate reasons, approval-outcome invariance, and the golden copy end to end.

**Comments**: reading.py:278 (minor) — claimed that no `read_run` test covers a pull-request run of a workflow with a prerelease. **Dropped after verification**: the `pull-request` fixture copy is an `event: pull_request` run whose workflow defines `prerelease`. `test_a_green_run_lacking_required_jobs_names_only_those_jobs` reads it through `read_run` and asserts only required-job reasons. Passing the wrong event would add RED_RESULT and turn that test red.

### Documentation

**Summary**: The README paragraph's core claims match the code. Two small gaps: "required jobs" is undefined and the missing-gate rule is not stated, and "beside the prerelease does not count" overstates the code.

**Comments**: README.md:1068-1069 (minor), README.md:1070-1075 (suggestion; posted at 1072-1075).

---
*Review generated by /accelerator:review-pr*
