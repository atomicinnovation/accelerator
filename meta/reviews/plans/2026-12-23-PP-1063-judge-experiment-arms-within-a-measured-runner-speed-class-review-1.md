---
type: "plan-review"
id: "2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class-review-1"
title: "Plan Review: Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan"
date: "2026-12-23T02:45:02+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "compatibility", "usability", "documentation", "safety"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "measurement", "experiments"]
last_updated: "2026-12-23T04:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Judge Experiment Arms Within a Measured Runner Speed Class Implementation Plan

**Verdict:** REVISE

The plan is carefully phased, test-first and faithful to the settled
decisions. Its worked figures check out, placement stays out of the
stratum's admission so the baseline inventory is untouched, and the new
`--pooled-stratum` mode is isolated and never silent. It needs revision
before implementation, though: 31 major findings (no critical) cluster
around module boundaries and naming in Phases 1, 4 and 6, undefined
calibration and top-up states, the calibration not being tied to the
probe it measured, existing lane and push behaviour whose tests and docs
the plan does not carry over, and README targets that do not exist.

### Cross-Cutting Themes

- **Two-shape comparison document** (flagged by: architecture,
  code-quality) — version 2 encodes pooled vs per-class as a bool, two
  optionals and a validator; a tagged union removes the illegal states.
- **Module boundaries and naming** (flagged by: architecture,
  code-quality) — two `runner_speed` modules, a reader importing the
  workload for its checksum, three near-synonymous calibration modules,
  an import cycle between `speed_classes.py` and `comparison.py`, and no
  home for `place`.
- **Probe-free execution computed twice** (flagged by: architecture,
  code-quality) — `reading.py` and `job_graph.py` each define it.
- **Calibration not tied to its probe** (flagged by: compatibility,
  safety) — no probe checksum in the entry, so a re-pinned workload is
  placed silently against old spans.
- **"Too cold" before 40 repetitions** (flagged by: usability,
  correctness) — Phase 5 branches on a state the outcome model lacks.
- **Calibration writes and A/A integrity** (flagged by: usability,
  safety) — `calibrate-speed` overwrites the committed file by default
  and never checks its runs are the named A/A experiment.
- **Cap arithmetic and stopping** (flagged by: test-coverage,
  correctness, safety, usability) — negative room, alternation by wanted
  rather than actual push, two `ClassesTooThin` triggers, unplaceable
  repetitions burning the cap, and an ambiguous final message.
- **Push help and docs left stale** (flagged by: usability,
  documentation) — `--repetitions` help, the macOS alternation paragraph
  and "nothing to push" wording.
- **Uncalibrated reported as needing recalibration** (flagged by:
  usability, safety) — label mismatches and a missing file both read
  misleadingly.

### Tradeoff Analysis

- **Safety vs the one-form probe step**: a step-level `timeout-minutes`
  guards the release lock against a hung probe, at the cost of a second
  key in the form the generator and invariant require. Recommended:
  require exactly one form that includes the timeout, so "one form"
  holds and the backstop is pinned.
- **Usability vs strictness of A/A**: exempting A/A experiments from
  per-class top-up keeps recalibration cheap, but adds a mode to push.
  Recommended: make it automatic and printed, keyed on base equal to
  candidate, which the harness already records.

### Findings

#### Critical

None.

#### Major

- 🟡 **Architecture**: speed_classes.py and comparison.py would import each other
  **Location**: Phase 6, Changes 1 and 2
  `Stratum` and `LeftOutReason` live in `comparison.py`, which must also import the placement types.
- 🟡 **Architecture + Code Quality**: Calibration concept split across three near-identically named modules with no home for `place`
  **Location**: Phase 4 Changes 1-2; Phase 6 Change 1
  `StratumCalibration.place` cannot be defined in `speed_classes.py` if the class lives in the file module.
- 🟡 **Architecture**: First `ci_experiment` → `ci_timing` dependency through an unspecified transport bridge
  **Location**: Phase 7, Change 2
  The adapter's transport, its wiring (`_live_ports`, not `harness.py`) and gate-closure isolation are unstated.
- 🟡 **Code Quality + Architecture**: Pooled vs per-class modelled as bool + optionals + validator
  **Location**: Phase 6, Changes 1/2a
  A discriminated union makes the illegal states unrepresentable.
- 🟡 **Code Quality**: No decomposition stated for `_gather` and `compare_arms`
  **Location**: Phase 6, Change 2
  Three callers with different needs will invite flag arguments.
- 🟡 **Code Quality**: Two `runner_speed` modules plus same-named functions
  **Location**: Decision 8; Phases 1-2
  Imports and stack traces become ambiguous.
- 🟡 **Test Coverage**: Existing lane edge-case tests not carried over to the guard
  **Location**: Phase 6, Tests
  Nine lane tests at `test_comparison.py:586-926` have no stated fate.
- 🟡 **Test Coverage**: "Absent from the candidate" under the new guard untested
  **Location**: Phase 6, Tests; Decision 6
- 🟡 **Test Coverage**: The probe test patches `UNIT_ROUNDS`, which spawned workers do not see
  **Location**: Phase 1, Tests
- 🟡 **Test Coverage**: No test that the contract pattern parses a multi-part line
  **Location**: Phase 2, Tests
- 🟡 **Test Coverage**: Placement rule 2, rule precedence and exact edges untested
  **Location**: Phase 6, Tests; Decision 19
- 🟡 **Test Coverage**: Alternation by shortfall, strata mapping and `ClassesTooThin` exit code untested
  **Location**: Phase 7, Tests
- 🟡 **Correctness**: Per-class gathering makes `_check_present` refuse a figure whose jobs are all left out for speed
  **Location**: Phase 6, Change 2
- 🟡 **Correctness**: Dropping the 5-run minimum exposes an empty candidate spread and a stale `lanes_ran`
  **Location**: Decision 6; Phase 6
- 🟡 **Correctness + Usability**: No state for fewer than 40 repetitions and fewer than 20 warm
  **Location**: Phase 4 Change 1; Phase 5 Step 2
- 🟡 **Correctness**: Repetitions that never ran count toward the 40
  **Location**: Decision 15
- 🟡 **Compatibility**: Experiments started before Phase 3 can no longer be topped up
  **Location**: Phase 3; Migration Notes
- 🟡 **Compatibility + Safety**: Calibration file not tied to the probe workload it measured
  **Location**: Decision 18
- 🟡 **Usability**: "Needs recalibrating" reported for labels the plan will not calibrate
  **Location**: Decision 19
- 🟡 **Usability**: When every job is left out, the report says "too few runs" with no cause
  **Location**: Phase 6, Change 3
- 🟡 **Usability**: After Phase 7, a recalibration A/A experiment gets per-class top-up
  **Location**: Phase 7, Change 3
- 🟡 **Documentation**: README anchors for the probe docs do not exist
  **Location**: Phases 1 and 3, README
- 🟡 **Documentation**: "Bump the documented schema_version to 2" targets the wrong document
  **Location**: Phase 2, README
- 🟡 **Documentation**: Calibration docs describe unbuilt behaviour; failure-path fate unclear
  **Location**: Phase 4 README; Phase 5 Step 3
- 🟡 **Documentation + Usability**: Push docs and help text Phase 7 makes wrong are left out
  **Location**: Phase 7, README
- 🟡 **Documentation**: Ledger template lacks too-cold attempts and the macOS check
  **Location**: Phase 4, Change 4
- 🟡 **Documentation**: Iteration template has no field for pooled comparisons or per-class counts
  **Location**: Decision 27; Phase 6
- 🟡 **Safety**: Probe step has no time bound in jobs holding the release lock
  **Location**: Phase 3; Decision 5
- 🟡 **Safety**: A missing calibration silently judges ubuntu as one class
  **Location**: Phase 4 Change 2; Phase 6 Change 1
- 🟡 **Safety**: An arm whose probe can never be placed burns the whole cap
  **Location**: Phase 7, Change 1

#### Minor

- 🔵 **Architecture + Code Quality**: Reader depends on the workload module; "stdlib only" contradicts psutil — Decision 8
- 🔵 **Architecture + Code Quality**: Probe-free execution computed in two places — Phase 2, Change 2
- 🔵 **Architecture**: OS-label-to-stratum mapping duplicates `QUALIFYING_MACOS_CPUS` — Decision 24
- 🔵 **Architecture**: Top-up and comparison can read different calibrations unnoticed — Phase 7
- 🔵 **Code Quality**: Crowded calibration vocabulary — Phase 4
- 🔵 **Code Quality**: `TOO_COLD` is an enum member that is not an outcome — Phase 4, Change 1
- 🔵 **Code Quality + Compatibility**: Comparison-time reason added to the record's `NotReportedReason` without a version bump — Decision 13
- 🔵 **Test Coverage**: Warm-up discard and repeat count not pinned — Phase 1
- 🔵 **Test Coverage**: Skipped or untimestamped probe step untested — Phase 2
- 🔵 **Test Coverage**: Excluding the probe's figure not pinned as excluding only the probe — Phase 2
- 🔵 **Test Coverage**: Too-thin with a zero arm, unlisted empty classes, lookup and source untested — Phase 6
- 🔵 **Test Coverage**: Only one of decision 20's three outcomes tested — Phase 6
- 🔵 **Test Coverage**: Several calibration decisions untested — Phase 4
- 🔵 **Test Coverage + Correctness**: Room under the cap can go negative; alternation by wanted push — Phase 7
- 🔵 **Correctness**: Separation checked in release-guard order, not probe order — Phase 4
- 🔵 **Correctness**: Two triggers for `ClassesTooThin` — Decision 22 vs Phase 7
- 🔵 **Correctness**: Not every older-copy job reads `NO_RUNNER_SPEED_LINE` — Phase 2, Tests
- 🔵 **Correctness**: Exact arithmetic not stated for grouping and placement — Decisions 11, 16, 19
- 🔵 **Correctness**: Goldens depend on isolation from the committed calibration — Phase 6, Goldens
- 🔵 **Compatibility**: Pinning exactly 18 jobs breaks in-flight items — Phase 3, Tests
- 🔵 **Compatibility**: Files overlapping PP-1062's remaining phases not named — Decision 7
- 🔵 **Usability**: Push help misstates `--repetitions` and blocking — Phase 7
- 🔵 **Usability**: Hitting the cap exits 0 without saying how to proceed — Decision 22
- 🔵 **Usability**: `calibrate-speed` needs run IDs by hand with no check — Phase 4
- 🔵 **Usability**: No way to preview a calibration without writing — Phase 4
- 🔵 **Usability**: Pooled verdict line differs in case from `Verdict:` — Phase 6
- 🔵 **Documentation**: Measure namespace lists not updated — Phase 4
- 🔵 **Documentation**: No phrase-pinning doc test for new README sections — Phases 1, 2, 4
- 🔵 **Documentation**: README section named as it does not exist — Phase 6
- 🔵 **Safety**: Not-landed repetitions unbounded within one push — Phase 7
- 🔵 **Safety**: `calibrate-speed` does not check the runs are A/A — Phase 4
- 🔵 **Safety**: Calibration entry lacks the probe checksum — Decision 18 (merged with compatibility major)

#### Suggestions

- 🔵 **Architecture**: Tagged union for the document (merged above)
- 🔵 **Code Quality**: Name the top-up cap multiple
- 🔵 **Code Quality**: Keep `ClassVerdict`/`Verdict` mapping in one function
- 🔵 **Test Coverage**: Test the committed calibration's invariants
- 🔵 **Correctness**: State that shell-form jobs are always speed not reported
- 🔵 **Usability**: Self-explaining single-class names
- 🔵 **Usability**: Show figure and nearest spans for unclassified jobs
- 🔵 **Safety**: Bound record-read API cost across push steps

### Strengths

- ✅ Speed placement lives only in `compare_arms`, so `set_figures`, the
  baseline inventory and its format digests are untouched.
- ✅ The probe reuses the CPU-count contract seam, with the generator
  constant mirrored and pinned by a test.
- ✅ The calibration is a functional core behind a thin task.
- ✅ `--pooled-stratum` is a separate function built by an unchanged move
  under a copied safety-net suite, never the default and never silent.
- ✅ Phases 1-3 are ordered so each merges safely alone; Phase 5 gates
  Phases 6 and 7 with a documented failure path.
- ✅ Every worked figure in the tests is arithmetically consistent with
  the rules, including the exact-10% boundary.
- ✅ The probe fails safe for CI, tested at task, reader and
  qualification levels.
- ✅ The Golden and Version Bump Summary lists every format, rule and
  fixture.
- ✅ The verdict reorder puts failed tasks and lane regressions before
  "too few runs".

### Recommended Changes

1. **Restructure modules and names** (addresses: import cycle, calibration
   modules, two `runner_speed` modules, reader dependency, probe-free
   execution twice, OS mapping, `NotReportedReason` member): extract
   `stratum.py`; name roles `runner_speed_probe.py`,
   `runner_speed_line.py`, `speed_calibration.py`, `calibration_file.py`,
   `speed_classes.py`; pin the checksum and `ProbePart` in
   `ci_log_contract.py`; one `probe_step_seconds`; a speed-placement
   reason enum.
2. **Model the document as a tagged union and decompose the comparison**
   (addresses: bool+optionals, `_gather` decomposition, `_check_present`,
   lane guard, verdict enums).
3. **Define every calibration state and tie it to the probe** (addresses:
   <40 state, non-runs, `TOO_COLD`, probe order, exact arithmetic,
   checksum in the entry, `--write`, A/A check, run IDs).
4. **Make uncalibrated and left-out reports actionable** (addresses:
   recalibration for labels, missing calibration, all left out, figure
   shown, names, verdict case).
5. **Fix the top-up's arithmetic and stopping** (addresses: negative room,
   alternation, `ClassesTooThin` trigger and message, unplaceable
   repetitions, not-landed ceiling, A/A top-up, cap constant, API cost,
   calibration digest).
6. **Bound the probe and keep in-flight work working** (addresses:
   timeout, pre-probe slugs, 18-job pin, PP-1062 overlap).
7. **Fill the test gaps listed** (addresses: every test-coverage finding).
8. **Correct the documentation targets and templates** (addresses: every
   documentation finding and the push help).

## Per-Lens Results

### Architecture

**Summary**: Structurally sound; risks in module boundaries: an import
cycle, a split calibration concept, a reader coupled to the workload, and
an unspecified `ci_experiment` → `ci_timing` bridge.

**Strengths**: placement outside `Stratum.reason_to_leave_out`; the
contract seam reused; a functional calibration core; `compare_arms_pooled`
as a separate seam; phase ordering; the `repetition_speeds` port.

**Findings**:
- 🟡 major / high — Phase 6 Changes 1-2 — *speed_classes.py and
  comparison.py would import each other.* Extract `Stratum` into
  `stratum.py`, and give placement its own reason enum mapped by the
  comparison.
- 🟡 major / high — Phase 4 Changes 1-2; Phase 6 Change 1 — *Calibration
  concept split across three modules with no home for `place`.* Name the
  roles and state which module owns the placing type.
- 🟡 major / medium — Phase 7 Change 2 — *First `ci_experiment` →
  `ci_timing` dependency through an unspecified bridge.* Wire in
  `commands.py::_live_ports` with `GhApiTransport(run=...)` counting
  against `ApiRequestRecord`; pin the modules outside the gate closure.
- 🔵 minor / high — Decision 8 — *Reader depends on the workload module
  for the checksum; "stdlib only" contradicts psutil.* Pin the checksum in
  `ci_log_contract.py`.
- 🔵 minor / medium — Phase 2 Change 2 — *Probe-free execution computed in
  two places.* One domain function.
- 🔵 minor / medium — Decision 24 — *OS mapping duplicates
  `QUALIFYING_MACOS_CPUS`.* Share one mapping beside `Stratum`.
- 🔵 minor / medium — Phase 7 — *Top-up and comparison can read different
  calibrations.* Print the sha256 in push output and the ledger.
- 🔵 suggestion / medium — Phase 6 — *Tagged union for the document.*

### Code Quality

**Summary**: Well decomposed and test-first; Phase 6's document shape,
comparison growth and crowded naming work against the DDD bar.

**Strengths**: the unchanged-move refactor; polymorphic placement; the
injected port; named generator predicates; injected `timed_repeat`;
consistent vocabulary.

**Findings**:
- 🟡 major / high — Phase 6 — *Pooled vs per-class as bool + optionals +
  validator.* Use a discriminated union.
- 🟡 major / high — Phase 6 Change 2 — *No decomposition for `_gather` and
  `compare_arms`.* Split gathering into composable parts;
  `_judge_class`, `_overall_verdict`.
- 🟡 major / high — Decision 8; Phases 1-2 — *Two `runner_speed` modules
  and same-named functions.* Role-specific names.
- 🔵 minor / medium — Phases 4, 6 — *Crowded calibration vocabulary.*
- 🔵 minor / high — Phase 4 — *`TOO_COLD` is not an outcome.* Separate
  result type.
- 🔵 minor / medium — Decisions 13, 19 — *`CLASSIFYING_PART_NOT_PROBED` in
  the record's enum.* Keep it in the comparison's vocabulary.
- 🔵 minor / medium — Phase 2 — *Probe subtraction specified twice.*
- 🔵 minor / medium — Decision 8 — *"Stdlib only" uses psutil; split
  definition from measurement.*
- 🔵 suggestion / medium — Phase 7 — *Cap multiple is a bare literal.*
- 🔵 suggestion / low — Decision 21 — *Two near-identical verdict enums.*

### Test Coverage

**Summary**: Tests track the acceptance criteria closely; gaps where the
lane logic is rewritten, where the probe test cannot reach workers, and
where several decisions have no failing test if reverted.

**Strengths**: named failing tests per phase; boundary-aware fixtures; the
pooled safety net; the pooled figure asserted; deliberate pre-probe golden;
mutation tables; probe safety at three levels.

**Findings**:
- 🟡 major / high — Phase 6 — *Existing lane edge-case tests not carried
  over.* List each test's fate; invert the 5-run test.
- 🟡 major / high — Phase 6; Decision 6 — *"Absent from the candidate"
  untested.*
- 🟡 major / medium — Phase 1 — *Patching `UNIT_ROUNDS` does not reach
  spawned workers.* Pass rounds as arguments; injectable executor.
- 🟡 major / high — Phase 2 — *No multi-part line test.* Three-part, unknown
  part, two lines, round trip.
- 🔵 minor / high — Phase 1 — *Warm-up discard not pinned.*
- 🔵 minor / high — Phase 2 — *Skipped or untimestamped probe step.*
- 🔵 minor / medium — Phase 2 — *`host:cpu-counts` figure kept not pinned.*
- 🟡 major / high — Phase 6 — *Placement rule 2, precedence and exact edges
  untested.*
- 🔵 minor / medium — Phase 6 — *Zero-arm thin class, empty classes,
  lookup and source untested.*
- 🔵 minor / medium — Phase 6 — *Two of decision 20's outcomes untested.*
- 🔵 minor / medium — Phase 4 — *Ordering, unusable-at-40, three-class
  names, one-group part, <40 state untested.*
- 🟡 major / high — Phase 7 — *Alternation, strata mapping and
  `ClassesTooThin` exit code untested; fate of `test_push.py:1262`.*
- 🔵 minor / medium — Phase 7 — *An arm past its cap.*
- 🔵 suggestion / medium — Phase 5 — *Committed calibration invariants.*

### Correctness

**Summary**: Worked examples and orderings hang together; risks where
reused comparison machinery's invariants change and where calibration and
top-up states and boundaries are undefined.

**Strengths**: consistent worked figures; non-meeting spans; guard on
admission only; failed task before too few runs; `median_low`; probe
safety.

**Findings**:
- 🟡 major / high — Phase 6 — *`_check_present` refuses a figure whose jobs
  are all left out for speed.* Derive presence from admitted jobs.
- 🟡 major / high — Decision 6 — *Empty candidate spread and stale
  `lanes_ran`.* Own `lanes_ran`; define the zero-count branch.
- 🟡 major / medium — Phase 4; Phase 5 — *No state for <40 and <20 warm.*
- 🟡 major / medium — Decision 15 — *Non-runs count toward the 40.*
- 🔵 minor / medium — Phase 4 — *Separation in release-guard order only.*
- 🔵 minor / medium — Phase 7 — *Negative room; alternation by wanted push.*
- 🔵 minor / medium — Decision 22 vs Phase 7 — *Two `ClassesTooThin`
  triggers.*
- 🔵 minor / medium — Phase 2 — *Older copies' non-run jobs keep their
  reason.*
- 🔵 minor / medium — Decisions 11, 16, 19 — *Exact arithmetic unstated.*
- 🔵 minor / medium — Phase 6 — *Goldens depend on the committed
  calibration.*
- 🔵 suggestion / medium — Decision 1 — *Shell-form jobs always speed not
  reported.*

### Compatibility

**Summary**: Version bumps and goldens are careful; gaps in in-flight
experiments, the calibration's tie to its probe, and pins that break
sibling work.

**Strengths**: the bump table; the inventory protected; pooled verdicts
reproducible; safe phase order; PP-1062's outcomes read only after merge.

**Findings**:
- 🟡 major / high — Phase 3 — *Pre-Phase-3 slugs can no longer be topped
  up.* Refusal advice for slugs with history, a test, and the work item's
  E1 note corrected.
- 🟡 major / medium — Decision 18 — *Calibration not tied to the probe.*
  `probe_checksum` per entry; a `format_version` rule.
- 🔵 minor / medium — Decision 13 / Phase 6 — *Enum member without a
  version bump.*
- 🔵 minor / medium — Phase 3 — *Exactly 18 jobs pinned.* Pin the
  relationship.
- 🔵 minor / medium — Decision 7 — *PP-1062 overlap unnamed.*

### Usability

**Summary**: Surfaces follow conventions and the pooled flag is never
silent; several reports leave the operator without a next step, and Phase
7 changes push's meaning without updating its help.

**Strengths**: shared argument vocabulary; readable `not measured`; the
loud pooled flag; too-thin needs; a dependency-free local probe.

**Findings**:
- 🟡 major / high — Decision 15; Phase 5 — *"Too cold" undefined before
  40.*
- 🟡 major / high — Decision 19 — *"Needs recalibrating" for labels never
  calibrated.*
- 🟡 major / medium — Phase 6 — *All left out says "too few runs" with no
  cause.*
- 🟡 major / medium — Phase 7 — *A/A recalibration gets per-class top-up.*
- 🔵 minor / high — Phase 7 — *Push help and docstring stale.*
- 🔵 minor / medium — Decision 22 — *Cap reached exits 0 without next
  step.*
- 🔵 minor / medium — Phase 4 — *Run IDs by hand, unchecked.*
- 🔵 minor / medium — Phase 4 — *No preview without writing.*
- 🔵 minor / high — Phase 6 — *Pooled verdict line case; goldens described
  as only added lines.*
- 🔵 suggestion / medium — Decision 17 — *`only` and `every runner`.*
- 🔵 suggestion / low — Phase 6 — *Show figure and nearest spans.*

### Documentation

**Summary**: Every phase has a README step; several point at sections or
facts that do not exist, and text the plan's decisions make wrong is left
off the change lists.

**Strengths**: README steps per phase; decision 27 carried into help,
report and README; the record's version rule written down; the doc test
updated; no comments.

**Findings**:
- 🟡 major / high — Phases 1, 3 — *README anchors do not exist.*
- 🟡 major / high — Phase 2 — *Documented `schema_version` is the
  comparison's.*
- 🟡 major / high — Phase 4; Phase 5 — *Unbuilt behaviour documented;
  failure-path fate unclear.*
- 🟡 major / high — Phase 7 — *Push docs and help left out.*
- 🟡 major / medium — Phase 4; Phase 5 — *Ledger template lacks too-cold
  and macOS check.*
- 🟡 major / medium — Decision 27; Phase 6 — *Iteration template lacks
  pooled and per-class fields.*
- 🔵 minor / high — Phase 4 — *Namespace task lists.*
- 🔵 minor / medium — Phases 1, 2, 4 — *No phrase-pinning doc tests.*
- 🔵 minor / high — Phase 6 — *Section named as it does not exist; keep
  the `--qualifying-only` caveat.*

### Safety

**Summary**: Conservative failure handling throughout; remaining risks are
an unbounded probe in release jobs, a missing calibration failing open,
the cap burnt by unplaceable repetitions, and unchecked calibration
writes.

**Strengths**: probe fails safe; placement fails closed; guards before
too few runs; pooled only behind a loud flag; no write on fails or too
cold; bounded calibration and top-up.

**Findings**:
- 🟡 major / medium — Phase 3; Decision 5 — *No time bound for the probe.*
  Internal deadline plus a step timeout in the one required form.
- 🟡 major / high — Phases 4, 6 — *A missing calibration judges ubuntu as
  one class silently.*
- 🟡 major / medium — Phase 7 — *Unplaceable repetitions burn the cap.*
- 🔵 minor / medium — Phase 7 — *Not-landed repetitions unbounded.*
- 🔵 minor / medium — Phase 4 — *No A/A check before writing.*
- 🔵 minor / medium — Decision 18 — *No probe checksum in the entry.*
- 🔵 suggestion / low — Phase 7 — *Bound API cost across steps.*

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-23T03:25:00+00:00

**Verdict:** REVISE

Pass 1's 75 findings were addressed in the plan; the eight lenses judged 63
resolved and 6 partially resolved. Pass 2 raised 38 findings: 8 major, 26
minor and 4 suggestions, no critical. With 8 majors against a threshold of
3, the verdict stays REVISE.

### Previously Identified Issues

- 🟡 **Architecture**: speed_classes.py and comparison.py would import each other — Partially resolved (Stratum still returns comparison's `LeftOutReason`)
- 🟡 **Architecture + Code Quality**: Calibration concept split across three modules — Resolved
- 🟡 **Architecture**: `ci_experiment` → `ci_timing` bridge — Resolved
- 🟡 **Code Quality**: bool + optionals document — Resolved
- 🟡 **Code Quality**: `_gather`/`compare_arms` decomposition — Resolved
- 🟡 **Code Quality**: two `runner_speed` modules — Resolved
- 🟡 **Test Coverage**: lane tests not carried over — Partially resolved (`:570`, `:349`, `:857`, `:1620`, `:1653` unlisted)
- 🟡 **Test Coverage**: absent from the candidate — Resolved
- 🟡 **Test Coverage**: `UNIT_ROUNDS` patch — Resolved
- 🟡 **Test Coverage**: multi-part line — Resolved
- 🟡 **Test Coverage**: placement rule 2, precedence, edges — Partially resolved
- 🟡 **Test Coverage**: alternation, strata, exit code — Resolved
- 🟡 **Correctness**: `_check_present` — Resolved
- 🟡 **Correctness**: empty spread and stale `lanes_ran` — Resolved
- 🟡 **Correctness + Usability**: state below 40 — Resolved
- 🟡 **Correctness**: non-runs toward the 40 — Resolved
- 🟡 **Compatibility**: pre-Phase-3 slugs — Resolved
- 🟡 **Compatibility + Safety**: calibration not tied to its probe — Resolved
- 🟡 **Usability**: recalibration for uncalibrated labels — Resolved
- 🟡 **Usability**: all left out with no cause — Resolved
- 🟡 **Usability**: A/A top-up — Resolved
- 🟡 **Documentation**: all six majors — Resolved
- 🟡 **Safety**: probe time bound — Partially resolved (termination mechanism unstated)
- 🟡 **Safety**: missing calibration silent — Resolved
- 🟡 **Safety**: unplaceable repetitions burn the cap — Resolved
- 🔵 Every pass-1 minor and suggestion — Resolved, except the cap message and run IDs by hand (usability, partially resolved)

### New Issues Introduced

Major:
- 🟡 **Architecture + Correctness**: Moving `Stratum` alone leaves a `stratum` ↔ `comparison` cycle through `LeftOutReason` and `InvalidStratumError`; its importers are unlisted.
- 🟡 **Architecture + Code Quality**: `calibrate-speed`'s membership and A/A checks depend on the harness's branch and trailer vocabulary with no stated home or seam.
- 🟡 **Code Quality**: The calibration result carries outcome-dependent fields and a `writes_entry` flag; the writer accepts a failed calibration.
- 🟡 **Correctness**: "Too few warm yet" can loop, or ask for a count that cannot reach 20 warm, while the harness still counts did-not-run repetitions as landed.
- 🟡 **Compatibility**: The pooled mode's stated scope (PP-1017 alone) contradicts the work item's clause that an in-flight E1 is judged by its planned rule.
- 🟡 **Usability**: Phase 6's too-thin advice points at a per-class top-up that only Phase 7 builds.
- 🟡 **Safety + Test Coverage**: The probe deadline relies on terminating `ProcessPoolExecutor` workers, which has no public mechanism and no real-pool test.
- 🟡 **Test Coverage**: Core lane tests and experiment-lane tests fall under a catch-all that cannot apply to lanes.

Minor: placement rule 2 shadows rule 3 and is unreachable; `ClassCounts` skips CPU-count admission; the guard's not-judged lanes have no document field; outcomes undefined with named arms; classifying-part tie between non-all-core parts; `LeftOutReason` mirrors `SpeedLeftOutReason`; every A/A experiment treated as a calibration; the adapter's signatures source; recalibration flag per reason and rule precedence; the 10% boundary; the too-few-warm-yet ask unpinned; stopping refusals' negative cases; non-golden tests reading the committed calibration; prose advice where push prints a command; run IDs by hand; `--write` replacing an entry silently; in-flight slugs at Phase 7; one ledger section for two kinds; the exit-codes paragraph; the usage block and field list; report and pooled modules in large files; a mode branch in `ClassCounts`; the cap message.

Suggestions: the macOS check's tool; `UncalibratedStratum` naming; duplicated pooled safety net; chain selection after probe subtraction.

### Assessment

The plan converged substantially: every pass-1 documentation and
compatibility finding and nearly every correctness one is resolved. The
remaining majors are narrower: module placement of the admission reasons
and the experiment checks, the calibration result's shape and its
terminating rule, the probe's termination mechanism, and three
consistency gaps. A third pass follows the fixes.

## Re-Review (Pass 3) — 2026-12-23T04:05:00+00:00

**Verdict:** COMMENT

Pass 3 re-ran all eight lenses. Every pass-2 major is resolved or reduced to
a minor. Pass 3 raised 34 findings: 2 major, 28 minor and 4 suggestions, no
critical. With 2 majors against a threshold of 3, the verdict is COMMENT:
the plan is acceptable, and could still be improved by the findings below.
All 34 were then fixed in the plan. No fourth pass was run, because the
iteration limit is three passes.

### Previously Identified Issues

- 🟡 **Architecture + Correctness**: `stratum` ↔ `comparison` cycle — Resolved (`left_out.py` beneath `stratum.py`; importers listed)
- 🟡 **Architecture + Code Quality**: experiment checks' home — Resolved (`calibration_runs.py` on the harness's read side)
- 🟡 **Code Quality**: outcome-dependent calibration result — Resolved (five result types, `entry_of`)
- 🟡 **Correctness**: too few warm yet looping — Resolved (total target, early too cold)
- 🟡 **Compatibility**: pooled-mode scope vs E1 — Resolved (E1 judged from a workspace at its base)
- 🟡 **Usability**: too-thin advice before Phase 7 — Resolved
- 🟡 **Safety + Test Coverage**: probe termination — Resolved (terminable `Pool`, real-pool test)
- 🟡 **Test Coverage**: lane tests under the catch-all — Resolved
- 🔵 Pass-2 minors and suggestions — Resolved, except `SpeedLeftOut`'s module, the `--arm` outcome and committed-calibration isolation in harness tests (partially resolved, fixed after this pass)

### New Issues Introduced

Major:
- 🟡 **Compatibility**: A serialised `@computed_field` would not validate back under `RecordModel`'s `extra="forbid"`, which breaks the document's round trip. Fixed: the marker becomes a stored field that a validator ties to the judgement, with a round-trip test for both shapes.
- 🟡 **Usability**: The `NO_RUNNER_SPEED_LINE` remedy said the jobs had not probed, but in Phase 7 they had probed and failed. Fixed: the remedy now points to the job log's `not measured` line; every reason has a remedy, pinned per reason.

Minor (all fixed):
- the per-repeat deadline could outlast the step timeout (now one overall budget);
- the `RUNNER_SPEED_CHECKSUM_DIFFERS` remedy;
- `ClassesTooThin` under `--arm`;
- `SpeedLeftOut` and the new `LeftOutReason` members in the wrong module;
- `InvalidStratumError`'s home and the six test importers;
- the macOS check's unusable listing and the result line it ignores;
- offline landed counts;
- `calibration_runs`' ports and live factory;
- harness tests isolated from the committed calibration;
- calibration report goldens and the offline refusal;
- zero-guard-band cases;
- `CalibratedClassification` naming;
- `SpeedLeftOut` duplication and `Literal` reason subsets;
- `UsableRepetition` / `UnusableRepetition`;
- the target policy's full interface;
- `probe_checksum` set by `entry_of`;
- the "nearest its target" wording;
- `--write` when nothing is written;
- the remedy for `UNCLASSIFIED` and labels;
- `CI_TIMING_TASK_BODIES`;
- the job count in the README;
- the calibration subsection's usage, prerequisites and refusals;
- the paragraphs after "Comparing runs.";
- the ledger's result field.

Suggestions (all adopted):
- mixed-reason remedy test;
- public gatherers in `figure_gathering.py`;
- the uncalibrated macOS line expected by design;
- the too-cold gloss in Phase 5.

### Assessment

The plan is in good shape for implementation. Three passes took it from 31
majors to 8 to 2, and the pass-3 findings were all addressed in the plan.
What remains is ordinary implementation detail that red-first tests will
settle.
