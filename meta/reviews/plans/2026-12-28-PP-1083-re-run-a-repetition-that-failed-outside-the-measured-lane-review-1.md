---
type: "plan-review"
id: "2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane-review-1"
title: "Plan Review: Re-run Once a Repetition That Failed Only Outside the Measured Lane Implementation Plan"
date: "2026-12-28T00:25:00+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-28-PP-1083-re-run-a-repetition-that-failed-outside-the-measured-lane"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "compatibility", "safety", "documentation"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci-experiment"]
last_updated: "2026-12-28T01:10:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Re-run Once a Repetition That Failed Only Outside the Measured Lane Implementation Plan

**Verdict:** REVISE

The plan's shape is sound: the relaxation is opt-in per slug, every
candidate failure stays fatal, the judgement lives in a new module outside
the gate closure, set-asides reuse the recomputed top-up, and the phases
are test-led. It needs revising because several places could make the
relaxation wider than the user's decision (a FAILED repetition with no
matching failed job record, absent step or failure values, a measured lane
the job never ran or that was cut short), the Phase 3 domain types cannot
carry what Phases 4 and 5 need, re-run standings are undefined when
several re-runs name one set-aside, the record-version reasoning
contradicts the README's documented policy, and Phase 6's new ledger test
cannot go green on the existing entries.

### Cross-Cutting Themes

- **Fail-closed gaps that could widen the relaxation** (flagged by: safety,
  correctness, architecture, test-coverage) — a FAILED repetition whose
  failed job has no `JobRecord`, a record whose conclusion disagrees, a
  `None` failure, a `NotReported` step, or no identifiable task step would
  meet no rule and be set aside.
- **Phase 3 domain model cannot express Phase 4's needs** (flagged by:
  architecture, code-quality) — `FailedJob` drops the data rules read; a
  boolean callback cannot build `ReRunStanding`; no held verdict.
- **Several re-runs naming one set-aside** (flagged by: correctness,
  test-coverage) — standing taken from "the" re-run, singular.
- **Phase 6 every-field ledger test red on existing entries** (flagged by:
  documentation, test-coverage, compatibility, correctness).
- **"Figures never used" vs the README caveat** (flagged by: documentation,
  safety) — the ledger and PP-1014 state an absolute the code does not
  enforce on multi-repetition runs.
- **The measured-lanes branch repeated at three call sites** (flagged by:
  code-quality, architecture) — choose one failure policy once.
- **Gathering with I/O in the "pure" module; runs re-implementing push's
  judgement** (flagged by: code-quality, architecture).

### Tradeoff Analysis

- **Safety vs usefulness of the relaxation**: ruling out a failure whose
  measured lane was cut short, or did not run, fails closed, but if mise
  stops the measured lane on every outside-lane flake the relaxation will
  rarely apply. Recommendation: fail closed and record the cost.
- **Enforcing "figures never used" in code vs the decided README note**:
  the work item (requirement 8) accepted a README note until
  `measure:compare-ci --set-aside` lands. Recommendation: keep the
  decision, make `ci-experiment:runs` mark a counting run that holds a
  set-aside job, and list the stronger option for the user.

### Findings

#### Major

- 🟡 **Safety / Correctness / Architecture**: A FAILED repetition with no
  matching failed job record could be set aside vacuously
  **Location**: Phase 3 §2; Phase 4 §2
- 🟡 **Correctness / Safety**: No rule for absent values (`failure` None,
  step NotReported, no identifiable task step)
  **Location**: Phase 3 §2 (rules_met_by, the task step)
- 🟡 **Safety**: A real but wrong measured lane makes every failure eligible
  **Location**: Phase 2 §2 / D7
- 🟡 **Safety**: The "figures never used" guarantee rests on a README note on
  multi-repetition runs
  **Location**: What We're NOT Doing / Phase 5 / D4
- 🟡 **Architecture / Code Quality**: Phase 3's domain types cannot carry
  what the later phases need
  **Location**: Phase 3 §2
- 🟡 **Code Quality**: The measured-lanes check repeated instead of choosing
  a policy once
  **Location**: Phase 4 §3; Phase 5
- 🟡 **Correctness / Test Coverage**: Re-run standing undefined when several
  re-runs name the same set-aside
  **Location**: Phase 3 §2 (ReRunStanding)
- 🟡 **Compatibility**: Adding a defaulted field at `schema_version` 2
  contradicts the CI record's documented versioning policy (and no
  `measure:ci-diff` reader exists)
  **Location**: Phase 1; Key Discoveries; D12; Migration Notes
- 🟡 **Documentation / Test Coverage / Compatibility / Correctness**: The new
  every-field ledger test is red on existing entries
  **Location**: Phase 6
- 🟡 **Documentation**: Ledger and PP-1014 say set-aside figures are never
  used, contradicting the README caveat
  **Location**: Phase 6; Phase 5; D4
- 🟡 **Documentation**: Ledger template does not say whether set-aside runs
  belong in Run IDs per arm
  **Location**: Phase 6
- 🟡 **Test Coverage**: Cap boundary tested only from above
  **Location**: Phase 3 tests
- 🟡 **Test Coverage**: Waiting path tested only for an eligible failure
  **Location**: Phase 4 (_await_and_judge)
- 🟡 **Test Coverage**: Fail-closed inputs to rules_met_by not tested
  **Location**: Phase 3 tests
- 🟡 **Architecture**: History/records boundary must fail closed when they
  disagree (merged into the first finding)
  **Location**: Phase 4 §2

#### Minor

- 🔵 **Architecture / Code Quality**: Gathering that reads the port goes into
  the module meant to be pure
- 🔵 **Architecture**: runs re-implements push's orchestration and works out
  the runs that count in the command layer
- 🔵 **Architecture**: Unstated interaction with LandingStreak
- 🔵 **Code Quality**: The port rename leaves speed-named error types behind
- 🔵 **Code Quality**: Two rule-out names say something different from what
  they mean (`ALREADY_RE_RUN`, `LOG_UNREADABLE`; `RuleOut` as a type name)
- 🔵 **Code Quality**: `WouldPush.re_runs` duplicates the attempts' records
- 🔵 **Code Quality**: `ExperimentRecord` parsing becomes a three-way
  ad-hoc parser
- 🔵 **Correctness**: A dry run with a held failure lists an unmarked top-up
- 🔵 **Correctness**: A set-aside in an arm that met its target stays Owed
  and can mark an unrelated repetition
- 🔵 **Correctness**: Repeated `--measured-lane` values make an equivalent
  later push conflict
- 🔵 **Compatibility**: Measured lanes read from whichever attempt
  `_settings` meets first
- 🔵 **Compatibility**: `ci-experiment:runs` output for slugs without lanes
  left implicit
- 🔵 **Documentation**: README rewrite misses other sentences stating the old
  rule
- 🔵 **Documentation**: README goes stale between phases
- 🔵 **Documentation**: PP-1014 sentence and the ledger test cover less than
  requirement 7 asks
- 🔵 **Safety**: Ruling out is recomputed, not sticky
- 🔵 **Safety**: Validate trailer consistency, not just syntax
- 🔵 **Test Coverage**: ReRun allocation across several owed set-asides
- 🔵 **Test Coverage**: Exit 75 and "no new reads without lanes" not pinned
- 🔵 **Test Coverage**: Settings comparison edge cases
- 🔵 **Test Coverage**: No test against a real failure log

#### Suggestions

- 🔵 **Safety**: Rule out at once in flight when the cap is exhausted
- 🔵 **Correctness**: A measured lane cut short by a sibling's failure is
  never seen to fail
- 🔵 **Code Quality**: Share one slug-judging entry point; state the
  `task`/`test` vs `failing_tasks[0]` invariant
- 🔵 **Architecture**: One failure policy chosen once; recomputing makes past
  decisions depend on current code
- 🔵 **Test Coverage**: One helper declares a failure for both fakes;
  populated round-trip test

### Strengths

- ✅ All new logic sits outside the gate closure, and
  `test_gate_closure.py` stays unchanged as proof.
- ✅ Opt-in per slug through an immutable recorded setting; slugs without
  measured lanes keep `require_no_failed_repetition` at both call sites;
  an older checkout reading new trailers fails closed.
- ✅ Every candidate failure stays fatal; timeouts, set-up and probe
  failures stay fatal; the task step as the last `mise run` step fails
  closed for several task steps.
- ✅ Reusing the recomputed top-up (D9) needs no new stored state; the
  waiting path defers to `_push_step`, and `_awaited_before_pushing`
  prevents an unmarked top-up while a failure is held.
- ✅ An unparseable re-run trailer stops the push through
  `AttemptUnreadableError`.
- ✅ Test-led phases, a green-first rename refactor, every rule met named,
  and push tests mapped to acceptance criteria.

### Recommended Changes

1. **Make every absent or disagreeing input rule the slug out**
   (addresses: vacuous set-aside, absent values, fail-closed inputs) —
   drive failed jobs from the history's failed jobs; missing or
   disagreeing records, `None` failure, NotReported step or no task step
   rule out by name; test each.
2. **Require each measured lane to have run and finished in the failed
   job** (addresses: wrong measured lane, cut-short lane) — record the
   cost in the Decision Log.
3. **Reshape the Phase 3 model** (addresses: domain types, policy repeated,
   gathering in the pure module, runs re-implementing push) —
   `FailedJob.of(job, record, measured)` carrying its reasons, a `Held`
   judgement, a re-run outcome lookup, a `FailedRepetitionPolicy` chosen
   once, gathering in its own module, one entry point for push and runs.
4. **Define standings over every re-run naming a set-aside; add
   `NotNeeded`** (addresses: several re-runs, met-target set-aside).
5. **Bump the CI run record to version 3** (addresses: versioning policy).
6. **Scope the ledger test to the Re-runs field; scope the "never used"
   wording; guide Run IDs per arm** (addresses: ledger findings).
7. **Mark counting runs that hold a set-aside job in `ci-experiment:runs`**
   (addresses: figures-never-used guarantee, within the decided scope).
8. **Fill the test gaps and the minor items** (cap boundary, waiting-path
   refusals, allocation, exit 75, settings edge cases, real-log fixture,
   docs placement, renames, trailer consistency).

## Per-Lens Results

### Architecture

**Summary**: Sound structure; the Phase 3 interface does not match what
Phases 4 and 5 need, and failing closed depends on details the plan does
not state.

**Findings**: major — Phase 3's domain types cannot carry what later phases
need; major — the history/records boundary must fail closed; minor —
gathering in the pure module; minor — runs re-implements push's
orchestration; minor — LandingStreak interaction; suggestions — one policy
chosen once; recomputation makes past decisions depend on current code.

### Code Quality

**Summary**: Well-sized phases and domain naming; the Phase 3 model is
under-specified and the measured-lanes branch is repeated.

**Findings**: major — domain types; major — policy repeated; minor — pure
module takes on I/O; minor — speed-named errors kept; minor — misleading
rule names; minor — `WouldPush.re_runs` duplicate; minor — trailer parser;
suggestions — shared entry point; `task`/`test` invariant.

### Test Coverage

**Summary**: Test-led throughout; gaps at the cap boundary, several
re-runs, the waiting-path refusals and fail-closed inputs; Phase 6's test
cannot go green.

**Findings**: majors — every-field test; cap boundary; several re-runs;
waiting path; fail-closed inputs. Minors — allocation; exit 75 and no new
reads; settings edge cases; real-log fixture. Suggestions — one failure
helper; populated round trip.

### Correctness

**Summary**: Mostly fail-closed; a FAILED repetition with no matching
record, absent values and several re-runs are open; Phase 6 is red.

**Findings**: majors — vacuous set-aside; absent values; several re-runs;
every-field test. Minors — dry run with a held failure; met-target
set-aside stays Owed; repeated lanes. Suggestion — a cut-short measured
lane.

### Compatibility

**Summary**: Optional trailers fail closed in older code; the record
version reasoning contradicts the README and the ledger test breaks old
entries.

**Findings**: majors — record versioning policy; every-field test. Minors —
which attempt's lanes; runs output for slugs without lanes.

### Safety

**Summary**: Mostly fails closed; a missing job record, a wrong measured
lane and the multi-repetition figures guarantee could widen the
relaxation.

**Findings**: majors — missing job record; wrong measured lane; figures
guarantee rests on docs. Minors — unknown step; recomputed rule-outs;
trailer consistency. Suggestion — cap exhausted in flight.

### Documentation

**Summary**: Docs land in the right places; the "never used" claim
contradicts the caveat, the ledger test fails on old entries, and some
README sentences and phases are missed.

**Findings**: majors — never-used contradiction; every-field test; Run IDs
per arm guidance. Minors — other old-rule sentences; README stale between
phases; PP-1014 sentence coverage.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-28

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Safety / Correctness / Architecture**: A FAILED repetition with no matching failed job record could be set aside vacuously — Partially resolved (missing or disagreeing records rule out, but the history kept only the first failed job)
- 🟡 **Correctness / Safety**: No rule for absent values — Resolved
- 🟡 **Safety**: A real but wrong measured lane makes every failure eligible — Partially resolved (a cut-short libtest lane still read as finished)
- 🟡 **Safety**: The "figures never used" guarantee rests on a README note — Partially resolved (the Run IDs per arm guidance routed marked runs into comparisons)
- 🟡 **Architecture / Code Quality**: Phase 3's domain types — Resolved
- 🟡 **Code Quality**: The measured-lanes check repeated — Partially resolved (policy placed in the pure module with a raise-only interface)
- 🟡 **Correctness / Test Coverage**: Several re-runs naming one set-aside — Resolved
- 🟡 **Compatibility**: Record versioning policy — Resolved
- 🟡 **Documentation / Test Coverage / Compatibility / Correctness**: Every-field ledger test — Resolved
- 🟡 **Documentation**: "Never used" contradiction — Partially resolved
- 🟡 **Documentation**: Run IDs per arm guidance — Partially resolved
- 🟡 **Test Coverage**: Cap boundary; waiting path; fail-closed inputs — Resolved
- 🔵 Minors from pass 1 — Resolved, apart from the README sentence list and phase staleness (partially)

### New Issues Introduced
- 🟡 **Architecture / Correctness**: The history exposes only the first failed job of a repetition, so a second OS's measured-lane failure could go unjudged
- 🟡 **Architecture / Code Quality**: The failure policy sits in the pure module but must judge through the port; its raise-only interface does not cover its three callers
- 🟡 **Safety**: "Ran to its end" read from the runner summary does not show the measured lane passed, and is reported for a cut-short libtest lane
- 🟡 **Safety / Documentation**: The ledger template routes runs holding a set-aside job into Run IDs per arm; ledger, PP-1014 and README disagree on what to do with them
- 🟡 **Correctness**: `ci-experiment:runs` has no target, so it cannot tell Owed from NotNeeded
- 🔵 **Architecture / Code Quality / Correctness**: The re-run trailer's repetition check cannot run in `from_description`
- 🔵 **Code Quality**: Re-run allocation and `arms_needing` placed in push's plumbing
- 🔵 **Compatibility**: Phase 1's required field breaks unlisted test constructions; the rename leaves a stale module in `test_gate_closure.py`; recorded lanes re-checked on read
- 🔵 **Documentation**: Exit codes and API requests paragraphs; Phase 2 help text promising Phase 4 behaviour; Run IDs per arm sub-bullets; the real-failure test's two names
- 🔵 **Test Coverage**: `None` vs `NotReported` failing tests; validator's second clause; runs output per standing, held and unreadable; start-again command and report-once
- 🔵 **Safety**: Re-run marking validated only against its own attempt

### Assessment
Every pass-1 finding is resolved or narrowed, but the edits exposed five
new majors. All were fixed after this pass: the history carries every
failed job; the policy moved beside `judge_slug` with explicit
`before_pushing`, `after_waiting` and `reported` operations; a measured
lane needs a succeeded `TaskRecord` (D13); a run holding a set-aside job
is listed apart and not compared until PP-1085, with one rule in the
README (D19); the standing no longer depends on the push's target (D18).
The minors were fixed in place.

## Re-Review (Pass 3) — 2026-12-28

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Architecture / Correctness**: The history exposes only the first failed job of a repetition — Resolved
- 🟡 **Architecture / Code Quality**: The failure policy in the pure module with a raise-only interface — Resolved
- 🟡 **Safety**: "Ran to its end" read from the runner summary — Resolved (a succeeded `TaskRecord` with a `Finished in` time is required)
- 🟡 **Safety / Documentation**: Runs holding a set-aside job routed into Run IDs per arm — Resolved (one rule in the README; listed apart)
- 🟡 **Correctness**: `ci-experiment:runs` cannot tell Owed from NotNeeded — Resolved (D18)
- 🔵 Pass-2 minors (trailer check location, allocation and `arms_needing`, unlisted test constructions, stale gate-test module, lanes re-checked on read, Exit codes and API requests, Phase 2 help text, Run IDs sub-bullets, test names, `None` vs `NotReported`, validator clauses, runs output, start-again and report-once, re-run marking consistency) — Resolved

### New Issues Introduced
All minor or suggestions, and fixed in place after this pass:
- 🔵 **Safety**: listing and saved record could describe different GitHub run attempts — a run re-run on GitHub now rules out (`RECORD_UNREADABLE`)
- 🔵 **Correctness / Architecture**: dry-run mechanism for a held failure unstated — the arm holding it is left out of the dry run's attempts
- 🔵 **Correctness**: set-aside job IDs left out passing sibling jobs — `ArmRuns` lists every job of a set-aside repetition
- 🔵 **Correctness / Architecture**: `reported` said never to raise — contract restated
- 🔵 **Correctness**: phase 2 to 4 window — accepted as D20
- 🔵 **Architecture**: `judged` lacked the re-run markings input — `re_runs` added; re-run repetition check moved into a `PushedAttempt` invariant
- 🔵 **Code Quality**: Phase 5's two routes to the judgement; no home for the run lists; `ReasonedOutcome.jobs` ambiguity; `FailedJob.of` size — fixed (`ArmRuns`, non-empty `jobs` with `job` as a property, named rules)
- 🔵 **Test Coverage**: policy unit tests, lane succeeded in another step, two set-asides in one run, the fixture-size guard reference, real-log test moved into phases 1 and 3 — fixed
- 🔵 **Compatibility**: exact goldens to regenerate — listed; comparison goldens stay at version 2
- 🔵 **Documentation**: Run IDs placeholder for slugs without lanes, PP-1014 sentence coverage, NOT Doing wording, runs line tied to a work-item ID, Re-runs placeholder for left-out repetitions — fixed

### Assessment
No critical or major findings remain. The plan is acceptable for
implementation; the remaining items were minor and are fixed in place.
One open risk is recorded for the user: if the saved real PP-1022 flake
is ruled out (for example with `MEASURED_LANE_UNPROVEN` because mise stops
the release-guard lane), the relaxation would not apply to the flake
that motivated it, and the plan stops for a decision before phase 4
merges.
