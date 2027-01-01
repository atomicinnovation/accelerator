---
type: "plan-review"
id: "2026-12-29-PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers-review-1"
title: "Plan Review: Run the Build-System Unit Tests Across pytest-xdist Workers Implementation Plan"
date: "2026-12-29T18:10:00+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1108-run-the-build-system-unit-tests-across-pytest-xdist-workers"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "performance", "safety"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-29T18:25:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Run the Build-System Unit Tests Across pytest-xdist Workers Implementation Plan

**Verdict:** REVISE

The code change is sound and correctly placed (the count in the lane
command, `-k` last, exit code 5 kept, the reader already xdist-aware), and
the plan follows PP-1014's loop in outline. It fell short on evidence: the
predictions ignored the `test:unit:cli` then `test:unit:frontend` floor and
the decision rule's sibling-task regressions, the comparison script could
not see outcomes or skips, the merge-watch claim was unsourced, and several
loop obligations (one shared base, entries for re-run slugs, post-merge
failure watch) were missing.

### Cross-Cutting Themes

- **Merge watch** (flagged by: architecture, standards, safety, correctness, test-coverage) — stated as fact without a source, and the check proposed could not exercise it.
- **Outcome-blind identity checks** (flagged by: code-quality, correctness, test-coverage) — the CI timing reader names no skip and keeps no outcome.
- **The floor and sibling regressions** (flagged by: performance, correctness) — the ubuntu floor was unstated, and a sibling lane's slowdown can reject a slug whose job is faster.
- **Loop obligations** (flagged by: standards, correctness, safety) — shared base, entries for suffixed slugs, Gate change entry on a yes, three-within-noise stop, post-merge comparison with the prediction.

### Tradeoff Analysis

- **Choice precision vs budget**: two counts on two OSes double the macOS runs; kept, since Requirement 2 asks for it, with the tie and one-class cases passed back.

### Findings

#### Major

- 🟡 **Performance**: The ubuntu prediction does not state the floor set by the next-longest lane — Phase 2
- 🟡 **Performance**: The critical path may move to the cli then frontend chain — Phase 2 / Phase 3 step 6
- 🟡 **Architecture / Standards / Safety / Correctness / Test Coverage**: The merge watch is assumed unaffected, and the check cannot exercise it — Current State, Phase 3 step 10
- 🟡 **Code Quality / Test Coverage / Correctness**: The comparison and identity checks cannot see skips or outcomes — Phase 2 step 1, Phase 3 steps 7 and 10
- 🟡 **Standards**: The base commit is not one base shared by all four slugs — Phase 2, Phase 3 step 5
- 🟡 **Standards**: A fresh slug after a fix has no Iteration entry before its push — Phase 3 step 6
- 🟡 **Standards**: Phases 1 and 2 could become pull requests without `mise run` green — Implementation Approach
- 🟡 **Correctness**: The plan ignores the rule that rejects a slug when any sibling task regresses — Phase 2, Phase 3 step 6
- 🟡 **Safety**: No post-merge watch for new contention flakes — Phase 4

#### Minor

- 🔵 **Performance**: No rule for counts within noise — Phase 3 step 8
- 🔵 **Performance**: Per-worker fixed costs not quantified — Performance Considerations
- 🔵 **Architecture**: The count copied by hand into the README — Phase 3 step 9, Migration Notes
- 🔵 **Code Quality**: The test name claims a comparison its body does not make — Phase 1
- 🔵 **Code Quality / Standards / Test Coverage**: The new fixture is missing from the docstring catalogue — Phase 1
- 🔵 **Test Coverage**: Characterisation tests never seen failing; the failing case avoids the spaced id — Phase 1
- 🔵 **Test Coverage**: The filter contract checked by count, not identity — Phase 3 step 4
- 🔵 **Correctness**: The one-slug-only class pass-back missing from step 8 — Phase 3 step 8
- 🔵 **Correctness**: No step writes a Gate change entry on a yes — Phase 2
- 🔵 **Correctness**: The `free_port()` race missing from the risk list — Current State
- 🔵 **Standards**: The post-merge step omits the comparison with the prediction — Phase 4
- 🔵 **Standards**: The three-within-noise stopping rule not named — Phase 3 step 6
- 🔵 **Standards**: The coverage check omits fetching PR heads and why experiment runs do not count — Phase 3 step 10
- 🔵 **Safety**: macOS pushes have no background, resume or emergency-stop handling — Phase 3 step 5
- 🔵 **Safety**: The rollback note undercounts what a revert touches — Migration Notes

#### Suggestions

- 🔵 **Architecture**: The diff-scope check assumes Phases 1 and 2 merged separately — Phase 3
- 🔵 **Code Quality**: The prose and the asserted ids disagree — Phase 1
- 🔵 **Performance**: A tail under `--dist load`; local roll-up timing cannot inform predictions — Phase 2
- 🔵 **Test Coverage**: Ten local runs do not reproduce runner contention — Phase 3 step 10

### Strengths

- ✅ The count lives in the lane command, respecting the experiment's protected files and the `test:integration:dev` precedent.
- ✅ A fixed count rather than `-n auto`, with the reason stated.
- ✅ One reader serves every in-repo consumer, so only a characterisation pin is needed there.
- ✅ Phases follow the real dependencies; the losing count's revision never reaches main.
- ✅ The stop rules carry Requirement 3's banned remedies, so a contention failure cannot be quietly worked around.
- ✅ Command and figure spellings match `tasks/README.md`.

### Recommended Changes

1. **State the floor and predict sibling regressions; ask before pushing how a sibling-only rejection is decided** (addresses: both performance majors, the correctness sibling-regression major).
2. **Cite the merge watch script and test its grep on serial and xdist logs with a flaky name failing; pass back the criterion's wording** (addresses: the merge-watch majors).
3. **Compare (node ID, outcome) pairs, including skips; use lane identities plus skipped counts for CI arms** (addresses: the outcome-blind majors, the filter-by-count minor).
4. **One base for all slugs; suffixed slugs with their own entries; `mise run` before any phase PR** (addresses: the standards majors).
5. **Watch post-merge failures and compare with the prediction** (addresses: the safety major, the post-merge minor).
6. **Tidy Phase 1's fixture, names and docstring; add the remaining stop rules, procedures and rollback** (addresses: the minors).

## Per-Lens Results

### Architecture

**Summary**: Fits the existing structure; weakest on the external merge watch and a hand-copied count.

**Findings**: 1 major, 1 minor, 1 suggestion (above).

### Code Quality

**Summary**: The production change is minimal; the supporting script and test name overclaim, and the fixture is uncatalogued.

**Findings**: 1 major, 2 minor, 1 suggestion (above).

### Test Coverage

**Summary**: Good red-green coverage of the change; verification steps were outcome-blind and the watch check could not exercise the watch.

**Findings**: 2 major, 3 minor, 1 suggestion (above).

### Correctness

**Summary**: The code change is correct; the experiment logic missed sibling-task regressions and relied on data the records do not hold.

**Findings**: 3 major, 4 minor (above).

### Standards

**Summary**: Follows the loop in outline; missed one shared base, entries for re-run slugs, `mise run` before phase PRs and the merge-watch criterion.

**Findings**: 4 major, 4 minor (above).

### Performance

**Summary**: Targets the right bottleneck; the CPU budget behind the prediction was thin and the floor unstated.

**Findings**: 2 major, 2 minor, 2 suggestions (above).

### Safety

**Summary**: Bounded risk; no post-merge flake watch and an unconfirmed merge-watch assumption.

**Findings**: 2 major, 2 minor (above).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Performance**: Ubuntu floor unstated — Resolved (cli then frontend chain from the after-side runs)
- 🟡 **Performance**: Critical path may move to the chain — Resolved (sibling medians recorded per slug)
- 🟡 **Merge watch** (five lenses) — Partially resolved (script cited; the check still could not fail)
- 🟡 **Outcome-blind checks** (three lenses) — Partially resolved (script compares outcomes, but its serial pattern missed skip reasons)
- 🟡 **Standards**: shared base, entries for suffixed slugs, `mise run` before phase PRs — Resolved
- 🟡 **Correctness**: Sibling-task regressions — Resolved (predicted, in the falsifier, decision asked before the push)
- 🟡 **Safety**: Post-merge flake watch — Resolved
- 🔵 Minors from pass 1 — Resolved

### New Issues Introduced
- 🟡 **Correctness**: The serial pattern missed `SKIPPED (reason)` lines
- 🟡 **Test Coverage**: The first-failing case might never exercise the spaced id
- 🟡 **Architecture**: The coverage criterion cannot pass while PP-1095 leaves baseline references missing
- 🟡 **Safety**: The merge-watch grep matches every failed unit log, and PR-run failures had no stop rule
- 🔵 README count, `-n 3` red step, per-count predictions, CI tail, log path, thin post-merge classes, fixture name, medians' home

### Assessment
Fixed: skip-reason pattern checked against the fixtures and the base's 13,080-test logs; one deterministic class-and-spaced failure, with ids holding ` - ` left out and that reader defect passed back; the coverage criterion judged against the base's missing set pending PP-1095, passed back; the watch's grep shown to match every log, the PR read by hand before any re-run, both passed back; and each minor.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Correctness**: Skip-reason pattern — Resolved
- 🟡 **Test Coverage**: Spaced-id determinism — Resolved
- 🟡 **Architecture**: PP-1095 dependency — Resolved (judged against the base's missing set; passed back)
- 🟡 **Safety**: Merge-watch masking and PR-run failures — Resolved (stop rule; passed back)
- 🔵 Pass-2 minors — Resolved

### New Issues Introduced
- 🔵 **Correctness**: Predictions did not apply the predicted sibling rise; criterion lacked the user-decision branch; stop rules missed baseline and sibling-lane failures; an isolation fix could split the counts' trees; the script did not strip mise's prefix — fixed after this pass (prefix stripping rechecked on both fixtures and on prefixed logs)
- 🔵 **Test Coverage / Safety**: The post-merge watch covered only this lane and first attempts — fixed after this pass
- 🔵 **Standards**: The falsifier did not refer to the predicted saving — fixed after this pass
- 🔵 **Performance / Architecture**: Budget estimate and lane-mix note — added to the entries' Notes
- 🔵 Suggestions (local contention stress, shim-build lock, README duplication) — left as noted

### Assessment
No major findings remain. The plan is ready for implementation once the user answers the pass-backs it names before the first push (gate change, sibling-only rejection, PP-1083 on main).
