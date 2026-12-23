---
type: "pr-review"
id: "332-review-1"
title: "[PP-1063] Probe runner speed in every measured job and calibrate speed classes from an A/A experiment"
date: "2026-12-23T11:38:56+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:332"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "usability", "documentation", "compatibility"]
review_number: 1
pr_number: 332
tags: ["ci", "runner-speed", "PP-1063"]
last_updated: "2026-12-23T11:38:56+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #332 - [PP-1063] Probe runner speed in every measured job and calibrate speed classes from an A/A experiment

**Verdict:** COMMENT

This is a well-built PR. The probe's contract is defined once, the calibration is a pure core that computes exactly and returns a closed set of results, and the tests pin every threshold at its boundary. No lens found a logic error that would give a wrong calibration from realistic input. The findings are minor and fall into three groups: diagnostics that hide why a repetition was unusable or why nothing would be written; a few places where wiring or domain types sit in the wrong module; and small gaps between the README and the code.

### Cross-Cutting Themes

- **A probe that printed `not measured (<why>)` reads as having printed no line** (flagged by: usability, compatibility). The probe's only way to explain a failure is lost, and the reason the record gives ("the job's log has no runner speed line") is not what happened. The plan chose this on purpose (one `NO_RUNNER_SPEED_LINE` reason for both). The record moves to v2 in this PR anyway, so this is the cheapest point to give the case its own reason or at least reword it.
- **The live-harness wiring sits in the calibration module** (flagged by: architecture, standards, code-quality). `LiveHarness`/`live_harness()` now live in `calibration_runs.py`, so `commands.py` gets its push/runs wiring from a calibration module. Because the `--offline` path is built through `live_calibration_ports()`, it constructs the networked ports and depends on that construction having no side effects. To make that path type-check, `AttemptBranches` gained `local_history`.
- **Calibration value types live in the TOML persistence module** (flagged by: architecture, code-quality, standards). `speed_calibration.py` imports `Span`, `EntryClass`, `CalibrationOutcome` and `CalibrationEntry` from `calibration_file.py`. `calibration_report.result_name` also spells out three of `CalibrationOutcome`'s strings again.
- **The `measure:calibrate-speed` README section disagrees with the code** (flagged by: documentation, usability, standards). The synopsis shows the required `--os` as optional, the list of named refusals reads as complete but is not, and one line is 115 columns wide.

### Tradeoff Analysis

- **Diagnostic precision vs record stability**: the usability lens wants a separate not-reported reason for `not measured`. The plan keeps the set of reasons small, and normally adding a reason means a schema bump. Because this PR already moves the record to v2, adding the reason now costs nothing extra; after merge it would cost a v3.

### Strengths

- ✅ The probe's grammar, pinned checksum, task name and command are defined once in `ci_log_contract.py`. The writer, the reader, the step detection and the task-record exclusion all use that definition.
- ✅ The probe cannot fail its job. One 60 s deadline, created before the pool, covers pool spawn, the warm-up and every repeat, and the pool is terminated on every path. Each worker's digest is checked against one the parent computes itself.
- ✅ `probe_step_seconds` is shared by the record reading and the critical-path graph, so both leave the probe out the same way. Copies saved before the probe subtract 0, so baselines from before and after the probe stay comparable.
- ✅ The calibration core holds no I/O and uses exact `Fraction` arithmetic. Its results are a closed union (`Holds | OneGroupObserved | Fails | TooFewWarmYet | TooCold`) handled with exhaustive `match`, and the report and the file writer are separate modules.
- ✅ The tests pin the thresholds at their boundaries: a gap of exactly 10%, exactly twice the guard band, 19 against 20 warm, and places left equal to warm needed. Each of the five results has a golden report, and the workflow invariant is tested with parametrised changes to the real `main.yml`.
- ✅ The record moves to v2 with an explicit, documented no-upgrade rule. The calibration file is versioned, rejects unknown keys and duplicate strata, and stores seconds as decimal strings so tomlkit/tomllib round trips do not drift.
- ✅ The refusals are specific, named and actionable. `RunNotInExperimentError` lists the settled runs, and the generator refusal for a slug begun before the probe says how to finish it. `--write` is opt-in, and the task's last line says what it would write.

### General Findings

- 🔵 **Compatibility / Architecture**: Moving the value types (`Span`, `EntryClass`, `CalibrationOutcome`, `CalibrationEntry`) into a domain module would make persistence depend on the domain rather than the other way round, before the within-class judging adds more consumers of class spans.

### Additional Findings

- 🔵 `tasks/ci_experiment/vcs.py:132`: `AttemptBranches` gains `local_history` only for the offline path, so every push double must implement it (architecture)
- 🔵 `tasks/shared/ci_timing/reading.py:78`: the probe-free execution subtraction is written separately in `reading.py` and in `job_graph._GraphJob` (code-quality)
- 🔵 `tasks/shared/ci_timing/speed_calibration.py:139`: `_probe_step_seconds` repeats `probe_step.py`'s test for which step is the probe (code-quality)
- 🔵 `tasks/ci_experiment/generator.py:178`: `_require_testable` walks `_measured_setups` twice and checks for the CPU-count step twice (code-quality)
- 🔵 `tasks/measure.py:4225`: harness `Arm` is converted to `ComparisonArm` through `str()` in two places (code-quality)
- 🔵 `tasks/ci_experiment/generator.py:87`: `RunnerSpeedNotProbedError` names neither the arm nor the revision whose `main.yml` it read. Its advice is a free-form suffix that must begin with `"; "` (usability, code-quality)
- 🔵 `tasks/shared/ci_timing/calibration_report.py:56`: `stratum_text` copies `comparison_report._stratum` line for line (standards)
- 🔵 `tasks/shared/ci_timing/calibration_report.py:42`: `result_name` spells out `CalibrationOutcome`'s strings again (standards, code-quality)
- 🔵 `tasks/shared/ci_timing/speed_calibration.py:122`: `_is_warm` counts a reported cache reading with saves but no parsed restore as warm, because `all()` over no restores is true (correctness, low confidence)
- 🔵 `tasks/shared/ci_timing/speed_calibration.py:571`: only the `macos` stratum is tested for writing no entry on one group observed; `macos-intel` is not (test-coverage)
- 🔵 `tasks/shared/ci_timing/speed_calibration.py:508`: the one-group classifying part (`ALL_CORE`) is hard-coded both in `_judged` and in `OneGroupObserved.classifying_part` (code-quality)
- 🔵 `tasks/shared/ci_timing/speed_calibration.py:70`: four repetition types repeat the same run/job/repetition/arm fields (code-quality)
- 🔵 `tasks/README.md:1334`: the too-few-warm-yet bullet promises a push command, which is not printed under `--offline` (documentation)
- 🔵 `meta/measurements/PP-1014-experiment-ledger.md:125`: the "Runner speed probe check" entry has no documented pass criterion, such as a step-time budget per OS or a pinned checksum (documentation)

## Inline Comments
### `tasks/shared/ci_timing/runner_speed_line.py:41` — A probe that printed `not measured (<why>)` reads as "no runner speed line"
**Severity**: minor | **Lens**: Usability / Compatibility

When the probe times out, finds a worker digest that disagrees, or hits any other fault, it prints `runner speed: not measured (<why>)` and exits 0. That line is its only way to report the problem. `RUNNER_SPEED_LINE` does not match it, so the reading falls through to `NO_RUNNER_SPEED_LINE` ("the job's log has no runner speed line"), as `test_a_probe_that_did_not_measure_gives_no_runner_speed_line` pins. A probe that ran and said why it failed then looks the same as a job saved before the probe existed. The calibration report lists such a repetition as unusable and gives that reason.

The plan chose one reason for both cases. The record moves to v2 in this PR, though, so this is the cheapest moment to tell them apart: after merge, a new reason means a v3 bump.

**Suggestion**: Define the `not measured (...)` form in `ci_log_contract.py`, and use it in both `not_measured_line` and the reader. Give the case its own reason that carries the probe's explanation, for example "the probe did not measure: timed out after 60 s". At the least, reword `NO_RUNNER_SPEED_LINE` so it does not claim the line is missing.

---
### `tasks/shared/ci_timing/speed_calibration.py:539-558` — A stratum with no matching repetitions comes out as "too few warm yet" and prints a push command
**Severity**: minor | **Lens**: Correctness

If `--os`/`--cpus` matches no repetition, `considered` is empty. This happens with `--os macos --cpus 4` against runners that reported 3 CPUs, where every job is left out, or with an `--os` the experiment never ran, where `stratum.holds` skips every job silently. Then `warm = 0`, `warm_needed = 20` and `places_left = 40`, so `calibrate` returns `TooFewWarmYet` and the report prints a `ci-experiment:push` command. No number of further pushes can help, because every new repetition is filtered the same way, so following that advice wastes CI time.

**Suggestion**: Handle "no considered repetitions" before the warm-count arithmetic. Either refuse with a named error saying the experiment holds no repetitions of this stratum, pointing at `left_out` when it is not empty, or return a separate result. Keep `TooFewWarmYet` for the case where more pushes can help.

---
### `tasks/shared/ci_timing/speed_calibration.py:458-465` — The "one label set that does not hold exactly one label" refusal is untested
**Severity**: minor | **Lens**: Test Coverage

`_selection` refuses in two cases: more than one label set, or `any(len(each) != 1 ...)`. Only the first is tested (`test_mixed_runner_labels_are_refused` uses two different single labels). If the `or any(...)` clause were deleted, every test would still pass, and the `"no label"` wording is never run either. That clause is what protects the `[runner_label] = ...` unpacking in `entry_of`. Without it, repetitions all on a runner with several labels, or with no labels, would reach `--write` and crash with a bare `ValueError` instead of a refusal that exits 1.

**Suggestion**: Add cases where every repetition has `labels=("self-hosted", "linux")` and where every repetition has `labels=()`. Assert `MixedRunnerLabelsError` and its wording.

---
### `tasks/shared/ci_timing/speed_calibration.py:485-505` — No test checks the classifying-part rationale when several parts separate the groups
**Severity**: minor | **Lens**: Test Coverage

The tests in `TestTheClassifyingPart` assert only `classifying_part`, and the goldens cover only the single-part sentence. No test checks the other wordings of `_why`: "widest narrowest gap", the `N.NN times` multiple, "an unbounded number of times, its guard band being 0", and the "ties with ..., and comes first in probe part order" suffix. `why` is stored permanently as `why_this_part` in the calibration file and copied into the ledger. While only all-core ships, these branches cannot be reached from live data, but they are written and named in the README now.

**Suggestion**: Assert `result.why` exactly in the existing multi-part tests (`test_the_part_with_the_larger_multiple_classifies`, `test_on_an_equal_multiple_all_core_classifies`, and the zero-band case).

---
### `tasks/ci_experiment/calibration_runs.py:72-84` — The live-harness wiring for every `ci-experiment` command now lives in the calibration module
**Severity**: minor | **Lens**: Architecture / Standards

`LiveHarness`/`live_harness()` build the jj repository, `origin`, the API request record and the counted `gh` for every live harness command. `commands.py` now imports them with `from .calibration_runs import live_harness`, so push and runs depend on a calibration module for their own setup. `calibration_runs` in turn imports `UnknownSlugError` from `push.py`. Someone looking for the harness wiring will not look in a module named for runner-speed calibration.

**Suggestion**: Move `LiveHarness`/`live_harness` into a module of their own, for example `tasks/ci_experiment/live_harness.py`, and have both `commands.py` and `calibration_runs.py` import it from there.

---
### `tasks/README.md:1289` — The synopsis shows the required `--os` as optional
**Severity**: minor | **Lens**: Documentation / Usability

The synopsis writes `[--os <os>] [--cpus <n>]`, but `Stratum.parse` refuses when `--os` is missing ("name the stratum's OS with --os"). The `measure:compare-ci` synopsis correctly writes `--os <os> [--cpus <n>]`. The invoke help for `--os` and `--experiment` does not say they are required either.

**Suggestion**: Write `--os <os> [--cpus <n>]`, as in the compare-ci synopsis, and add "Required." to the help for `--experiment` and `--os`.

---
### `tasks/README.md:1302` — A line over the 80-column limit, and a list of refusals that is incomplete
**Severity**: minor | **Lens**: Standards / Documentation

This line runs to 115 columns; the paragraph was not reflowed after an edit. The sentence it starts, "Its named refusals are …", reads as a complete list but leaves out refusals the task really raises: `UnknownSlugError` (an unknown or mistyped slug, the most likely one), `InvalidStratumError` (a missing or invalid `--os`/`--cpus`), the missing `--experiment` exit, and `UnreadableCalibrationFileError` under `--write`. It also describes the label refusal as "mixed runner labels", but the refusal also fires when every repetition shares one label set that does not hold exactly one label.

**Suggestion**: Reflow the paragraph to 80 columns. Add the unknown slug and the invalid stratum to the list, or reword it as "among its refusals".

---
### `tasks/shared/ci_timing/calibration_report.py:296-303` — On macOS, a one-group result says nothing would be written "because the result is one group observed"
**Severity**: minor | **Lens**: Usability

`entry_of` drops a one-group-observed entry only for a macOS stratum; on ubuntu the same result is written. `would_write_line` and `nothing_written_line` give `result_name(result)` as the only reason. A macOS operator therefore sees `--write would write nothing, because the result is one group observed`, while on ubuntu the same result produces `--write would write the ubuntu entry, one group observed (...)`. The stated reason does not explain the behaviour, and it looks like a bug.

**Suggestion**: Pass the stratum, or a reason from `entry_of`, into both lines and name the real cause, for example `--write would write nothing: one group observed is not recorded for a macos stratum`.

---
### `tasks/shared/ci_timing/calibration_report.py:115` — Cold repetitions carry no reason, and "too cold" gives no next step
**Severity**: minor | **Lens**: Usability

A usable repetition is marked only `warm` or `cold`. It can be cold because its rust-cache reading was not reported, or because a restore only partly matched, and the report does not say which. "Too cold" ends the slug (`22 cold among 40 considered: 20 warm can no longer be reached within 40`) but says nothing about what to do next. To find out why a calibration came back too cold or too few warm yet, the operator has to open each run's record.

**Suggestion**: Give the reason after `cold`, for example `cold (rust-cache not reported)` or `cold (a restore partly matched)`. Add a next-step line to the too-cold result, such as starting a new A/A slug once the cache is warm.

---
### `tasks/measure.py:4207-4220` — The `--offline` path builds the live, networked ports only to take their repository
**Severity**: minor | **Lens**: Architecture / Code Quality

Under `--offline`, `_calibration_runs` calls `live_calibration_ports()`, which also builds a `RunTracker` over the counted `gh` and an `ApiRequestRecord`, and then uses only `.attempt_branches`. No request is made today, but the offline guarantee rests on those constructors having no side effects, not on the wiring. The same route is why `AttemptBranches` had to gain `local_history` (vcs.py:132), even though `LocalAttemptHistory` already exists as the narrow port.

**Suggestion**: Offline, pass `live_harness().repository` (or a dedicated `local_attempt_history()` factory) straight to `offline_calibration_runs`. `AttemptBranches` can then go back to its push-only shape, and the offline wiring holds no network adapter.

---

## Per-Lens Results

### Architecture
**Summary**: Sound. The contract is defined in one place, the probe subtraction is shared, and the core is functional. The concerns are where the wiring sits and which way dependencies point.
**Comments**: calibration_runs.py:72-84 live-harness placement (minor); vcs.py:132 AttemptBranches widened (minor); measure.py:4208-4212 offline builds live ports (suggestion); speed_calibration.py:14-19 domain imports persistence types (suggestion).

### Code Quality
**Summary**: Well decomposed and named in the domain's terms. The concerns are maintainability seams, not defects.
**Comments**: reading.py:78-84 probe-free subtraction written in two places; speed_calibration.py:139-148 probe-step identification duplicated; generator.py:178-188 two passes over the setups; measure.py:4225-4241 Arm translated through str(); measure.py:4207-4220 offline builds live ports (all minor); speed_calibration.py:70-110 data clump; generator.py:87-103 advice as a free-form suffix; speed_calibration.py:508-518 ALL_CORE in two places (all suggestions).
**General**: value types live in the persistence module; result_name spells out CalibrationOutcome's strings again (suggestion).

### Test Coverage
**Summary**: Strong. Thresholds are pinned at their boundaries, and each result has a golden report.
**Comments**: speed_calibration.py:458-465 the single-label-set branch is untested (minor); speed_calibration.py:485-505 the multi-part _why wording is untested (minor); speed_calibration.py:571 macos-intel one-group untested (suggestion).

### Correctness
**Summary**: No logic errors. The deadline, the subtraction and the calibration arithmetic all match the plan.
**Comments**: speed_calibration.py:545-558 an empty stratum gives TooFewWarmYet with a push command (minor, medium); speed_calibration.py:122-125 a cache with saves but no restores counts as warm (minor, low).

### Standards
**Summary**: Follows the conventions closely.
**Comments**: README.md:1302 line of 115 columns (minor); calibration_report.py:56-59 stratum_text duplicates comparison_report._stratum (minor); calibration_runs.py:80-84 harness wiring in the calibration module (minor); calibration_report.py:42-53 result_name against CalibrationOutcome (suggestion).

### Usability
**Summary**: Safe by default and the refusals are actionable. The weak spots are in the diagnostics.
**Comments**: runner_speed_line.py:41 not-measured reads as no line; calibration_report.py:115 cold carries no reason, too-cold has no next step; calibration_report.py:296-303 macOS one-group message; generator.py:87-103 the refusal names neither arm nor revision (all minor); README.md:1289 --os shown as optional (suggestion).

### Documentation
**Summary**: Thorough and mostly accurate against the code.
**Comments**: README.md:1289 synopsis; README.md:1302-1305 the list of refusals is incomplete; README.md:1334-1338 the offline too-few-warm case; ledger:125-137 the probe check has no pass criterion (all minor).

### Compatibility
**Summary**: The v2 bump has no impact on readers. The spawn start method is consistent across operating systems, and the calibration TOML is versioned and strict.
**Comments**: runner_speed_line.py:34-37 a single pinned checksum drops readings from older copies (minor; DROPPED, see below); record.py:34-38 not-measured reads as no line (minor; merged into the runner_speed_line.py:41 inline comment).

### Dropped on verification
- Compatibility, runner_speed_line.py:34-37 (a single pinned checksum drops speed readings from older copies): dropped. This is the plan's deliberate decision D12 (the checksum is checked on reading and never stored), older copies reading as not reported is accepted in the plan, and the plan's within-class judging handles a probe change through CALIBRATED_ON_ANOTHER_PROBE.

---
*Review generated by /accelerator:review-pr*
