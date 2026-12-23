---
type: "pr-review"
id: "331-review-1"
title: "[PP-1062] Count a repetition as landed only when its jobs ran"
date: "2026-12-23T04:07:57+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:331"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "usability", "documentation"]
review_number: 1
pr_number: 331
tags: []
last_updated: "2026-12-23T04:07:57+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #331 - [PP-1062] Count a repetition as landed only when its jobs ran

**Verdict:** COMMENT

This PR moves landing from the gate to each repetition and models it as a pure, immutable core (`RepetitionJobs`, `AttemptRepetitions`, `CancellationStreak`). Each code path hands the judge the jobs it needs, the settled-count bookkeeping does not count an awaited attempt twice, and the E1 regression is reproduced in a test. Across the six lenses no logic error was found that would miscount landed repetitions. The findings are about the vocabulary of the counts, an implicit contract over `AttemptRun.jobs`, the start-again command, and places where the docs and the code count differently.

### Cross-Cutting Themes

- **Implicit "were the jobs read?" contract** (flagged by: Architecture, Code Quality): `AttemptRun.jobs is None` means "trusted success", "startup failure" or "in flight but not read", depending on which tracker method was called. Only a runtime `InFlightJobsNotReadError` guards it.
- **Start-again command** (flagged by: Usability, Correctness, Architecture, Code Quality): the command repeats the commit ids that failed and always includes the plan's timeout. Its CLI spelling also sits in `design.py`, away from `short_form`.
- **Counting vocabulary** (flagged by: Code Quality, Usability): `landed`, `settled`, `counts` and the `LANDED` member name overlapping numbers, so `push` and `runs` print different numbers under "landed repetitions".
- **Docs and code count different things** (flagged by: Correctness, Documentation): the shortage stop counts waits while the README and `--help` say attempts; the failed-repetition section leaves out the in-wait and pre-change-attempt caveats.

### Tradeoff Analysis

- **API cost vs early failure detection**: the waiter reads no jobs, so a failure in the middle of a run surfaces only once the run completes. This keeps polling cost unchanged and is a reasonable choice; documenting it in the README (not just the PR description) would close the gap.

### Strengths

- ✅ `repetition_job.py` is the single source of the repetition job name, shared by the generator's matrix form and the judge, so the two cannot drift apart.
- ✅ Per-repetition judging is a pure, I/O-free core built from frozen dataclasses with guard-clause verdicts (failed > pending > landed > cancelled/skipped/missing).
- ✅ `_settled_besides` + `_settled_after` keep awaited attempts out of the base count and then add their judged settled counts, so nothing is counted twice.
- ✅ The new refusals extend `ChangeRequiredError` / `TransientRefusalError`, so the 1-versus-75 exit-code split carries over unchanged.
- ✅ Each repetition that did not land is named with its reason, its exact job name and the raw status in brackets; a refusal for a run still in flight includes a ready-to-run `gh run cancel <id>`.
- ✅ The tests closely follow the behaviour: the E1 world fixture, every conjunct of `lost_to_cancellation`, the streak threshold and its in-a-row reset, the 101-job paging, and a waiter fake that raises if it ever reads jobs.
- ✅ The generator's `run_unconditionally_and_required_to_pass` rewrite fits the existing pipeline, and no comments were added.

### General Findings

- No general findings beyond the inline comments and the additional findings below.

### Additional Findings

- 🔵 `tasks/ci_experiment/design.py:52` — CLI flag syntax now lives in the design value (`new_slug_command`, `PUSH_COMMAND`), while `short_form` stays in `push.py`; build both commands in one place (Architecture, Code Quality)
- 🔵 `tasks/ci_experiment/history.py:112` — `history.py` now holds trailer parsing, attempt standing, per-repetition judging and refusal wording; consider moving the repetition model into its own module (Architecture, Code Quality)
- 🔵 `tasks/ci_experiment/commands.py:414` — `runs` says the push refuses the slug but not the next step (fix, then start a new slug) (Usability)
- 🔵 `tasks/ci_experiment/push.py:552` — The not-landed suffix is built with a nested f-string here and again in `commands._not_landed_detail`; share one method (Code Quality)
- 🔵 `tasks/README.md:1769` — `cancelled` also covers other unsuccessful conclusions and unfinished jobs, and the raw value follows in brackets; the README says neither (Documentation)
- 🔵 `tests/unit/tasks/ci_experiment/test_push.py:1945` — `test_every_failed_repetition_is_named` does not check that both arms' reasons appear (Test Coverage)
- 🔵 `tests/unit/tasks/ci_experiment/test_commands.py:856` — The `runs` refusal footer is checked only by the substring "refuses"; compare it with `PUSH_REFUSES_A_FAILED_SLUG` (Test Coverage)
- 🔵 `tasks/README.md:1898` — The documented cost of a run with exactly 100 jobs (two pages) has no test; the paging tests use 101 (Test Coverage)

---
*Review generated by /accelerator:review-pr*

## Inline Comments

### `tasks/ci_experiment/design.py:52-68` — Start-again command repeats the revisions that failed
**Severity**: major | **Confidence**: high | **Lens**: Usability, Correctness

🟡 **Usability / Correctness**

`FailedRepetitionError` tells the user to "fix the task, then start a new slug: <command>". That command comes from `new_slug_command`, which uses the recorded `self.base` and `self.candidate`. Both are the full commit ids that `revisions.resolve` recorded when the failed slug was first pushed. A fix is a new commit, so running the printed command with only the slug changed pushes the same failing pair again. That costs one of the day's experiment runs and ends in the same refusal under the new slug.

There is a second problem. After the first push, `timeout_minutes` is read from the plan, and the plan always holds an int: the job's own timeout or the default. So the command always includes `--timeout-minutes N`. If the fix changes the job's own `timeout-minutes`, `_require_no_second_timeout` refuses the printed command.

**Suggestion**: Put a placeholder such as `<fixed-revision>` in place of the failed arm's revision (`--candidate`, or `--base` when the baseline failed), or say plainly that it must be replaced. Include `--timeout-minutes` only when the user passed it.

---

### `tasks/ci_experiment/history.py:300-306` — "landed" and "settled" mean different numbers in different places
**Severity**: major | **Confidence**: high | **Lens**: Code Quality, Usability

🟡 **Code Quality / Usability**

`AttemptRepetitions.landed` counts LANDED plus PENDING outcomes (through `RepetitionStanding.counts`). `settled` counts only `RepetitionStanding.LANDED`. So the enum member called `LANDED` feeds `settled`, not `landed`. In `push.py` the terms get further mixed:
- `_report_settled` takes the settled counts in a parameter named `landed`.
- The push progress line prints the settled counts under the label "landed repetitions:".
- `ci-experiment:runs` prints `landed_repetitions` (pending included) under that same label, and its per-attempt "N of M repetitions landed (K pending)" counts pending repetitions inside N.
- `CancellationStreak.after(settled=...)` is actually given every judged attempt.

This PR exists because "landed" was miscounted. With two near-synonyms, a later change can easily pick the wrong one, and two commands already report different numbers under the same label.

**Suggestion**: Use one term per concept, everywhere. For example, call the LANDED+PENDING tally `counted` (or `landed_or_pending`) and keep `landed` for the LANDED standing. Then rename the parameter, the label and the `after` argument (for example to `judged`) to match. In `runs`, report settled and pending counts separately, e.g. `2 of 5 landed, 1 pending`.

---

### `tasks/ci_experiment/history.py:348-362` — `AttemptRun.jobs is None` has several meanings that the types do not distinguish
**Severity**: major | **Confidence**: medium | **Lens**: Code Quality, Architecture

🟡 **Code Quality / Architecture**

`_judge_of` reads `run.jobs is None` two ways. On a completed run it means "every repetition landed". On an in-flight run it means a programming error (`InFlightJobsNotReadError`, a bare `RuntimeError`). This works only because of an unwritten contract with `runs.py`: `_classified` skips reading jobs only for `success` and `startup_failure`, and `run_for` reads in-flight jobs where `run_listed_for` and `run_status` do not. Nothing in the method names or the types says this.

If `runs.py` ever skips the job read for another conclusion, its repetitions are silently trusted as landed. If a new caller builds an `ArmHistory` from `run_listed_for`, it type-checks and then fails at runtime. Neither module shows this coupling on its own.

**Suggestion**: Put the distinction in the type. For example, use a tagged value such as `JobsRead(RunJobs) | TrustedSuccess | JobsNotRead` in place of `RunJobs | None`, or return different run types from the two tracker methods so that `AttemptRepetitions.judged` accepts only a run it can judge. Renaming `run_for` / `run_listed_for` to say what they read would help too.

---

### `tasks/ci_experiment/push.py:225-234` — Shortage streak counts waits, but the docs say attempts
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness, Documentation

🔵 **Correctness / Documentation**

`CancellationStreak` adds one entry per *wait* and stops at `CANCELLED_WAITS_BEFORE_STOPPING` waits. The README ("after 2 attempts in a row", "stops again after at most 2 more such attempts") and the `push` docstring count *attempts*, and the error message says "waited on N times in a row". One wait can hold several attempts: an `AwaitingRuns` step built by `_awaited_before_macos_pushes` awaits every unsettled attempt in both arms. If both arms are lost in that wait it counts once, so the push can lose 3 attempts before it stops, one more than the documented bound. Each lost attempt spends a day's experiment run.

The README's exit-code paragraph adds a third wording: "their jobs cancelled", where the main text says "one or more cancelled".

**Suggestion**: Either count lost attempts (`len(self.attempts) >= ...`) or describe the rule as "2 waits in a row in which every awaited run completed with none of its repetitions landed and one or more cancelled". Use the same wording in the README, the docstring and the error message.

---

### `tasks/ci_experiment/commands.py:301-307` — `push --help` does not say that a failed repetition ends the slug
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

The `push` docstring, which is the task's `--help` text, still says without qualification: "Re-running any push of a slug pushes only what its arms still lack". It was extended to cover the runner-shortage stop, but not the new refusal with the bigger effect. Once any repetition has failed, every push of the slug, dry runs included, exits 1 and the user has to start a new slug.

**Suggestion**: Qualify the sentence, for example: "...pushes only what its arms still lack, unless a repetition failed: then every push of the slug refuses, naming the command that starts a new slug."

---

### `tasks/README.md:1908-1913` — Failed-repetition section overstates when a failure is detected
**Severity**: minor | **Confidence**: medium | **Lens**: Documentation

🔵 **Documentation**

"Any repetition job concluded `failure` or `timed_out` ... in any run, in flight or completed" leaves out two caveats that the PR description does mention:
- A push already waiting on a run polls with `run_status`, which reads no jobs while the run is in flight. A failure in the middle of a run is therefore caught only once the run completes. Only a new push invocation, which builds its history with `run_for`, sees it earlier.
- Attempts pushed before this change may still carry the job's `continue-on-error`. Such a run can conclude `success` with a failed repetition, and because a successful run's jobs are never read, that failure is never detected.

**Suggestion**: Add a sentence for each, so that someone watching a long macOS push, or resuming an older slug, knows what to expect.

---

### `tests/unit/tasks/ci_experiment/test_runs.py:232` — No test now classifies a `queued` run as in flight
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

This parametrisation lost its `("queued", "success", IN_FLIGHT)` and `("in_progress", "success", IN_FLIGHT)` cases. The new in-flight tests (`test_an_in_flight_run_read_for_a_history_carries_its_listed_jobs`, `test_an_in_flight_run_listed_or_polled_reads_no_jobs`) use only `in_progress`, and no test in `test_runs.py` now uses a `queued` run. Runs sit in `queued` during a runner shortage, which is the case this PR targets. If `status != COMPLETED` were narrowed to `status == "in_progress"`, no test would fail.

**Suggestion**: Parametrise the new in-flight tests over `["queued", "in_progress"]`.

---

### `tasks/ci_experiment/history.py:312-324` — `not_landed` leaves out `ATTEMPT_NOT_LANDED` outcomes
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

🔵 **Code Quality**

`AttemptRepetitions.not_landed` returns only outcomes whose standing is `reasoned` (CANCELLED, FAILED, SKIPPED, MISSING). An outcome whose standing is literally `RepetitionStanding.ATTEMPT_NOT_LANDED` is therefore excluded. The output is right, since those outcomes are meant to get no per-repetition detail, but a reader or a later caller will expect `not_landed` to include every repetition that did not land.

**Suggestion**: Name the property for what it selects, e.g. `not_landed_with_reasons`, and rename `not_landed_described` to match.

---

### `tasks/ci_experiment/history.py:152-160` — `reasoned` / `unreasoned` factories suggest an invariant they don't enforce
**Severity**: minor | **Confidence**: medium | **Lens**: Code Quality

🔵 **Code Quality**

`RepetitionOutcome.reasoned` and `.unreasoned` only forward to the constructor; neither checks that the standing matches. `_outcome` then branches on `job is None` just to choose between them, which amounts to `RepetitionOutcome(repetition, *verdict)`. `job` stays optional even though every reasoned standing has a job, so callers need defensive code such as `_failure_line`'s `"" if outcome.job is None`. The module-level `SKIPPED` / `MISSING` strings also repeat values that `RepetitionStanding` already defines.

**Suggestion**: Either enforce the invariant (for example in `__post_init__`, check that `standing.reasoned == (job is not None)`) or remove the factories and `_outcome` and construct the outcome directly.

---

### `tasks/ci_experiment/push.py:252-264` — Runner-shortage refusal is one long sentence with two overlapping pieces of re-run advice
**Severity**: minor | **Confidence**: medium | **Lens**: Usability

🔵 **Usability**

The `RunnerShortageError` text runs about six clauses in one paragraph (for example "the runs of A, B, waited on 2 times in a row, completed, but ..."). It gives re-run advice twice: "a re-run starts the count afresh and stops again after at most 2 more such attempts", and "once runners are available, re-running continues the experiment: <cmd>". Only the cancelled jobs are on lines of their own. Someone reading this later in a `nohup` log has to dig the next step out of the middle of it.

**Suggestion**: Split it into a one-line summary, then the cancelled jobs, then a single action line, e.g. `once gh run list --status queued is clear, run: <short_form> (it stops again after at most 2 more such attempts)`.

---

## Per-Lens Results

### Architecture
**Summary**: Fits the existing architecture: pure, immutable per-repetition judging, a single job-name contract, and refusals within the existing taxonomy. Weak points: the implicit read-jobs invariant on `AttemptRun`, CLI spelling in `design.py`, and `history.py` growing several responsibilities.
**Comments**: history.py:356-359 jobs-read invariant (minor, high); design.py:52-68 CLI spelling in design value (minor, medium); history.py:112-120 module responsibilities (suggestion, medium).

### Code Quality
**Summary**: Small, focused, immutable units with no comments. The main risk is vocabulary: landed/settled/counts are used inconsistently, and the jobs-is-None meaning is implicit.
**Comments**: history.py:300-306 landed vs settled (major, high); history.py:312-324 not_landed excludes ATTEMPT_NOT_LANDED (minor, high); history.py:348-362 jobs is None overloaded (major, medium); history.py:152-160 factories (minor, high); push.py:552-559 nested f-string duplicate suffix (suggestion, medium); design.py:52-68 CLI syntax in two modules (minor, medium).
**General**: history.py accumulating responsibilities (suggestion).

### Test Coverage
**Summary**: Thorough, behaviour-focused tests, with an E1 regression world and every verdict branch covered. Small gaps.
**Comments**: test_runs.py:232 queued run no longer tested (minor, high); test_commands.py:856 loose "refuses" assertion (suggestion, medium); test_push.py:1945-1953 both-arm reasons unchecked (suggestion, medium).
**General**: exactly-100-jobs paging boundary untested (suggestion).

### Correctness
**Summary**: No logic error found that miscounts landed repetitions. Each path hands the judge the jobs it needs, and the settled bookkeeping avoids double counting.
**Comments**: design.py:52-68 start-again re-issues failed revisions and a recorded timeout (minor, medium); push.py:225-234 streak counts waits, not attempts (minor, medium).

### Usability
**Summary**: Clearer CLI: names each repetition that did not land, and the refusals fit the 1/75 split. Start-again command is the main problem.
**Comments**: design.py:52-68 start-again re-pins failed commits (major, high); push.py:252-264 long shortage message (minor, medium); commands.py:438-440 "N of M landed (K pending)" counts pending as landed (minor, medium; folded into the vocabulary comment); commands.py:414-416 runs gives no next step (suggestion, medium).

### Documentation
**Summary**: README matches the code on landing, the runs line, API cost and the failed-repetition refusal. Small gaps.
**Comments**: README.md:1852-1859 waits vs attempts (minor, medium; merged with correctness); README.md:1908-1913 detection overstated (minor, medium); commands.py:301-307 push --help omits failed refusal (minor, high); README.md:1769-1772 cancelled catch-all and bracket (suggestion, medium).

---
*Review generated by /accelerator:review-pr*
