---
type: "pr-review"
id: "399-review-1"
title: "[PP-1129] Choose the machine of the macOS unit tests, Mac switched off"
date: "2026-12-30T20:33:10+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:399"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["security", "correctness", "test-coverage"]
review_number: 1
pr_number: 399
tags: ["ci", "security", "github-actions", "macos"]
last_updated: "2026-12-30T20:33:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #399 - [PP-1129] Choose the machine of the macOS unit tests, Mac switched off

**Verdict:** COMMENT

**Safe to merge with the switch off: not at this head.** Its own tests end GitHub's runner, so the unit test jobs cannot finish, here or on `main`. Once that is fixed and both jobs are green: yes. In the workflow itself, no existing job needs either new job, both are `continue-on-error`, and the trial job's condition is false without the switch. The required check, the prerelease and the release keep their needs and conditions. Each run gains one small Linux job and one skipped job.

**Safe to switch on for the trial: not yet.** The same fault would end the trial job. The program that registers runners does not exist, one gap in the rules must be closed first, and the live tests of the start check must pass.

### Cross-Cutting Themes

- **Two checks that share one gap** (flagged by: security) — the readers and the start check judge the same fields. Where a field is missing from `JobRun`, neither check makes up for the other.
- **The registrar's reader is less well held than the start check's** (flagged by: security, correctness, test-coverage) — its time limit can be removed with the tests green, it does not tie a run to its pull request, and it disagrees with `pushers.py` about merges. All of it fails closed today, because the start check decides last. Settle it before phase D builds on it.

### Strengths

- ✅ **The start check is out of a pull request's reach.** It is written into the image, owned by root, runs with an empty environment and `python -I`, and takes every error for a refusal. In the source of runner 2.339.1 the hook is the first step, before any action's own code, with a fresh set of variables.
- ✅ **A copied label gives nothing.** The check compares run, job and head commit with the job that the machine was made for.
- ✅ **Any doubt means GitHub's machines.** An unreadable switch or event, a failed or odd answer, a slow one and a crash all leave the trial job skipped.
- ✅ **The trial job holds little.** It has `contents: read`, a read-only cache mode, no artifact step and no secret but the job token, and each has a broken copy that fails.

### General Findings

- 🔵 **Test Coverage**: of 50 further breakages in a scratch copy, 28 were caught and 22 were not. One of the 22 changes nothing in effect. The start check would still refuse other people after all but one of the rest: a second account number added to `allowed.PEOPLE`, which only a reader of the diff can judge. Beyond those named inline: the Mac VM job may gain a `container`, an `env`, `outputs`, a `concurrency` group or other `needs`; another job may ask for a label that only begins with `macos-`; `pull_request_target` may be added to the workflow's events; and the question for active runs may lose its page size or its event filter. An exact list of the job's keys would catch the first group. A concurrency group shared with a release job would matter most, because a waiting trial job could then hold up a release.
- 🔵 **Test Coverage**: `watching.py` is tested, but no test checks the address that it asks. A wrong run or attempt number would pass. Fix it when phase E uses the watcher.
- 🔵 **Test Coverage**: the check for Python 3.12 syntax (`test_on_github.py:40`) leaves out `ci_experiment/mac_vm_label.py` and the packages' `__init__.py` files, which the choosing job imports too.
- 🔵 **Correctness**: `watching.py` and the `watch` task have no caller until phase E, and `run_in_api` and `pushers.py` have none until phase D. The plan places them here and they do no harm. They could also wait for the phase that uses them.

### Additional Findings

- 🔵 `tests/unit/tasks/mac_vm/test_readers.py:222` — The missing-field loop asserts nothing for `user`, `id`, `repo` and `full_name`, the fields that decide who gets in (test-coverage)

### Not proved by this review

Only a live test can show that the runner obeys the start check, which rights the job's token really has, that the cache stays unwritten, how soon GitHub notices a lost machine, and that the tests give the same results in the VM.

## Inline Comments

### `tests/unit/tasks/mac_vm/prepared_guest.py:67-70` — These tests end GitHub's own runner, so CI cannot pass

**Severity**: critical | **Confidence**: high | **Lens**: correctness

`write_the_hook` writes the real hook. When the check refuses, that hook runs `/usr/bin/pkill -KILL -x Runner.Worker`. On a GitHub machine the tests run as the same user as the runner, so each refusal case kills the worker that runs the job. `test_start_hook.py` in #398 does the same.

It fits what happened on this head. "Run unit tests" failed on Ubuntu and on macOS, both times with the test step still "in progress" and no failing test. The Ubuntu log stops in `mac_vm/test_image.py`, shortly before the start check's tests.

**Impact**: `CI passed` cannot pass. After a merge the unit tests would also die on `main`, which stops every prerelease and every other pull request. In the Mac's VM the trial job would kill its own worker too.

**Suggestion**: Give `hook_text` the name of the worker as an argument, and let the tests use a random name of their own. Add a test that no test's hook names `Runner.Worker`. Then show a green run of both unit test jobs.

---

### `tasks/mac_vm/rules.py:34-43` — The rules do not cover everything that decides which code runs

**Severity**: major | **Confidence**: high | **Lens**: security

The rules check the event, the head commit, the workflow, the job and the people. They do not check every input that decides which code a `pull_request` run executes. Both readers and the start check share this gap, so the second check does not make up for the first.

**Impact**: None today: the switch is off and no program registers runners. It must be closed before a runner is registered. The details go to the maintainer privately.

**Suggestion**: Close it in `JobRun` and `admission_of`, with one refusal case for each reader. Rebuild the image afterwards, because the start check runs from the image.

---

### `tests/unit/tasks/mac_vm/test_readers.py:281-285` — The time limit on a push has no test that needs it

**Severity**: major | **Confidence**: high | **Lens**: test-coverage

D14 names this test as its pin, but the test passes without the limit. The run keeps the recorded head commit, and the only push in the list ends at another commit, so the commit comparison refuses it first.

In a scratch copy, three changes to `_action_behind` left the tests green: removing `_followed(...)` for a push, raising the limit from 2 minutes to 2 hours, and removing the comparison of the pushed commit with the run's head.

**Impact**: With any of these, the registrar's reader takes a reopened pull request for a pushed one. The start check would still refuse it, but the first of the two checks would be gone unnoticed.

**Suggestion**: Set both head commits to the pushed commit, as `test_a_push_to_an_open_pull_request_is_a_synchronize` does. Assert that exactly 2 minutes gives `synchronize` and one second more gives `None`. Add a case with a recent push of another commit, and the same pair for `opened`.

---

### `.github/workflows/main.yml:150-161` — With the switch on and no runner, the trial job waits for up to a day

**Severity**: minor | **Confidence**: high | **Lens**: correctness

The watcher is not wired in, so nothing moves or ends a job that no runner takes. `timeout-minutes` counts only from the start of a job. If the switch is set before the registrar serves, or the Mac sleeps, is full or refuses the job, this job stays queued until GitHub gives up after 24 hours.

**Impact**: `CI passed` still reports, so the merge is free. But the run stays unfinished, and GitHub offers "re-run failed jobs" only for a finished run. An unrelated failure then needs a cancel first.

**Suggestion**: Say in the plan's stage 2 and in the description that the switch must not be set before the registrar serves, and that a trial job that nobody takes must be cancelled by hand.

---

### `tasks/mac_vm/readers.py:61-70` — The API reader does not prove that the run belongs to this pull request

**Severity**: minor | **Confidence**: medium | **Lens**: security

A run and a pull request are matched by head branch and head commit only. Two open pull requests from one branch share both.

**Impact**: If the registrar pairs a run with the wrong one of the two, this reader can admit what the start check refuses. That fails closed, but it uses up a VM and counts towards the three refusals that stop the service.

**Suggestion**: Before phase D, compare the pull request's number with the run's `pull_requests` list, and refuse an empty list or one with several entries.

---

### `tasks/mac_vm/readers.py:84-89` — A merge into the branch is admitted by one reader and refused by the other

**Severity**: minor | **Confidence**: high | **Lens**: correctness

`_action_behind` accepts only `push` and `force_push` as the cause of a `synchronize`. `pushers.py` also admits `pr_merge`. When the maintainer merges a stacked pull request into the branch of an open one, the choosing job answers `mac`, and this reader then refuses with "was not opened or pushed to".

**Impact**: The job is chosen for the Mac and never served, so it waits as described for the trial job.

**Suggestion**: Count `pr_merge` as a cause here. `admission_of_pushes` still checks who merged.

---

### `tasks/mac_vm/choosing.py:51-61` — Runs that choose at the same moment all get the one place

**Severity**: minor | **Confidence**: high | **Lens**: correctness

A Mac VM job exists only after its run's `choose-mac` has ended. When several branches are pushed together, each run counts no place taken and each answers `mac`, although `MOST_JOB_VMS` is 1.

**Impact**: The keeper still starts only one VM. The other jobs wait for a busy machine, when the rule says they should go to GitHub's.

**Suggestion**: Record this in the plan as a known cost of the trial, and decide before stage 3 whether to narrow it.

---

### `tasks/mac_vm/walls.py:565` — The "false event" row does not show that a rule refuses

**Severity**: minor | **Confidence**: high | **Lens**: correctness

The control runs with `chosen.json` and a full environment. The refusal runs without `chosen.json` and without a run id, so `answer_to` stops at "cannot be read" before `admission_of` is asked.

**Impact**: An image whose rules admit everybody would still give "proved" for this row.

**Suggestion**: Add a row that uses `allowed_job()` with one changed field, such as another `sender` id, and expects the worker to end. The try and its control then differ in one thing.

---

### `tasks/mac_vm/guest/probe.py:172-178` — The allowed job's stand-in keeps root's groups

**Severity**: minor | **Confidence**: high | **Lens**: correctness

`Popen(user=...)` changes only the user. `rehearse_refusal` in `guest/job.py` also sets `group` and `extra_groups`, as the real runner does.

**Impact**: If a file of the check were readable by `wheel` only, this control would pass while every real job was refused. D16 says that the check runs as the real user.

**Suggestion**: Pass the same `group` and `extra_groups` as `guest/job.py`.

---

### `tests/unit/tasks/test_mac_vm_workflow.py:256-262` — The choosing job's token and surroundings are not pinned

**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

The Mac VM job is held to a full list of rights. The job that chooses is not. In a scratch copy, these changes to `choose-mac` left the tests of all workflows green: removing `GH_TOKEN`, removing the time limit, adding `environment: publish`, adding a value from the pull request's title to the step's `env`, running on `macos-latest`, and adding a job-level `if` that skips it on `main`.

**Impact**: A lost token turns every choice into "GitHub gave no answer" in a green job. Another secret in this step would also go unseen.

**Suggestion**: Assert the step's whole `env`, the pinned `uses` of its checkout, and the exact set of keys of the job.

---

## Per-Lens Results

### Security

**Summary**: The rules fail closed and stop forks, Dependabot, re-runs, other people's branches, a hand-made label and a push between choice and start. One input is not covered. Nothing can be exploited today.

**Comments**:

- 🟡 `tasks/mac_vm/rules.py:34` — The rules do not cover everything that decides which code runs
- 🔵 `tasks/mac_vm/readers.py:61` — The API reader does not prove that the run belongs to this pull request

### Correctness

**Summary**: With the switch off, the workflow changes nothing that exists, but the new tests end GitHub's own runner. The other findings concern later use, and each fails closed.

**Comments**:

- 🔴 `tests/unit/tasks/mac_vm/prepared_guest.py:67` — These tests end GitHub's own runner, so CI cannot pass
- 🔵 `.github/workflows/main.yml:150` — With the switch on and no runner, the trial job waits for up to a day
- 🔵 `tasks/mac_vm/readers.py:84` — A merge into the branch is admitted by one reader and refused by the other
- 🔵 `tasks/mac_vm/choosing.py:51` — Runs that choose at the same moment all get the one place
- 🔵 `tasks/mac_vm/walls.py:565` — The "false event" row does not show that a rule refuses
- 🔵 `tasks/mac_vm/guest/probe.py:172` — The allowed job's stand-in keeps root's groups

### Test Coverage

**Summary**: The start check, the switch and the trial job's shape are well held. The registrar's reader and the choosing job are held less well.

**Comments**:

- 🟡 `tests/unit/tasks/mac_vm/test_readers.py:281` — The time limit on a push has no test that needs it
- 🔵 `tests/unit/tasks/test_mac_vm_workflow.py:256` — The choosing job's token and surroundings are not pinned
