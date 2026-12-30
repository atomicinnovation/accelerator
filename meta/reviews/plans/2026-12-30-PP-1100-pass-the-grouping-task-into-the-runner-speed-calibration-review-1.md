---
type: "plan-review"
id: "2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration-review-1"
title: "Plan Review: Pass the Grouping Task into the Runner Speed Calibration Implementation Plan"
date: "2026-12-30T06:39:09+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration"
target: "plan:2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "documentation"]
review_number: 1
review_pass: 2
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-30T06:40:02+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Pass the Grouping Task into the Runner Speed Calibration

**Verdict:** COMMENT

The code and test phases are sound: each red test fails for the reason
given, no use of the constant is missed, and every unit-test criterion has
a test that can fail. The ledger entry's figures, run lists and script
agree with the research. Its explanation did not: the Outcome gave one
cause where the research found two, and left out two of the research's
limits. Two major findings are below the threshold of three for REVISE.

Four lenses ran, the configured minimum. Architecture was left out as the
change threads one argument through existing types; no other lens applies.

### Cross-Cutting Themes

- **The Outcome departs from the research** (flagged by: documentation,
  correctness) — the cause given and its "27 to 107 s" range match neither
  the research nor the entry's own table.

### Findings

#### Major

- 🟡 **Documentation**: Outcome gives contention as the cause for all five
  candidates
  **Location**: Phase 3, Section 1, Outcome
  The research gives `build:cli:dev` a cause of its own: a race with
  `build:server:dev` for cargo's build lock. PP-1076 would inherit the
  wrong reason.
- 🟡 **Documentation**: Entry does not say the 40 runs are an incomplete set
  **Location**: Phase 3, Section 1, Source experiments and runs
  The research leaves out cancelled, unfinished and some failed runs, and
  says why more jobs could not change the result.

#### Minor

- 🔵 **Correctness**: The "27 to 107 s" range contradicts the table above it
  **Location**: Phase 3, Section 1, Outcome
  `test:integration:visualiser` reaches 128.16 s.
- 🔵 **Documentation**: "No figure in the job qualifies" is wider than the
  entry it cites
  **Location**: Phase 3, Section 2
  The entry covers five tasks. The research also ruled out the rest, the
  nearest being `test:integration:deny` at +4.2%.
- 🔵 **Documentation**: The reason for not running the experiment is implied,
  and one limit is missing
  **Location**: Phase 3, Section 1, Outcome
  The draws went through the shipped `calibrate` and come from many commits,
  where an experiment uses one.
- 🔵 **Documentation**: Reproduction gives no revision
  **Location**: Phase 3, Section 1, Reproduction
  The ledger's template asks for one, and the script reads the research's
  table by column position.
- 🔵 **Code Quality**: The `place` fixture adds a second way to build a
  single-core job
  **Location**: Phase 2, Section 2
  `test_speed_classes.py` already has `_job`, which a small helper can use.

#### Suggestions

- 🔵 **Correctness**: "held 17 times" can be read as a joint count
  **Location**: Phase 3, Section 1, Outcome
- 🔵 **Code Quality**: `draw_the_stand_in_orders_in_reverse` is easy to
  misread
  **Location**: Phase 1, Section 1

### Strengths

- ✅ The grouping task is a required argument, so no caller falls back to
  release-guard unnoticed.
- ✅ The two tasks order the same repetitions oppositely, so a missed use of
  the constant changes an assertion.
- ✅ The goldens run the real task on jobs that report no other task.
- ✅ The mutation fails exactly the five placement tests.
- ✅ All 37 run references, every range, gap and group, and the draw counts
  match the research.

### Recommended Changes

All were made in the plan on the day of the review.

1. **Give the two causes separately** (addresses: the contention and range
   findings)
2. **State what the 40 runs leave out and why it does no harm** (addresses:
   the incomplete set)
3. **Record that no other task qualifies, and that a smaller percentage does
   not help** (addresses: the wider claim)
4. **Say why no experiment ran, with the draws' limits** (addresses: the
   implied reason, the joint count)
5. **Give the research document's sha256, and say that the script needs no
   repository code** (addresses: the missing revision). A checksum is used
   because a commit id would change if the branch were rebased.
6. **Build the job from `_job`, and rename the draw
   `oppositely_ordered_draw`** (addresses: the code quality findings)

## Per-Lens Results

### Correctness

**Summary**: The plan is logically sound. Each red test fails for the stated
reason and passes after its green step, and no caller, constructor or use of
the constant is missed. Two small inaccuracies remain in the ledger text.

**Findings**: one minor (the range, high confidence) and one suggestion (the
joint count, medium), both above.

### Test Coverage

**Summary**: Testing is adequate and proportionate. Every unit-test criterion
has a test that would fail if the behaviour broke, all six uses of the
constant are covered, and the filters select the intended files.

**Findings**: none.

### Code Quality

**Summary**: The production change is small and simple, and its names match
the domain. The two findings are in the test code.

**Findings**: one minor (the job fixture, high confidence) and one suggestion
(the draw's name, medium), both above.

### Documentation

**Summary**: The entry is accurate on its data and fills every template
field. The weak spot is the Outcome: one cause for all five candidates, and
two limits dropped.

**Findings**: two major (high confidence) and three minor (one high, two
medium), all above.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T06:40:02+00:00

**Verdict:** COMMENT

Correctness, code quality and documentation ran again; test coverage had no
findings in pass 1.

### Previously Identified Issues

- 🟡 **Documentation**: Contention as the cause for all five — Partially
  resolved, then fixed (below)
- 🟡 **Documentation**: The 40 runs are an incomplete set — Resolved
- 🔵 **Correctness**: The "27 to 107 s" range — Resolved
- 🔵 **Documentation**: "No figure in the job qualifies" — Resolved
- 🔵 **Documentation**: The reason for not running the experiment — Resolved
- 🔵 **Documentation**: Reproduction gives no revision — Resolved
- 🔵 **Code Quality**: The `place` fixture — Resolved
- 🔵 **Correctness**: "held 17 times" — Resolved
- 🔵 **Code Quality**: The draw's name — Resolved

### New Issues Introduced

All were fixed after this pass.

- 🔵 **Correctness, Documentation** (minor): the lock race also splits
  `build:server:dev`'s figures — its 4 + 0 and 0 + 3 groups are the 7 jobs
  in which cli built first. The first cause now covers both tasks.
- 🔵 **Documentation** (suggestion): nothing checked the research document's
  sha256 before merge — Phase 3 has a criterion for it.
- 🔵 **Code Quality** (suggestion): the draw's shorter name left two calls
  that ruff would join — joined.

### Assessment

The plan is ready. Its code was applied to a throwaway copy of the
repository: the calibration, `calibrate-speed`, speed class and ledger tests
passed with the goldens unchanged, the mutation failed exactly the five
placement tests, and ruff and pyrefly were clean. The script's output matched
the expected output, and the final ledger text passed
`test_experiment_ledger.py`.
