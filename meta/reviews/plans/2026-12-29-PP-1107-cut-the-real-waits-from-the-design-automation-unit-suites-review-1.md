---
type: "plan-review"
id: "2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites-review-1"
title: "Plan Review: Cut the Real Waits from the Design-Automation Unit Suites Implementation Plan"
date: "2026-12-29T18:05:29+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1107-cut-the-real-waits-from-the-design-automation-unit-suites"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "performance", "standards"]
review_number: 1
review_pass: 2
tags: ["build-system", "design-automation"]
last_updated: "2026-12-29T18:13:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Cut the Real Waits from the Design-Automation Unit Suites Implementation Plan

**Verdict:** REVISE

The plan targets the right bottleneck (the lane equals its slowest suite once
every suite starts together), keeps allowances, real-timing cases and
production defaults intact, and phases its levers. Its weak points are the
evidence and isolation around the extra concurrency: the start-up burst is
unsized, only Phase 1 and the final code get CI contention runs, and nesting
`supervised-daemon`'s describes widens a process-wide `unhandledRejection`
listener across blocks. Phase 3 converts cases out of the loop's order, one
of them classified margin-bound, and two mutations discriminate weakly.

### Cross-Cutting Themes

- **No per-phase contention evidence** (flagged by: test-coverage,
  architecture, performance) — Phases 2–3 add to the burst with only local
  runs, so "revert the phase that added the burst" cannot be applied.
- **Process-global state across nested describes** (flagged by:
  architecture, correctness, test-coverage) — `:315`'s listener would see
  rejections from every block, against the no-shared-state precondition.
- **Phase 3 order and content** (flagged by: performance, correctness,
  architecture, code-quality) — its conversions save no wall time, run while
  another suite sets it, `:113` was classified margin-bound, `:100` would sit
  under a describe that no longer names its runner.
- **Lane table and concurrency policy shape** (flagged by: code-quality,
  architecture, standards, correctness) — a positional 3-tuple, and a
  halving fallback that cannot find the highest passing setting.

### Findings

#### Major

- 🟡 **Test Coverage / Architecture**: Describe-level concurrency gets no CI contention evidence of its own
  **Location**: Phases 2-3 Success Criteria; Performance Considerations
- 🟡 **Architecture / Correctness**: The `unhandledRejection` listener becomes shared between describes
  **Location**: Phase 4
- 🟡 **Performance**: The start-up CPU burst is asserted but never sized against the allowance
  **Location**: Performance Considerations; Measurement procedure
- 🟡 **Correctness**: `:113` is converted although the classification marks it margin-bound
  **Location**: Phase 1 §1; Phase 3 §2
- 🟡 **Correctness**: Halving the setting cannot find "the highest setting that passed"
  **Location**: Phase 1 §5
- 🟡 **Test Coverage**: Shortening `ENTRY_POINT_FIRST_LAUNCH_MS` to 200 ms shrinks the gap that lets the mutation be caught
  **Location**: Phase 3 (`:237`)
- 🟡 **Code Quality**: Converted `:100` would sit under a describe whose name contradicts its fixture
  **Location**: Phase 3 (`:100`)

#### Minor

- 🔵 **Correctness / Performance**: Phase 3 converts cases in a suite that no longer sets the wall time
- 🔵 **Correctness**: The `:237` mutation is caught by the sum assertion, not the shortened launch
- 🔵 **Test Coverage**: The `:100` conversion changes the scenario; its mutation does not exercise the warm-up
- 🔵 **Architecture**: Phase 3 bundles a burst-adding change with conversions
- 🔵 **Architecture**: A concurrent wrapper makes concurrency the default for future describes
- 🔵 **Code Quality**: Two unnamed runner fixtures; shortened first-launch values derived inconsistently
- 🔵 **Code Quality / Standards**: Positional 3-tuple in `_DESIGN_AUTOMATION_LANES`
- 🔵 **Code Quality**: Module-level helpers between describes are unaccounted for
- 🔵 **Test Coverage**: The argv test cannot tell the discovered count from a hard-coded 17
- 🔵 **Standards**: The README section named does not exist; wrapper names repeat their children

#### Suggestions

- 🔵 **Performance**: single timing samples; uncapped concurrency growth
- 🔵 **Code Quality / Architecture**: name the concurrency policy so a fallback changes one place
- 🔵 **Test Coverage**: nothing lasting guards the wrappers against a silent revert
- 🔵 **Standards**: record the convention durably; name the new fixture

### Strengths

- ✅ Targets the critical path and identifies `browser-warm-up :86` as a real-timing floor.
- ✅ Keeps contention allowances, production defaults and real-timing bounds intact; rejects mock timers for a structural reason.
- ✅ Red-green argv test that also pins the integration lane's unchanged command.
- ✅ Sound mutation procedure; floors and zero-skip rule kept.
- ✅ Each lever separately revertible and measured.

### Recommended Changes

1. **Split slow files instead of nesting their describes** (addresses: shared
   listener, future-default concurrency, wrapper names, helpers, describe
   naming) — separate files give process isolation, leave case names
   unchanged and use the per-file concurrency of Phase 1.
2. **Add ≥2 CI `test-unit` jobs per OS to every phase, and size the burst**
   (user+sys time, peak live daemons) (addresses: contention evidence, burst).
3. **Reorder: split `browser-warm-up`, split `supervised-daemon`, then convert
   `browser-warm-up`'s cases as the last round, in their own phase**
   (addresses: order, bundling, zero saving).
4. **Reclassify `:113` as controllable with its arithmetic; move `:100` under
   a describe and fixture named for its runner, with a warm-up mutation;
   give `:237` a sum-preserving mutation and a launch with a recorded margin
   over a pinned load** (addresses: `:113`, `:100`, `:237`).
5. **Model lanes as a `NamedTuple`; name the concurrency policy; search the
   fallback from the suite count downwards** (addresses: tuple, fallback).
6. **Add a README section for the unit lane; take medians** (addresses:
   README, samples).

## Per-Lens Results

### Architecture

**Summary**: Well structured, four revertible levers; weak on per-phase
contention evidence and on process-global coupling in `supervised-daemon`.
**Findings**: 2 major, 3 minor, 2 suggestions (as above).

### Code Quality

**Summary**: Small and proportionate; risks in the converted `browser-warm-up`
cases' naming and placement, unnamed fixtures, the positional tuple, and
helpers between describes.
**Findings**: 1 major, 4 minor, 1 suggestion.

### Test Coverage

**Summary**: Sound red-green and mutation strategy; gaps in per-phase
contention evidence and in how well the `:237` and `:100` mutations
discriminate.
**Findings**: 2 major, 3 minor, 1 suggestion.

### Correctness

**Summary**: Mechanics hold; the loop's rules are misapplied (`:113`, Phase 3
order), the fallback cannot find the highest passing setting, and the
shared listener breaks the no-shared-state precondition.
**Findings**: 3 major, 2 minor, 1 suggestion.

### Performance

**Summary**: Right bottleneck and floor; burst unsized; Phase 3's conversions
save nothing when done.
**Findings**: 1 major, 1 minor, 2 suggestions.

### Standards

**Summary**: Follows conventions; README target missing, wrapper names
repeat children, new convention unrecorded, fixture unnamed.
**Findings**: 2 minor, 3 suggestions.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29T18:13:45+00:00

**Verdict:** COMMENT

The plan was revised to split slow files into separate suites instead of
nesting their describes, add per-phase CI contention evidence and burst
sizing, reorder the conversions into a final phase, and model lanes as a
`NamedTuple`.

### Previously Identified Issues
- 🟡 **Test Coverage / Architecture**: No per-phase CI contention evidence — Resolved
- 🟡 **Architecture / Correctness**: `unhandledRejection` listener shared between describes — Resolved (files split; `:315` keeps today's siblings)
- 🟡 **Performance**: Burst unsized — Partially resolved, then fixed (start-up-window sizing with a threshold)
- 🟡 **Correctness**: `:113` converted though classified margin-bound — Resolved (reclassified with arithmetic)
- 🟡 **Correctness**: Halving cannot find the highest passing setting — Partially resolved, then fixed (bisection with full evidence per setting; a cap ends the loop)
- 🟡 **Test Coverage**: `:237` gap — Resolved
- 🟡 **Code Quality**: `:100` under a contradicting describe — Resolved
- 🔵 Minor and suggestion findings of pass 1 — Resolved, except uncapped growth (Partially resolved: README re-measure rule)

### New Issues Introduced
- 🟡 **Test Coverage**: suite-floor bumps had no test — fixed: a refusal test and a floor-pins-the-tree test (passed back as a convention change)
- 🔵 **Correctness**: moving `forkedDaemon` breaks its `run.js` path — fixed (resolve from the fixture; "moves plus import and path rewrites")
- 🔵 **Correctness / Performance**: `daemon-lifetime` after split ≈10.8 s — fixed (criterion under 12 s)
- 🔵 **Correctness**: `:100` mutation (a) needs a marker dir — fixed
- 🔵 **Correctness**: `:237` margin arithmetic — fixed (`1000 − 50 − L`, L under full concurrency)
- 🔵 **Code Quality / Standards**: single-consumer helpers in shared fixtures, duplicate `againstTheFakeBrowser` exports, dead `IDENTITY_NEVER_HANDED_OVER`, runner count — fixed
- 🔵 **Standards**: new file names lacked the module prefix; fixture module names — fixed
- 🔵 **Architecture**: phase order fixed in advance; revert order; `slow-first-launch` cohesion — fixed
- 🔵 **Test Coverage**: discovered count unpinned in Phase 1; case identity by eye; local runs vs contention; `:113` second mutation; guard wording — fixed
- 🔵 **Performance**: `browser-warm-up.test.js` after Phase 5 — fixed (≈8 s in table)

### Assessment
One major remained (below the threshold of three) and has been addressed;
the plan is acceptable for implementation. Open decisions are passed back
to the coordinator (margin reading, conversion scope, floor reading and
floor-pin convention).
