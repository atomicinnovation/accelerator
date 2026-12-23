---
type: "work-item-review"
id: "PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class-review-1"
title: "Work Item Review: Judge experiment arms within a measured runner speed class"
date: "2026-12-23T01:43:03+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1063"
work_item_id: "PP-1063"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 5
tags: []
last_updated: "2026-12-23T02:00:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Judge experiment arms within a measured runner speed class

**Verdict:** REVISE

The item addresses one coherent capability: placing runners in speed
classes by a measured probe and judging the arms within a class. Its
evidence from E1 is sound and the arithmetic checks out. The five
settled decisions from the user are recorded in Requirements and
Drafting Notes. The new classification and top-up rules were not yet
precise enough to test or implement unambiguously. Three issues stood
out: the word "uncalibrated" covered two opposite ideas, figures just
past the outermost class had no stated handling, and the top-up's
shortfall rule had more than one reading. The calibration check had no
defined grouping rule and no exit if it failed. The within-noise
fixture left the spreads that decide its verdict unpinned, and no
criterion covered the commonest case, one class judged alongside a thin
one. Two couplings were also missing from Dependencies: PP-1043's
unfixed landed-count defect, which the top-up sits on, and the merge
order with PP-1043's branch, which holds the ledger.

### Cross-Cutting Themes

- **Calibration success is undefined and has no failure path** (flagged
  by: testability, clarity, completeness, scope). Nothing said how a
  repetition's task-figure group is derived or how guard-band
  repetitions count. Nothing said what closes the item if no probe part
  separates the runners.
- **Top-up rule ambiguity and its boundaries** (flagged by: clarity,
  testability, dependency). The rule left open what "short of it"
  refers to, how the shortfall is computed, what happens near the cap,
  and how cancelled, unrun repetitions count.
- **Requirements without criteria** (flagged by: completeness,
  testability). These were the local run, the prefix-tolerant line
  match, the JSON version bump, the record schema, and the probe's
  ordering in main.yml.

### Findings

#### Major

- 🟡 **Testability**: Within-noise fixture's verdict depends on
  unspecified within-class spreads
  **Location**: Acceptance Criteria
  The fixture fixes only the medians, but the accepted and regression
  rules read each class's minimum and maximum.
- 🟡 **Testability**: Calibration criterion has no defined procedure for
  task-figure groups and no failure path
  **Location**: Acceptance Criteria
  The criterion requires the probe's classes to agree with the
  task-figure groups, but never says how a group is derived.
- 🟡 **Testability**: No criterion covers one judged class alongside a
  thin class
  **Location**: Acceptance Criteria
  A bug that pools a thin class into a judged one would pass every
  criterion.
- 🟡 **Dependency**: Per-class top-up and cap sit on the unfixed
  landed-repetition defect PP-1043 found
  **Location**: Requirements: 5
  Cancelled, unrun repetitions would count towards the cap but towards
  no class.
- 🟡 **Dependency**: Unmerged PP-1043 branch holds the evidence and the
  ledger this item writes to
  **Location**: Dependencies
  The merge order between the two branches is unplanned.
- 🟡 **Clarity**: "Uncalibrated" means opposite things for a job and for
  a stratum
  **Location**: Requirements: 3, 4
  A reader could leave out every macOS job.
- 🟡 **Clarity**: Figures just beyond the outermost class are not
  covered
  **Location**: Requirements: 3
  The requirement did not say whether the outer classes are bounded, or
  what happens within one guard band past them.
- 🟡 **Clarity**: The top-up rule's referents and shortfall calculation
  are ambiguous
  **Location**: Requirements: 5
  Different readings push very different numbers of repetitions.

#### Minor

- 🔵 **Completeness**: Several stated requirements have no acceptance
  criterion
  **Location**: Acceptance Criteria
- 🔵 **Completeness**: No stated outcome if the required ubuntu
  calibration cannot be achieved
  **Location**: Assumptions
- 🔵 **Scope**: Conditional probe workload and the empirical premise
  leave part of the scope open
  **Location**: Requirements: 1; Assumptions
- 🔵 **Testability**: Live cost check can pass without any slow runner
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Several requirements have no corresponding
  criterion
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Top-up behaviour near the cap and with one arm
  capped is unspecified
  **Location**: Requirements: 5
- 🔵 **Dependency**: Record schema change affects other readers of saved
  records, which are not named
  **Location**: Technical Notes
- 🔵 **Dependency**: Post-merge comparisons need probe-bearing pre-merge
  runs that do not exist when this ships
  **Location**: Requirements: 6
- 🔵 **Dependency**: PP-1015 is still in progress while this item changes
  its generator and push command
  **Location**: Dependencies
- 🔵 **Clarity**: Requirement 6's quoted rule differs from the amended
  epic text the criterion expects
  **Location**: Requirements: 6; Acceptance Criteria
- 🔵 **Clarity**: Precedence among the overall verdicts is implied, not
  stated
  **Location**: Requirements: 4
- 🔵 **Clarity**: The set of measured main.yml jobs is described three
  different ways
  **Location**: Summary; Requirements: 1; Dependencies
- 🔵 **Clarity**: How strata are keyed is unclear for ubuntu and for
  Intel
  **Location**: Requirements: 3
- 🔵 **Clarity**: How unclassified repetitions count in the calibration
  check is unstated
  **Location**: Requirements: 3
- 🔵 **Clarity**: The checksum's scope and where its pinned value lives
  are unstated
  **Location**: Requirements: 1
- 🔵 **Clarity**: The probe-exclusion criterion uses the wrong baseline
  for the critical path
  **Location**: Acceptance Criteria

#### Suggestions

- 🔵 **Completeness**: Record schema change is mentioned only in
  Technical Notes
  **Location**: Requirements
- 🔵 **Scope**: Large story blocks five items; order delivery so the
  within-class verdict lands early
  **Location**: Requirements: 5; Dependencies
- 🔵 **Scope**: Unclear whether making post-merge comparisons
  class-aware is in scope
  **Location**: Requirements: 6
- 🔵 **Testability**: Assumption that a change acts alike on fast and
  slow runners is not checked
  **Location**: Assumptions
- 🔵 **Dependency**: macOS calibration relates to the macOS
  runner-assignment probe (PP-1034)
  **Location**: Requirements: 3
- 🔵 **Clarity**: Several shorthand terms are used without definition
  **Location**: Context; Requirements: 5

### Strengths

- ✅ Every requirement traces back to one problem with evidence behind
  it: E1's runner draw decided a verdict. The Context's fast and slow
  table agrees with PP-1043's findings.
- ✅ The item keeps "speed group" (measured from task figures) separate
  from "speed class" (calibrated).
- ✅ The E1-reproduction criterion pins exact per-class counts and
  shortfalls, and each verdict has a criterion driven by a fixture.
- ✅ The probe-exclusion and classification criteria are concrete.
- ✅ The settled decisions are recorded with their reasons, and the epic
  already carries the amended rule.
- ✅ The edges are clear: macOS calibration is out, E1's runs are not
  re-judged, and the top-up is capped.

### Recommended Changes

1. **Separate the two meanings of uncalibrated and bound the outer
   classes** (addresses: "Uncalibrated" means opposite things; Figures
   just beyond the outermost class). Call a stratum "with no
   calibration". Place a figure within one guard band past an outer
   bound in the outer class, and leave out a figure beyond that as
   uncalibrated.
2. **Define the calibration check and its exit** (addresses: Calibration
   criterion; No stated outcome; Conditional probe workload). Read the
   speed group from release-guard figures split at gaps of more than
   10%, allow no guard-band repetitions, cap the workload at three
   parts, and stop for the user's decision if calibration fails.
3. **Make the top-up rule exact** (addresses: Top-up referents;
   behaviour near the cap; landed-repetition defect). Top up the class
   nearest the target, never take an arm past the cap, and count
   cancelled, unrun repetitions towards neither a class nor the cap.
   Add worked examples, E1's draw among them.
4. **Pin the within-noise fixture's ranges and add the
   judged-plus-thin criterion** (addresses: Within-noise fixture; No
   criterion covers one judged class alongside a thin class).
5. **Add the missing criteria** (addresses: Requirements without
   criteria; live cost check; critical-path baseline). Cover the local
   run, the prefixed lines, the record and JSON versions, the probe's
   ordering in main.yml, a cost check with both classes, and the
   critical path against itself.
6. **Record the ordering couplings and the related readers** (addresses:
   Unmerged PP-1043 branch; PP-1015 in progress; schema readers;
   PP-1034; post-merge pre-merge runs).
7. **Tidy wording** (addresses: verdict precedence; measured main.yml
   jobs; strata keys; checksum; Requirement 6 against the epic;
   shorthand terms).

## Per-Lens Results

### Clarity

**Summary**: Unusually precise, and its numbers line up with E1's
evidence. The ambiguities that remained sat in the new classification
and top-up rules: the two meanings of uncalibrated, figures past the
outer classes, the referents of the top-up rule, and Requirement 6
against the amended epic.

**Findings**: three major (uncalibrated, outer figures, top-up
referents), seven minor (Requirement 6 against the epic, verdict
precedence, measured main.yml jobs, strata keys, calibration
unclassified, checksum, critical-path baseline), one suggestion
(shorthand terms).

### Completeness

**Summary**: Well populated, with every section present. The gaps were
requirements with no criteria and no stated outcome if calibration
fails.

**Findings**: two minor, one suggestion (schema change only in
Technical Notes).

### Dependency

**Summary**: The main couplings are captured. Five were missing: the
landed-count defect, the PP-1043 branch ordering, readers of saved
records, post-merge runs from before the merge, and PP-1015 in
progress.

**Findings**: two major, three minor, one suggestion (PP-1034).

### Scope

**Summary**: One coherent capability, at the large end for a story. The
user deliberately kept the main.yml probe and the top-up. The remaining
risks were the open-ended probe workload and the order of delivery.

**Findings**: one minor, two suggestions.

### Testability

**Summary**: Unusually testable. The E1-draw figures check out. The
weaknesses were the within-noise fixture's spreads, the calibration
criterion, and the missing judged-plus-thin case.

**Findings**: three major, three minor, one suggestion.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-23T01:46:54+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Testability**: Within-noise fixture's verdict depends on unspecified within-class spreads — Resolved
- 🟡 **Testability**: Calibration criterion has no defined procedure and no failure path — Partially resolved (grouping rule and exit added; no margin, no done condition on the stop path)
- 🟡 **Testability**: No criterion covers one judged class alongside a thin class — Resolved
- 🟡 **Dependency**: Per-class top-up sits on the unfixed landed-repetition defect — Resolved
- 🟡 **Dependency**: Unmerged PP-1043 branch holds the ledger — Resolved
- 🟡 **Clarity**: "Uncalibrated" means opposite things — Resolved
- 🟡 **Clarity**: Figures just beyond the outermost class are not covered — Partially resolved (now covered, but class geometry described two ways)
- 🟡 **Clarity**: Top-up rule referents ambiguous — Partially resolved (target and multi-stratum push undefined)
- 🔵 Minor findings from pass 1 — Resolved, apart from those carried into the new issues below

### New Issues Introduced
- 🟡 **Scope**: Calibration step can halt the story, with no defined way to close it
- 🟡 **Dependency**: The macOS live check depends on GitHub runner capacity and the in-run budget gate, which are not captured
- 🟡 **Clarity**: Class geometry described two incompatible ways (ranges with gaps against a boundary with a guard band)
- 🟡 **Clarity**: "The target" and how per-stratum shortfalls become per-arm pushes are undefined
- 🟡 **Testability**: Calibration pass is checked only on the data that set its boundaries, with no margin
- 🟡 **Testability**: The stop-at-calibration exit has no verifiable done condition
- 🔵 **Completeness**: No requirement asks for the macOS live check; one assumption untested; relates_to omits named items
- 🔵 **Scope**: Defect fix tied to the gated top-up; macOS live check gates closure; Summary omits schema and calibration work; delivery order
- 🔵 **Dependency**: Blocks not mirrored in the epic's child list; main.yml probe ordering; blocked items on stop; unnamed consumers
- 🔵 **Clarity**: Too-thin wording excludes an empty arm; judged figure implicit; dangling qualifiers in two criteria
- 🔵 **Testability**: Live checks must use the final workload; macOS slow-runner claim; top-up tie-break, target-met and multi-stratum cases; post-merge criterion; test-count baseline fixture; spreads unchecked

### Changes Made After Pass 2
- Classes redefined in one model: each class is its group's span of probe figures widened by the guard band. The guard band is the widest spread of the probe's repeats within one repetition, and the calibration holds only when adjacent groups' probe figures are more than twice the guard band apart.
- Stop path defined: on a stop, the item delivers the probe, its steps, the record's speed figures, the cancelled-repetition fix and a named ledger entry, and builds nothing further. It stays in progress, and the blocked items stay blocked until the user decides. A criterion for the stop path was added, with a delivery order.
- Target defined as `--repetitions` (default 5). A push is an arm's largest shortfall over the strata, and the cap counts repetitions across strata. Criteria added for the tie-break, the target-met case, the multi-stratum case and unclassified repetitions.
- The macOS live check is now a requirement (at least 3 repetitions). It may be recorded as pending if runners or the gate do not admit it, and the external dependency is recorded.
- Criteria added for post-merge per-class judging, the test-count baseline taken stratum-wide, and the per-class spreads in the JSON document. Live checks run with the shipped workload.
- Too-thin now includes an arm with no runs, and acceptance reads the figure under test.
- relates_to and References extended. The epic's child list names PP-1063. The Summary names the calibration and the schema changes. The untested assumption is marked as accepted.

### Assessment
Needs a further pass to confirm the class model, stop path and top-up arithmetic now read unambiguously.

## Re-Review (Pass 3) — 2026-12-23T01:48:46+00:00

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 **Scope**: Calibration step can halt the story with no defined way to close it — Partially resolved (the stop path is defined, but the item has no closing state on it)
- 🟡 **Dependency**: macOS live check depends on runner capacity and the gate — Resolved
- 🟡 **Clarity**: Class geometry described two incompatible ways — Resolved
- 🟡 **Clarity**: "The target" and multi-stratum pushes undefined — Resolved (minor wording issue remains)
- 🟡 **Testability**: Calibration pass has no margin — Partially resolved (margin added, but the guard band's source is not in the probe's output)
- 🟡 **Testability**: Stop path has no done condition — Resolved

### New Issues Introduced
- 🟡 **Scope**: Calibration outcome gates half the story, and the item can stay in progress indefinitely. The suggestion is to let it close on the stop path with a follow-up, or to split it at the calibration gate.
- 🟡 **Dependency**: The Blocks edges are not mirrored in the `blocked_by` of PP-1022, PP-1038, PP-1025, PP-1032 and PP-1036.
- 🟡 **Dependency**: The ubuntu calibration's preconditions are not stated: a writable Actions cache and organisation budget, the epic's GitHub token, and the experiment gate.
- 🟡 **Testability**: The guard band cannot be computed from the probe's reported figures, because the contract line carries no repeat spread. The success-path ledger also need not list each repetition's figures.
- 🔵 **Completeness**: Criteria are not split by calibration outcome, and the per-part figures and repeat-and-summarise behaviour have no criterion.
- 🔵 **Scope**: The cancelled-repetition fix is separable, and the item could have explicit milestones. The Summary omits the conditional scope.
- 🔵 **Dependency**: PP-1043's macOS arms and PP-1015's close are consumers of the fix. In-flight items that change main.yml jobs inherit the new invariant. PP-1050 is related.
- 🔵 **Clarity**: The stratum is named three ways. The top-up push and cap wording is dense. The calibration gap and the guard band's part are underspecified. The fix is credited to the per-class count only. The macOS live check reads as unconditional in Requirement 1.
- 🔵 **Testability**: A single group meets the success criterion vacuously. The evidence for each escalated workload is unclear. There are no criteria for job-level or crate-count regressions, or for speed-not-reported and multi-stratum cap cases in the top-up. The 8-run post-merge threshold has no observable effect. The macOS cost check may close unmet.

### Assessment
This is the third and final pass allowed. The item still needs changes: four major findings, centred on how the item closes when calibration fails, the mirrored blocker edges and calibration preconditions, and the guard band's evidence. It stays in draft for the user's decision.

## Re-Review (Pass 4) — 2026-12-23T01:57:05+00:00

**Verdict:** REVISE

Before this pass, the coordinator's decisions on pass 3 were applied. A
failed calibration now closes the item, with a ledger entry and a
follow-up item that the blocked items wait on. PP-1063 is now in the
`blocked_by` of PP-1022, PP-1038, PP-1025, PP-1032 and PP-1036. The
calibration's preconditions are stated: the gate, the `gh` login, the
API budget, and restore-only caches with the over-limit Actions cache.
The probe's line now carries each part's lowest and highest repeat, so
the guard band can be computed from saved records. One group observed
now keeps one class. The repetition-outcome fix is left to PP-1062,
which PP-1063 is now blocked by. "Stratum" is defined once in Context.

### Previously Identified Issues
- 🟡 **Scope**: Calibration outcome gates half the story with no closing state — Resolved (failed calibration closes the item with a follow-up)
- 🟡 **Dependency**: Blocks not mirrored in blocked_by — Resolved
- 🟡 **Dependency**: Calibration preconditions unstated — Resolved, though the warm-cache need is not tied to what restores it (see below)
- 🟡 **Testability**: Guard band not computable from the probe's output — Resolved
- 🔵 Pass 3 minors (single group vacuous, stratum named three ways, fix credited to the per-class count, regression and cap criteria) — Resolved

### New Issues Introduced
- 🟡 **Completeness**: No closing state for a calibration that fails on too few warm repetitions; the probe follow-up does not fit a cache failure
- 🟡 **Testability**: The warm-repetition minimum and the cold-count failure have no criterion
- 🟡 **Dependency**: The warm-cache need is not tied to the work or user action that stops eviction (PP-1017, the Actions budget)
- 🟡 **Dependency**: Stage 1 items that change `main.yml` jobs and are judged after merge (PP-1017, PP-1024, PP-1028, PP-1030) are not named
- 🟡 **Clarity**: The test-count criterion describes a fixture that cannot exist (below the stratum's lowest but not below the fast class's lowest)
- 🟡 **Clarity**: The failed-calibration path does not say how many parts must be tried, who adds them, or whether the 40-repetition rule applies to each re-run
- 🔵 **Clarity**: Who writes the calibration file; "gain" against "instead" for the follow-up in blocked_by; the epic's bullets against Requirement 6's post-merge bullet; the cap's "landed, settled or pending"
- 🔵 **Completeness**: Detecting an image change; no task names; no calibration cost estimate; the opposite-direction assumption has no owner
- 🔵 **Scope**: Story near epic size (deliver the probe as its own increment); calibration rounds unbounded
- 🔵 **Dependency**: E1 possibly still collecting when the generator changes; PP-1062's blocks lack PP-1063
- 🔵 **Testability**: Rule for choosing the classifying part; left-out reasons covered unevenly; post-merge pre-probe runs; probe independence; exact boundary of twice the guard band; pending repetitions under the cap

### Changes Made After Pass 4
- A too-cold experiment (fewer than 20 warm repetitions among its first 40) is now reported as too cold, not as a calibration outcome. It is recorded and re-run once `main`'s cache entries return, after `main` saves, after PP-1017, or after the user raises the budget. A criterion was added (19 of 40 warm, cold count 21).
- The calibration is bounded at two experiments. The second adds both extra parts, and the item fails only when that second experiment fails. Each part has its own guard band, and a deterministic rule picks the classifying part. `measure:calibrate-speed` writes the file entry, and the contributor commits it.
- The test-count criterion is rewritten so that both of its cases can be built. Criteria are extended for speed not reported, uncalibrated repetitions in the top-up, pending repetitions under the cap, post-merge runs from before the probe, probe independence, and the exact twice-the-guard-band boundary.
- Ordering now names PP-1017, PP-1024, PP-1028 and PP-1030 (added to relates_to), the probe merging as its own increment, and E1 still collecting. Dependencies notes that PP-1062's `blocks` gains PP-1063 when it merges.
- Wording fixes: the follow-up is added beside PP-1063. Requirement 6 separates the epic's two bullets from this item's post-merge application. The cap uses PP-1062's "landed". The probe task is `host:runner-speed`. Image changes are noticed by hand. A budget estimate was added, and macOS is never calibrated on one group observed.

### Assessment
Six major findings remained, so the verdict is REVISE. All six have been addressed in the work item. A fifth pass follows.

## Re-Review (Pass 5) — 2026-12-23T02:00:39+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Completeness**: No closing state for a calibration too cold to judge — Resolved (too cold is not a calibration outcome; it is re-run)
- 🟡 **Testability**: Warm-repetition minimum has no criterion — Resolved
- 🟡 **Dependency**: Warm-cache need not tied to what restores it — Resolved
- 🟡 **Dependency**: Stage 1 `main.yml` items not named — Resolved in Ordering, but see the Blocks finding below
- 🟡 **Clarity**: Test-count criterion described an impossible fixture — Resolved
- 🟡 **Clarity**: Failed path unclear on parts, actors and the 40-repetition rule — Resolved
- 🔵 Pass 4 minors — Resolved, apart from the opposite-direction check, which stays manual

### New Issues Introduced
- 🟡 **Dependency**: The Blocks bullet said other improvements wait for this item through the loops, but no improvement item is blocked by a loop. Only PP-1022's dependants wait.
- 🔵 **Dependency**: PP-1062's refusal of a failed repetition can end a long calibration slug. GitHub's ubuntu runner fleet is an unnamed external dependency. No one is named to add PP-1062's reverse edge.
- 🔵 **Scope**: Too-cold re-runs are unbounded. macOS calibration has no owner. The criteria do not mark the first increment. The post-merge rule may overlap with PP-1050.
- 🔵 **Completeness**: The too-cold ledger record has no criterion. `relates_to` and References disagree.
- 🔵 **Clarity**: "Figure" is used both for probe figures and for judged timings. The stratum's guard band is undefined outside holds. "Largest multiple" is unclear with three or more groups. "Span" is used for both raw and widened spans. A drafting note contradicts Requirement 1. The definition of "speed group" is narrow. Some actors are unnamed.
- 🔵 **Testability**: No concrete guard-band fixture. The tie, the macOS one-group case and the fails case write no entry, and three groups have no criterion. The resolution of pending repetitions is unstated. The case past 40 repetitions is undefined.

### Changes Made After Pass 5
- Blocks now names which items wait through PP-1022. It states that the stage 1 to 3 improvements (PP-1017, PP-1024, PP-1028, PP-1030, PP-1040 and stages 2 and 3) are deliberately not blocked, are judged by the pooled rule before this item lands, and say so in their ledger entries.
- Too-cold attempts are bounded at two, after which the item waits on PP-1017 or on the user's cache budget. A calibration slug that PP-1062 refuses is restarted and not counted. An experiment has at most 40 repetitions. A criterion now covers the too-cold ledger record.
- macOS strata are judged as one class until their calibration holds. The ubuntu fleet is listed under External. Run qualification belongs to PP-1050. Whoever moves the item to in progress checks PP-1062's reverse edge.
- New terms "judged timing", "observed span" and "class span" are used throughout. On one group observed, the all-core part classifies. The narrowest gap decides the classifying part. Each part's guard band is in the ledger. The drafting note is reconciled, the speed-group definition broadened, and the actors named.
- New criteria: a concrete guard band (0.5, giving class span 3.5 to 4.9), a tie, three groups, no entry written on fails or on macOS one group, and both outcomes for pending repetitions. References now match `relates_to`.

### Assessment
One major finding, which is now addressed, and minors only, so the verdict is COMMENT. Every finding from this pass has been addressed in the work item. This was the fifth and last pass. The item is set to ready.
