---
type: "pr-review"
id: "336-review-1"
title: "[PP-1063] Judge experiment arms within each runner speed class and top up the thinnest"
date: "2026-12-24T13:59:18+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:336"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "usability", "documentation", "safety"]
review_number: 1
pr_number: 336
tags: []
last_updated: "2026-12-24T13:59:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #336 - [PP-1063] Judge experiment arms within each runner speed class and top up the thinnest

**Verdict:** COMMENT

The per-class machinery is sound. Placement compares exact fractions against closed spans and gives every left-out job a typed reason. `overall_verdict` rejects first and then needs a judged class, so a thin class can never give an acceptance. The top-up's cap counts each repetition number once across strata, and alternation always has an arm to pick. The pooled rule is isolated and marked by a validated invariant. Two paths still judge across runner speeds without a marker: a macOS critical path includes unplaced ubuntu jobs, and an uncalibrated stratum is judged as one class with the per-class 2 s floor. The rest are test gaps on the two new rules (the floor's boundary, summed shortfall), bounds on the top-up's refusal, and documentation drift.

### Cross-Cutting Themes

- **Judging across speeds without a marker** (flagged by: correctness, architecture, safety) — I checked every path the lenses found. Only two judge across runner speeds unmarked. (1) A macOS critical path's ubuntu jobs are never placed, though ubuntu now has two classes. (2) An uncalibrated stratum (every macOS stratum today, or all strata if the calibration file goes missing) is pooled by speed but gets the per-class 2 s floor and `pooled_across_speed_classes: false`. `--pooled-stratum` and the uncalibrated text line are explicit. Every other per-class figure comes only from `in_class` placements.
- **Two copies of one rule** (flagged by: code quality, architecture) — the label-to-OS rule (`Stratum.of_runner_os` and `reading.operating_system_of`), the recalibration reasons (`remedy_for` and `sets_recalibration_needed`), the A/A decision and cap (`_announce_the_target` and `_target_of`/`ClassCounts.cap`), and the admission preamble (`compare_arms` and `compare_arms_pooled`). Push and compare-ci have to agree, and today they agree only because they were written together.
- **Push and compare-ci disagree on what is enough** (flagged by: architecture, usability) — push's per-class target is `--repetitions`, while compare-ci's minimum is a fixed 5 per arm.

### Tradeoff Analysis

- **Safety vs the settled floor**: the 2 s floor is the user's decision, and I have not questioned it. What is open is only whether it was meant to reach uncalibrated strata, which D76 does not say. Either answer is fine once it is recorded and visible in the document.

### Strengths

- ✅ Exact arithmetic on closed spans. The tests at 1.3 and 1.4 s would fail if `exactly` became `Fraction(float)`.
- ✅ `overall_verdict` is a small pure function, pinned by a 13-row decision table. Guards and rejected classes come before too few runs, and having no judged class gives too few runs, never within noise.
- ✅ `RunnerSpeedClassification` is a narrow protocol with calibrated and uncalibrated implementations. Both compare-ci and the top-up receive it rather than build it.
- ✅ Moving `Stratum`, `LeftOutReason` and the figure gatherers out of `comparison.py` removes the inverted dependency, and an import test enforces the direction.
- ✅ `comparison_pooled.py` keeps PP-1017's rule apart. The document's judgement is a tagged union, and a validator ties the pooled flag to it.
- ✅ The top-up is a pure core (`ClassCounts`/`StratumCounts`) behind a `TopUpTarget` policy, chosen once per step. Unsettled attempts are awaited before any push is worked out, and the wait runs outside the push lock.
- ✅ The `room_under_cap` frozenset counts a repetition in two strata once, and the tests pin it (14 left for a shared repetition).
- ✅ `speed_records.py` separates transient failures from ones that need a change, and every request goes through the reserving transport.
- ✅ The ledger's calibration arithmetic holds when recomputed: the spans are the observed spans widened by 0.0045, and the single-core gap of 0.0141 is 1.57 times twice the band.

### General Findings

- 🔵 **Correctness**: `load_calibration_file` does not check that classes are ordered fastest first and do not overlap, though placement (`classes[0]`/`classes[-1]`, the `between` unpacking) and the tie to the faster class depend on it. Only `test_committed_calibration.py` checks the committed file. Consider having the loader refuse such a file.
- 🔵 **Safety**: a class too thin to judge is not judged at all, so a large regression in it does not affect the overall verdict when another class is within noise. Consider an advisory line ("looks regressed, too thin to judge").
- 🔵 **Safety**: `LandingStreak` resets with each invocation, so a wrapper that retries after `RepetitionsNotLandingError` gets 3 more attempts each time. The error needs a change, so this is low risk.
- 🔵 **Usability**: the report and the version-2 document give each class's run counts but not which runs or jobs were judged in it.
- 🔵 **Usability**: a runner-label left-out does not name the job's label or the calibrated one. The count of speed left-outs by reason is printed only when no class is judged. The per-class report never states the 2 s floor (the PR notes this).
- 🔵 **Usability**: `AnotherArmCanPush` gives no command to run. "Raise the cap with" actually raises `--repetitions`. `RepetitionsCannotBePlacedError` re-runs the same slug even when its remedy is a new slug. `RepetitionsNotLandingError` prints `ci-experiment:runs --slug …` without `mise run … --`, so it cannot be copied as is.
- 🔵 **Documentation**: the README says "every push opens with" the per-class target line, but an A/A push prints `target: <n> landed repetitions per arm`. The `--repetitions` help likewise describes only the per-class target.
- 🔵 **Documentation**: the work item says the floor applies "on time figures", but the critical path, also a time figure, has no floor (D76 and the README say so correctly).
- 🔵 **Documentation**: the README's "every macOS stratum, which is one class by design" reads as permanent, but `calibrate-speed --write` can write a macOS entry.
- 🔵 **Code Quality**: `compare_arms` builds `left_out` from two mutable sinks spliced at a saved list index, so the order depends on when the side effects run. In `path_class`, the second `isinstance(path, Reported)` check cannot fail after `critical_path_seconds`. `ClassCounts.count`, `class_to_top_up` and `unplaced_reasons` are used only by tests. A speed class is a bare `str` throughout.
- 🔵 **Test Coverage**: no test covers `ClassCounts.target_met` across two strata (`all` to `any` passes), a figure between the 2nd and 3rd of three classes, or the `SpeedRecordsUnreadableError` branch (a refusal that needs a change) of `SpeedRecords._record_of`.

### Additional Findings

- 🔵 `tasks/shared/ci_timing/speed_classes.py:170-187` — the unpacking assertions would fail with a `ValueError` that names neither the job nor the part (code quality)
- 🔵 `tasks/ci_experiment/push.py:423-433` — the A/A decision and the cap are worked out again outside the top-up policy (code quality)
- 🔵 `tasks/ci_experiment/speed_class_counts.py:68-73` — the reasons that need recalibration are listed twice (code quality)
- 🔵 `tasks/shared/ci_timing/comparison_pooled.py:61-83` — the pooled and per-class comparisons copy the same admission preamble (code quality)

## Inline Comments

### `tasks/shared/ci_timing/comparison.py:574-595` — A macOS critical path takes in the ubuntu jobs on it without placing them in a speed class
**Severity**: major | **Confidence**: medium | **Lens**: Correctness

🟡 **Correctness**

`path_class` places a critical path only by `classed.placements`, which holds the macOS stratum's admitted jobs. A critical path crosses both OSes (`refuse_a_critical_path_outside_macos` says so), and `Gathering.critical_path_seconds` skips every path job the stratum does not hold, so the ubuntu jobs on the path are never placed. Yet `path.value.execution_seconds` still includes their time.

This was harmless while ubuntu was one class. With this PR ubuntu is calibrated into `fast` and `slow`, so a macOS critical-path figure, and a critical-path regression check in a macOS class, is now decided partly by the ubuntu runner draw. Nothing in the report or the document says so. This is the one route I found that judges across speed classes without a marker. Decision 21 and the README both say "every job *of the stratum* on it", so it is stated, but its consequence after calibration is not.

**Suggestion**: place each path job with its own stratum's classification and judge the path only when the calibrated strata's jobs on it each fall in one class, leaving it out (`PATH_SPANS_SPEED_CLASSES` or a new reason) otherwise. At the least, record the pooling in D54/D21 and the README and print a warning line on a critical-path comparison.

---

### `tasks/shared/ci_timing/comparison.py:642-652` — An uncalibrated stratum is judged across runner speeds with the per-class 2 s floor, and is not marked pooled
**Severity**: major | **Confidence**: medium | **Lens**: Architecture, Safety

🟡 **Architecture / Safety**

`_judge_class` always applies `REGRESSION_FLOOR_SECONDS`. With `UncalibratedClassification` (today every macOS stratum, and every stratum if the calibration file is missing, since `load_calibration_file` then returns no entries), all reported jobs land in `every runner (uncalibrated)` and are judged with the floor, while the document says `pooled_across_speed_classes: false`.

D76 justifies the floor by within-class noise and keeps `--pooled-stratum` without it. An uncalibrated stratum is pooled by speed, but gets the more lenient rule. So a macOS task rise of up to 2 s, or a job up to 2 s past the baseline maximum, now comes back within noise from a mixed-speed comparison, where before this PR it was rejected. Only the `stratum not calibrated` text line and `calibration: null` show this; a JSON reader checking the pooled flag sees a per-class judgement.

The floor itself is settled. The question is whether it was meant to reach uncalibrated strata, which D76 does not say.

**Suggestion**: make the floor a property of the classification (e.g. `UncalibratedClassification` carries `NO_REGRESSION_FLOOR`). Or, if the floor should reach them, record that in D76 and add an explicit uncalibrated marker to the document next to the pooled one.

---

### `tasks/shared/ci_timing/comparison.py:339-347` — No test sits on the 2 s floor's boundary
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage

🟡 **Test Coverage**

The per-class tests put a job at baseline max + 1.5 s and + 2.5 s (`test_per_class_a_job_regresses_only_2_s_past_the_baseline_maximum`), and a task at +1.28 s, +2.08 s, +2.5 s and +3 s at 4%. Any floor between about 1.5 s and just under 2.08 s passes all of them. A `<` against `<=` slip on the floor side of `max(...)` would not fail either. The exactly-5% test now binds only in its pooled instance, because 10.20 s to 10.71 s is far under the floor per class.

**Suggestion**: add per-class boundary cases: a task 20.0 s to 22.0 s (more than 5%, exactly 2 s) is no regression, and 20.0 s to 22.01 s is one; a job exactly baseline max + 2.0 s is no regression, and + 2.01 s is one. Optionally add a baseline of 40 s, where the 5% limit and the floor meet.

---

### `tasks/ci_experiment/speed_class_counts.py:186-192` — No test tells the summed shortfall apart from the largest-arm shortfall
**Severity**: major | **Confidence**: high | **Lens**: Test Coverage

🟡 **Test Coverage**

`class_to_top_up` chooses by the shortfall summed over both arms. In the E1 draw test and the tie test, the sum and the largest single shortfall pick the same class, so replacing `sum` with `max` passes the suite. This rule decides where the experiment's runner budget goes, and it is otherwise only checked by the live top-up after merge.

**Suggestion**: add a draw where the two disagree, e.g. fast short (2, 2) (sum 4, largest 2) and slow short (3, 0) (sum 3, largest 3). Assert `slow` and the resulting pushes.

---

### `tasks/ci_experiment/speed_class_counts.py:148-159` — Some unplaceable repetitions get past RepetitionsCannotBePlacedError and push to the 3x cap
**Severity**: minor | **Confidence**: medium | **Lens**: Safety

🔵 **Safety**

A landed repetition with no job for the OS (`repetition.jobs.get(os) is None`) is skipped. It is neither placed nor unplaced, yet it still takes room under the cap through `ClassCounts.landed`. `unplaceable()` also fires only while `placed_count(arm) == 0`, so once one repetition has been placed, a probe that breaks mid-experiment never triggers the refusal. In both cases the shortfall never shrinks, and push keeps topping up until the cap stops it at `ClassesTooThin`. That can be up to 3x the target of experiment runs per arm, including hosted macOS minutes, for a fault the refusal exists to catch.

**Suggestion**: record a repetition with no matching job as unplaced, under a reason of its own. Consider refusing when the repetitions landed since the last placement reach the target, rather than only when nothing was ever placed.

---

### `tasks/ci_experiment/speed_class_counts.py:177-181` — The top-up target is not tied to compare-ci's minimum of 5 runs per arm
**Severity**: minor | **Confidence**: high | **Lens**: Architecture, Usability

🔵 **Architecture / Usability**

`target_met` compares against `--repetitions`, while `_judge_class` calls a class too thin below `MINIMUM_RUNS_PER_ARM` (5). The two agree only because `DEFAULT_REPETITIONS = 5`, and nothing refuses a lower target. With `--repetitions 3`, push says the target is met in a speed class of every stratum and exits 0, while compare-ci says every class is too thin and tells the user to re-run push. The user can go round between the two.

**Suggestion**: import `MINIMUM_RUNS_PER_ARM` (the allowed dependency direction) and either refuse a per-class target below it or warn that compare-ci will call such classes too thin.

---

### `tasks/shared/ci_timing/comparison.py:640-643` — A class with no runs of the figure under test drops its placed jobs from the report without an entry
**Severity**: minor | **Confidence**: medium | **Lens**: Usability

🔵 **Usability**

`_judge_class` returns `None` when neither arm has a value of the figure under test in a class, and the class is dropped. Jobs placed in that class are `Placed`, so they get no `LeftOut` entry either. In a multi-job comparison (e.g. two `main` runs), a job that drew `slow` while the figure under test only drew `fast` disappears from both the class sections and the Left out list, and its figures go unjudged.

**Suggestion**: keep such a class in the report with a line like `Speed class slow: no runs of the figure under test; N placed jobs not judged`, or give those jobs a left-out entry.

---

### `tasks/ci_experiment/speed_class_counts.py:338-344` — target_with_room picks the arm by its shortfall, not by the target it needs
**Severity**: minor | **Confidence**: medium | **Lens**: Correctness, Code Quality

🔵 **Correctness / Code Quality**

The formula `ceil((needed - target) / (3 - 1))` is right for one arm, but the arm is chosen by `max(Arm, key=self.wanted_push)` (and named `shortest`). The target an arm needs depends on `landed + wanted`, not on `wanted` alone. Once an arm has landed past the cap, for example after a re-run with a lower `--repetitions`, the arm with the smaller shortfall can need the larger target. For example, A landed 15 and wants 3, so it needs T' >= 7; B landed 18 and wants 2, so it needs T' >= 8. The suggested `ClassesTooThin` command then still leaves B without room.

**Suggestion**: take the maximum of the per-arm required target over the arms with a positive wanted push, keeping the `target + 1` floor, and name the intermediate values after the rule.

---

### `tasks/shared/ci_timing/stratum.py:42-52` — Stratum.of_runner_os repeats the runner-label to OS rule in reading.operating_system_of
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality, Architecture

🔵 **Code Quality / Architecture**

`of_runner_os` restates the `ubuntu-` / `macos-` / `-intel` rule that `reading.operating_system_of` uses to set `JobRecord.os`, in a different order. The top-up picks a repetition's stratum through this copy, while compare-ci admits jobs through `stratum.holds(job)`, which uses the other. They agree today. A new label form added to only one would make push count a repetition in one stratum while compare-ci judges it in another, and nothing would report it.

**Suggestion**: derive the stratum from `operating_system_of((label,))` and map the OS to its CPU rule, refusing `NotReported`.

---

### `tasks/README.md:2004-2009` — README's remedies for RepetitionsCannotBePlacedError leave out the slug begun before the probe
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

The list gives "fix a probe that printed no figures". In `remedy_for`, that remedy (`FIX_THE_PROBE`) is only for `PROBE_DID_NOT_MEASURE`. A log with no runner speed line, the likeliest case for an old slug pushed after merge, gets `BEGUN_BEFORE_THE_PROBE`: finish from a workspace at the slug's base, or start a new slug. The CPU-count remedies are missing too.

**Suggestion**: add the begun-before-the-probe remedy (and the CPU-count ones), and narrow "fix a probe" to a probe that did not measure.

---

## Per-Lens Results

### Correctness
**Summary**: Core per-class machinery sound (exact closed spans, faster-class tie, reject-first verdict, cap counting each repetition once, alternation never empty). One path judges across classes silently: a macOS critical path's ubuntu jobs. The failing-task guard reads more than admitted jobs.
**Comments**: major comparison.py:574-604 macOS critical path across ubuntu classes (posted); minor comparison.py:811 failing-task guard scope (dropped: README documents the whole-run scope); suggestion speed_class_counts.py:339-344 target_with_room arm choice (posted, merged).
**General**: loader does not enforce ordered, disjoint classes (summary).

### Architecture
**Summary**: The split is sound: a narrow classification protocol, an enforced dependency direction, the pooled rule isolated, a functional-core top-up. Risks are drift and the uncalibrated stratum judged with the floor and not marked pooled.
**Comments**: major comparison.py:646-652 uncalibrated + floor (posted, merged with safety); minor speed_class_counts.py:238-253 separate placement routes in top-up and compare-ci (folded into the stratum.py comment and a theme); minor speed_class_counts.py:177-181 target not tied to MINIMUM_RUNS_PER_ARM (posted); suggestion comparison_pooled.py:3-22 comparison.py mixes schema, kernel and orchestration (theme).

### Code Quality
**Summary**: Well built. Risks are knowledge kept in two places and index-spliced left-out sinks.
**Comments**: major comparison.py:825-833 left-out splicing (summary, downgraded to minor); minor comparison.py:589-602 len==1 path fallback (dropped: deliberate, D54); suggestion comparison.py:568-573 redundant Reported check (summary); major stratum.py:42-52 duplicated label rule (posted as minor); minor push.py:423-433 A/A and cap repeated (additional); minor speed_class_counts.py:337-344 target_with_room naming (merged); minor speed_class_counts.py:68-73 recalibration reasons twice (additional); minor ClassCounts accessors used only by tests (summary); minor comparison_pooled.py:61-83 duplicated preamble (additional); suggestion speed_classes.py:170-187 unpack errors (additional).
**General**: a speed class is a bare str (summary).

### Test Coverage
**Summary**: Almost every focus area is pinned with exact values. The gaps are the floor's boundary and summed against largest shortfall, plus multi-stratum target_met, a three-class gap and the change-required speed-read refusal.
**Comments**: major floor boundary (posted); major summed shortfall (posted); minor multi-stratum target_met, three-class between, SpeedRecordsUnreadableError (summary); suggestion calibrated empty-path case (summary only via the D54 note).
**General**: no silent cross-class path found besides the empty-path case.

### Usability
**Summary**: Pooled and uncalibrated are hard to miss. Gaps: placed jobs vanishing with their class, no per-class run list, label left-outs, push messages.
**Comments**: major comparison.py:640-643 dropped class (posted as minor); major comparison_report.py:208-214 no per-class run list (summary, minor); minor label left-out, speed left-out count, floor not shown, too-thin hint loop (merged into the target comment), RepetitionsCannotBePlacedError wording, AnotherArmCanPush has no command, "raise the cap" wording, runs command not copyable (summary).
**General**: left-out entries cover only the job figure (summary omitted as minor).

### Documentation
**Summary**: The docs mostly match the code, and the ledger arithmetic holds. Small gaps.
**Comments**: minor README:2004-2009 remedies (posted); minor README:1989-1991 A/A target line (summary); suggestion --repetitions help (summary); minor work item "on time figures" (summary); suggestion "macOS one class by design" (summary).
**General**: the PR description's "places every job" is looser than "every reported job" (not posted; PR text only).

### Safety
**Summary**: The top-up is bounded (cap, await, landing streak, request reservation). compare-ci fails safe on verdict order. Remaining: refusal bypasses, and uncalibrated strata with the floor.
**Comments**: minor speed_class_counts.py:148-159 refusal bypass (posted); minor comparison.py:645-652 uncalibrated floor (merged); suggestion thin-class regression invisible (summary).
**General**: the streak resets per invocation (summary).
