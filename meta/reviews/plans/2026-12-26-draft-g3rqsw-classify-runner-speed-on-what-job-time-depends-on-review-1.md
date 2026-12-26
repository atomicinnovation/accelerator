---
type: "plan-review"
id: "2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on-review-1"
title: "Plan Review: Classify Runner Speed on What Job Time Actually Depends On Implementation Plan"
date: "2026-12-26T18:40:21+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "architecture", "documentation"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-26T19:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Classify Runner Speed on What Job Time Actually Depends On Implementation Plan

**Verdict:** REVISE

The offline evaluation is sound. Its script mirrors the repository's
calibration and placement exactly, the control reproduces the committed
calibration and the ledger's verdicts, and the recorded numbers recompute
from the ledger table. The negative result holds for every candidate
evaluated. The plan needs revision for four reasons. Path A's Phase 4A
rests on an edge PP-1022 does not have, and leaves this draft item's own
promotion and ID change unhandled. The "structural" generality of the
negative result assumes a fixed grouping rule, which the item never
fixes. The ledger-reproduction instructions cannot be used from the
ledger alone. And one causal claim (same runs placed as K0) was never
checked.

### Cross-Cutting Themes

- **Phase 4A starts from a false premise, and this item's promotion is
  unhandled** (flagged by: correctness, test-coverage, documentation).
  PP-1022's `blocked_by` does not name the draft. The ledger heading and
  README pointer would cite a draft ID that promotion changes.
- **The grouping rule is held fixed without saying so** (flagged by:
  correctness, architecture). Grouping on a probe figure, or a finer
  release-guard gap, needs no probe or record change and was not
  evaluated.
- **The reproduction and checks are not runnable as written** (flagged
  by: documentation, test-coverage, correctness, architecture). The
  script must be extracted by hand from markdown, its copies root is
  local, the 8-field grep is unbounded, and the output is compared by eye.

### Tradeoff Analysis

- **Completeness of evidence vs zero requests**: test-coverage wants S3
  measured before any Path B adoption, while the zero-request constraint
  leaves it unevaluated. Recommendation: keep it unevaluated on Path A
  (it cannot change the outcome), and make a re-fetch plus a measured S3
  part of Path B's gate.

### Findings

#### Major

- 🟡 **Correctness / Test Coverage / Documentation**: Phase 4A assumes
  PP-1022 already names this item, and never handles this draft item's
  own promotion
  **Location**: Phase 4A
  The red check cannot fail, there is nothing to replace, and draft-ID
  references in the ledger and README would go stale.
- 🟡 **Correctness / Architecture**: The negative conclusion's
  "structural" generality rests on a fixed grouping rule that the item
  does not fix
  **Location**: Key Discoveries; What We're NOT Doing; D1
  Neither a probe-figure grouping nor a finer release-guard gap was
  evaluated.
- 🟡 **Documentation**: The plan says the wrong ledger entries are
  missing from this branch
  **Location**: Phase 1 step 1; Phase 2A step 3
  This branch's ledger already holds `speed-calibration-ubuntu-2`, but
  not the E1 entries.
- 🟡 **Documentation**: Reproduction instructions are not usable from the
  ledger entry alone
  **Location**: Phase 2A Reproduction field
  It needs the extract-and-run steps, a re-fetch command and the
  retention deadline.
- 🟡 **Test Coverage**: The claim that the negative result rests on
  (same runs placed as K0) is never checked
  **Location**: Phase 1; Key Discoveries
  K1's smallest rise of 9% against K0's 10% hints that membership
  differs.
- 🟡 **Test Coverage**: The Path B gate could declare a candidate
  qualified without evaluating S3
  **Location**: Phase 1 step 3; D3

#### Minor

- 🔵 **Architecture**: The reproduction depends on unpinned internal APIs
  and has no recorded revision
- 🔵 **Architecture**: Stale-version strata degrade differently from
  probe-checksum staleness (D8)
- 🔵 **Architecture**: The figure-major file shape needs validation for
  an invariant a class-major shape guarantees (D9)
- 🔵 **Architecture**: Landing the version bump before recalibration
  leaves ubuntu degraded across phases (Path B)
- 🔵 **Documentation**: A new entry kind is placed in another kind's
  section, citing a requirement that doesn't say so (D6)
- 🔵 **Documentation**: PP-1014's "Tooling and preconditions" children
  list is not updated
- 🔵 **Documentation**: The template asks for the first failed criterion,
  while the table records all of them
- 🔵 **Documentation**: The README pointer gives no ledger path and sits
  in an unrelated paragraph
- 🔵 **Test Coverage**: Phase 1's "automated" checks are a person
  comparing printed output with a table
- 🔵 **Test Coverage / Correctness / Documentation**: The 8-field grep
  cannot be run as written
- 🔵 **Test Coverage**: Nothing checks that README.md changes only by a
  pointer, and the diff baseline is ambiguous
- 🔵 **Correctness**: The `tasks/` diff check could give a false failure
  after the rebase onto PP-1043
- 🔵 **Correctness**: Some candidate/criterion results are missing,
  without a stated reading of the AC
- 🔵 **Correctness**: D1's claim that dropping the single widest spread
  is "the only trimming available" is false
- 🔵 **Test Coverage**: Path B's evidence test is skipped in CI;
  `test_committed_calibration.py` is not covered; the band-floor fixture
  never makes the floor bite; the outside-span vs disagree case and the
  schema-3 goldens are untested; the macOS statement branches are
  untested

#### Suggestions

- 🔵 **Architecture**: Treat any version below the current one as stale,
  not version 1 only
- 🔵 **Architecture**: Give the follow-up an exit condition and a cost
  tradeoff
- 🔵 **Documentation**: Write the full sha256 in the entry

### Strengths

- ✅ The script mirrors `speed_calibration.py` (10% grouping,
  gap > 2·band, order check, inclusive spans), and it judges through the
  real `compare_arms` via the `RunnerSpeedClassification` seam.
- ✅ The control comes first: K0 reproduces the committed calibration and
  the ledger's E1 verdicts before any candidate is trusted. The +10%
  injection is a positive control for detection.
- ✅ The recorded bands, gaps, multiples and spans recompute from the
  ledger table, and an all-core band passing S1 must lie in
  [0.0263, 0.02725).
- ✅ Path A leaves `tasks/` untouched apart from one pointer, with sha256
  and diff guards. Each documentation phase opens with a check that
  fails first.
- ✅ D7 promotes the follow-up before moving the edge.

### Recommended Changes

1. **Promote this item before Path A writes its ID; restate Phase 4A as
   adding edges** (addresses: Phase 4A premise, stale draft IDs, PP-1014
   list)
2. **Evaluate grouping candidates and state the reading of the item's
   scope** (addresses: fixed-grouping generality, trimming claim)
3. **Check per-run placement against K0 and correct the causal claim**
   (addresses: unchecked causal claim)
4. **Make the reproduction durable**: a full command, a committed
   expected output to diff against, the revision, a re-fetch command and
   the retention deadline (addresses: reproduction, by-eye checks,
   unpinned APIs)
5. **Fix the ledger facts, section and template; give exact range
   checks** (addresses: wrong-entries, D6, template, grep, README-only)
6. **Gate Path B on a measured S3, and address Path B's minor design and
   test gaps** (addresses: S3 gate, D8/D9, phase landing, Path B tests)

## Per-Lens Results

### Correctness

**Summary**: The script matches calibration and placement. The recorded
numbers are correct, and the negative result holds for the evaluated
candidates and any all-core band rule. The broader claim does not, since
grouping was held fixed. Phase 4A assumes edges that do not exist.

**Findings**: major, Phase 4A premise and promotion (high); major, fixed
grouping generality (medium); minor, missing candidate/criterion pairs;
minor, trimming claim false; minor, unbounded grep; minor, diff baseline
after rebase.

### Test Coverage

**Summary**: The control and positive control are real. The checks are
by eye, the causal claim is unchecked, Phase 4A's red check is false, and
Path B misses several acceptance-criterion tests.

**Findings**: major, Phase 4A false premise; major, same-runs claim
unchecked; major, Path B gate without S3; minor, by-eye checks; minor,
grep; minor, README-only; minor, evidence skipped in CI; minor, committed
calibration test; minor, floor fixture; minor, placement edge cases and
schema; minor, macOS branches.

### Architecture

**Summary**: The structural conclusion holds against the code. The
hand-off does not single out regrouping. The reproduction is tied to
unpinned internals. Path B's stale handling, file shape and phase landing
need rethinking.

**Findings**: major, regrouping hand-off; minor, unpinned reproduction;
minor, staleness divergence; minor, figure-major shape; minor,
degraded-between-phases; suggestion, any older version; suggestion,
follow-up exit.

### Documentation

**Summary**: Path A matches Requirement 5 in outline, but several facts
are wrong (PP-1022's edges, which ledger entries exist), draft IDs would
go stale, and the reproduction is not usable from the entry.

**Findings**: major, PP-1022 premise; major, stale draft IDs; major,
wrong ledger entries; major, reproduction; minor, section and D6; minor,
PP-1014 list; minor, template field; minor, README pointer; suggestion,
sha256 and grep.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-26

**Verdict:** COMMENT

Run as one combined reviewer over the correctness, test-coverage,
architecture and documentation lenses.

### Previously Identified Issues

- 🟡 **Correctness / Test Coverage / Documentation**: Phase 4A premise and
  this item's promotion: Resolved (step 0 promotes the item; Phase 4A
  replaces an edge step 0 adds).
- 🟡 **Correctness / Architecture**: Fixed-grouping generality: Resolved
  (G1–G3 evaluated; D10; the "any grouping" argument recomputes).
- 🟡 **Documentation**: Wrong ledger entries said missing: Resolved.
- 🟡 **Documentation**: Reproduction not usable from the entry: Resolved.
- 🟡 **Test Coverage**: Same-runs claim unchecked: Resolved (per-run
  placement in the expected output; only baseline reps 24 and 25 differ).
- 🟡 **Test Coverage**: Path B gate without S3: Resolved.
- 🔵 **Architecture**: Reproduction pinning: Partially resolved, then
  fixed after this pass (the code revision and the jj change ID, replaced
  by the `main` commit after merge).
- 🔵 **Documentation**: README pointer placement: Partially resolved,
  then fixed after this pass (anchored immediately after the
  classifying-part sentence).
- 🔵 **Test Coverage**: Path B test gaps: Partially resolved (conditional
  path; the committed-calibration, floor, outside-span, schema-3,
  CI-fixture and macOS-input items added).
- 🔵 All other minor findings and suggestions: Resolved.

### New Issues Introduced

- 🟡 **Test Coverage**: The new ledger kind and section break
  `tests/unit/tasks/test_experiment_ledger.py`. Fixed: Phase 2A now
  changes those tests first and sees them fail, and the Testing Strategy
  is corrected.
- 🔵 **Documentation**: The README anchor is mid-paragraph. Fixed.
- 🔵 **Correctness**: D3 contradicted K2's row. Fixed.
- 🔵 **Test Coverage**: The draft-ID grep would match artifact IDs.
  Fixed (it targets work-item references; artifact IDs are exempt).
- 🔵 **Documentation**: PP-1014 "ordered before PP-1022" had no meaning.
  Fixed.
- 🔵 **Documentation**: PP-1065 and PP-1068 notes assumed a
  recalibration. Fixed (worded for the negative outcome).
- 🔵 **Documentation**: PP-1014, PP-1065 and PP-1068 were not synced.
  Fixed.

### Assessment

One major and six minor findings, all addressed in the plan after this
pass. Below the revise threshold, the plan is acceptable and ready for
implementation.
