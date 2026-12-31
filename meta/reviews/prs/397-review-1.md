---
type: "pr-review"
id: "397-review-1"
title: "[PP-1129] Leave Mac VM jobs out of the CI timing tools"
date: "2026-12-30T20:00:59+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:397"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality"]
review_number: 1
pr_number: 397
tags: ["ci", "ci-timing"]
last_updated: "2026-12-30T20:00:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #397 - [PP-1129] Leave Mac VM jobs out of the CI timing tools

**Verdict:** COMMENT

Safe to merge. With no Mac VM job in a run, every report I compared is the same as on `main`. With one, a lost lane or check is still reported. The 10 findings are small: four gaps in how such a job is reported or recognised, one suggestion about upper and lower case, and 5 tests that do not catch the removal of what they seem to cover. None affects today's runs, because no workflow here has the label.

### What was checked

- **Same reports as before.** `main` (b781dad0) against 12160040, offline, on the 14 saved runs that the description names:
  - the 14 records are byte-identical
  - so are 6 comparisons (macOS and Ubuntu, pull request and `main` runs, pooled and by speed class), 2 coverage reports, the release estimate and the accuracy check
- **Baseline index and accuracy check on real data.**
  - The accuracy check gives the same output. Only 21 of its figures could be judged. The other 238 need runs that are not saved.
  - A full regeneration of the baseline inventory needs runs that are not saved. I ran its parts (figures section, checks, lanes, tests, label comparison) on the 7 saved runs of the set. The output is the same, apart from the new empty field.
- **Hidden losses.** I gave the macOS unit test job of real runs the Mac VM label:
  - the comparison says `rejected` and names each lane that no candidate ran
  - the coverage check fails, lists the runs apart and names the job and the reason
- **Labels.** `macos-latest` with a Mac VM name still counts. `accelerator-mac-vm` without the last hyphen, and a label that only contains the prefix, are not taken for one. An unknown expression after the prefix still stops the inventory.

### Strengths

- ✅ One predicate decides, from the label alone. Every tool uses it.
- ✅ Each exclusion has its own reason, and the run does not qualify. A slow or failed VM job cannot enter a sample unseen.
- ✅ A skipped job changes nothing: the run still qualifies and still has a critical path.

### General Findings

- 🔵 **Code Quality**: the two `mac_vm_label.py` modules are both needed. The gate of the experiments runs from a copy of `tasks/ci_experiment` alone, so the definition must be there. A test forbids `ci_timing` to import from outside `tasks.shared`, so the re-export must be there. A test proves that both are the same function. No change needed.

### Additional Findings

- 🔵 `tasks/shared/ci_timing/speed_calibration.py:254`: no test has a skipped Mac VM repetition. Changing `ran_in_a_mac_vm` to `runs_in_a_mac_vm` fails no test (Test Coverage)
- 🔵 `tests/unit/tasks/shared/ci_timing/test_job_graph.py:746`: the skipped "Mac VM" job in this test has the default label `ubuntu-latest`, so the test does not check what its name says. `test_mac_vm_run.py` does cover the case (Test Coverage)
- 🔵 `tasks/shared/baseline_inventory/index_document.py:1024`: the count is tested with one job only. Printing a fixed `1` fails no test (Test Coverage)
- 🔵 `tasks/shared/ci_timing/record.py:315`: `runs_in_a_mac_vm` is true for a job that never ran, and differs from `ran_in_a_mac_vm` by one letter. `asks_for_a_mac_vm` would be clearer (Code Quality)

## Inline Comments

### `tasks/shared/ci_timing/figure_gathering.py:87`: A failed Mac VM job is reported as "Failing candidate tasks: none"

**Severity**: minor | **Confidence**: high | **Lens**: Correctness

`failing_tasks` reads its jobs through `compared_jobs`, so a task that failed in a Mac VM job is dropped. The left-out entry does not give the job's result either.

I added a failed Mac VM job to one candidate run of an otherwise equal Ubuntu comparison, made from a saved run. The report says `Failing candidate tasks: none` and `Verdict: within noise`. The only trace is a line that says the job runs in a VM.

Keeping the failure out of the verdict is a fair choice, and a test pins it. But the sentence "none" is wrong, and a trial job with `continue-on-error` does not turn the run red either.

**Suggestion**: keep the verdict, and add the job's conclusion to its left-out line.

---

### `tasks/shared/baseline_inventory/figures.py:262`: The baseline index can never print its line about Mac VM jobs

**Severity**: minor | **Confidence**: high | **Lens**: Correctness

`assembly.py` calls `pipeline_figures(pipeline, runs.the_set)`. A run in which a Mac VM job ran now has the reason `JOB_RAN_IN_A_MAC_VM`, and `refuse_unqualified_runs_in_the_set` refuses every run in the set that has such a reason. So `mac_vm_jobs` is always empty in a real index, and `_mac_vm_jobs` in `index_document.py` prints nothing.

I checked both halves with the saved run of `test_mac_vm_run.py`: `baseline_qualification` says it does not qualify, while `pipeline_figures` lists its job. The tests pass because they call `pipeline_figures` directly, or put the field in by hand.

**Suggestion**: gather the jobs from `(*runs.the_set, *runs.left_out)`, as `off_three_cpu_sections` does, or remove the field, the paragraph and their tests.

---

### `tasks/ci_experiment/actions_state.py:299`: A run that waits only for a Mac VM still blocks experiments

**Severity**: minor | **Confidence**: medium | **Lens**: Correctness

The Mac VM jobs leave `jobs`, but `in_progress` and `last_active` still come from the status of the whole run.

I built three pull request runs with status `in_progress`. In each, the GitHub job is finished and one `accelerator-mac-vm-…-unit` job has been queued for nine hours. The gate answers `3 against a limit of 2 real runs in progress`, breached. `last_active` is "now", so the macOS limit also stays at 1 instead of 2.

This errs on the safe side: it can only hold an experiment back. But it contradicts "Such a job does not count towards the limits on GitHub's machines".

**Suggestion**: when a run's only unfinished jobs are Mac VM jobs, give it `in_progress=False` and `last_active=run.updated_at`. Or state the limit in the description.

---

### `tasks/shared/baseline_inventory/workflow_jobs.py:60`: A Mac VM label in a matrix or in a `labels:` mapping is not recognised here

**Severity**: minor | **Confidence**: high | **Lens**: Correctness

This property reads only the raw `runs-on`. The generator also reads `matrix.os` and `runs-on: {group, labels}`, and the run record reads the resolved label. So the tools disagree on two forms:

- `runs-on: ${{ matrix.os }}` with `os: [accelerator-mac-vm-1-x]` gives `False` here
- `runs-on: {group: g, labels: [accelerator-mac-vm-1-x]}` gives `False` here

In both cases `os_of` then raises `UnreadableRunnerOsError`, so the failure is loud and hides nothing. The form that the plan uses is recognised.

**Suggestion**: decide per instance from its resolved labels, or say in the plan that only the plain form is supported.

---

### `tasks/ci_experiment/mac_vm_label.py:6`: The label test depends on case; GitHub's matching does not

**Severity**: suggestion | **Confidence**: high | **Lens**: Correctness

GitHub matches runner labels without regard to case. With `Accelerator-Mac-VM-1-unit`, `asks_for_a_mac_vm` returns `False`: `qualification.py` gives no Mac VM reason, so a green run counts as a sample although a job ran in the VM. `actions_state.py` counts the job as a macOS job of GitHub's.

No workflow writes the label that way, so this is only a guard against a typing slip.

**Suggestion**: compare `label.lower()`, and give `_MAC_VM_LABEL_OF_THE_RUN` `re.IGNORECASE`.

---

### `tasks/shared/ci_timing/baseline_inventory.py:570`: No test fails when the guard in `lane_references_of` is removed

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

I changed this line back to `if not job.ran:` and the tests of this module, of `baseline_inventory` and of `test_observations.py` stayed green. The new coverage test does not reach the line, because `_jobs_read` removes the job first.

The baseline inventory calls this function directly. Without the guard, a Mac VM job with lanes stops it with `UnreadableRunnerOsError`.

**Suggestion**: in `TestLaneReferencesOfARun`, assert that a record with an ordinary job and a `mac_vm_job_record` with a lane gives the same references as the ordinary job alone.

---

### `tasks/shared/baseline_inventory/checks.py:82`: No test fails when the guard for skipped steps is removed

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

I deleted these two lines and all tests of `baseline_inventory` stayed green. `_unrun_steps` is called only for the runtime-pin-guard run, and `TestAMacVmJob` puts its job only in the pull request run and the main workflow. So its "skipped" step never gets here.

**Suggestion**: add a case in which the guard workflow holds the Mac VM job. If a scheduled workflow will never hold one, remove the guard.

---

### `tasks/shared/baseline_inventory/runner_labels.py:59`: No test fails when the guard for recorded labels is removed

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

I deleted these two lines and all tests of `baseline_inventory` stayed green. In `test_a_mac_vm_job_keeps_old_and_new_runs_comparable` the job's name is not in the baseline, so `expected` is `None` and the old condition already lets it pass.

The guard matters only when a Mac VM job has the same name as an ordinary baseline job. That is the case "the label alone decides".

**Suggestion**: replace the recorded `Run E2E tests (macos-latest)` job with `mac_vm_job_record(E2E_MACOS)` and assert that nothing is refused.

---

### `tasks/shared/baseline_inventory/workflow_jobs.py:35`: A literal Mac VM label in a workflow is not tested

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

I replaced this line with `return False` and all tests of `baseline_inventory` stayed green. Every positive example uses the one string with `${{ github.run_id }}`.

**Suggestion**: add a job with a literal label and one with `[self-hosted, accelerator-mac-vm-1-unit]`. Both must be recognised.

---

### `tasks/ci_experiment/generator.py:177`: The offer of supported jobs is not tested for a matrix that holds the label

**Severity**: suggestion | **Confidence**: high | **Lens**: Test Coverage

I replaced `_every_label_of(job)` with `_runner_labels_of(job)` here and the generator's tests stayed green. `test_a_job_whose_matrix_holds_a_mac_vm_is_refused` checks only the refusal. A refusal could then offer a job that the generator refuses too.

**Suggestion**: add `assert "test-unit" not in supported_job_ids(arm)` to that test.

---

## Per-Lens Results

### Correctness

**Summary**: the label is read before any operating system, and a run without it gives the same output as before. No case was found in which a lane or check that moved to the VM disappears silently. Five small findings, all inline.

### Test Coverage

**Summary**: most changed lines are pinned. The lens rated the missing test for `lane_references_of` as major. It is recorded here as minor, because the code itself is right. Each gap reported as surviving was confirmed by making the change in a scratch copy and running the related tests.

### Code Quality

**Summary**: small, consistently named and easy to follow. One naming suggestion. Both label modules are needed.
