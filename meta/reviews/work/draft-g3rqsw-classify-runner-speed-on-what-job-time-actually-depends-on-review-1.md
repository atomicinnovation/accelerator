---
type: "work-item-review"
id: "draft-g3rqsw-classify-runner-speed-on-what-job-time-actually-depends-on-review-1"
title: "Work Item Review: Classify runner speed on what job time actually depends on"
date: "2026-12-26T18:14:34+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-g3rqsw"
work_item_id: "draft-g3rqsw"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-26T19:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Classify runner speed on what job time actually depends on

**Verdict:** REVISE

The item is well evidenced and coherent: every Context figure traces to
the PP-1043 Findings and the ledger, the Out of scope list is clear, and
the ACs pair a false-rejection check with an injected-regression check.
It needs revision because the "no design works" path has no definition
of done, a fixture AC's expected outcome depends on which guard-band
design ships, the E1 criterion could be met by leaving the fast-class
runs unjudged and leans on the release-guard figure the candidate could
truly affect, and sibling items changing the same probe and calibration
(PP-1068, PP-1065) are not captured.

### Cross-Cutting Themes

- **Failure path has no definition of done** (flagged by: completeness,
  clarity, scope, testability, dependency) — Requirement 3 allows closing
  with no design shipped, but every AC assumes success, and the PP-1022
  edge on that path is unstated.
- **Design-dependent fixture** (flagged by: clarity, testability) — the
  "0.03 s spread, 0.04 s gap → fails" fixture can hold under a
  lowest-to-median band.
- **Open design bundled with build-out** (flagged by: scope,
  completeness) — the item's size depends on which design wins; the
  decision point is not marked.
- **Requirements without criteria** (flagged by: completeness,
  testability) — placement outcomes, the per-measure report, the
  calibration file's rationale, and README duties lack ACs.

### Findings

#### Major

- 🟡 **Completeness/Clarity/Testability**: The "no design meets the criteria" outcome has no acceptance criterion
  **Location**: Requirements (3) / Acceptance Criteria
  The fallback is a legitimate close but undefined as done; ACs should be split by outcome as PP-1063 does.
- 🟡 **Clarity/Testability**: Fixture for "fails" gives different outcomes for different guard-band designs
  **Location**: Acceptance Criteria
  A symmetric 0.03 s spread gives a lower-side band of ~0.015 s, under which a 0.04 s gap separates.
- 🟡 **Clarity**: New terms "classifying measure", "placing figure" and parts that "agree" are undefined
  **Location**: Requirements
  Criteria quantified over placing figures cannot be checked until the terms are defined.
- 🟡 **Testability**: E1 "no rejection" criterion passes if the problem runs are left unclassified
  **Location**: Acceptance Criteria
  The slow class alone satisfies "at least one class judged"; a coverage floor is needed.
- 🟡 **Testability**: False-rejection criterion relies on release-guard, which the candidate may truly affect
  **Location**: Acceptance Criteria
  Make the tasks that finish before the lane the primary signal.
- 🟡 **Testability**: Real-data evidence is all in-sample
  **Location**: Requirements (3)
  Add a held-out check, e.g. `e1-release-guard-ubuntu-without-lane`.
- 🟡 **Dependency**: Uncaptured coupling with PP-1068
  **Location**: Dependencies
  PP-1068 assumes the ubuntu workload, checksum and calibration stay unchanged.
- 🟡 **Scope**: An empirical design search is bundled with implementing and shipping the chosen design
  **Location**: Requirements
  Split a spike or make design selection an explicit first milestone with a re-sizing checkpoint.

#### Minor

- 🔵 **Dependency**: Overlap with PP-1065's refactor of the same seams is not captured
  **Location**: Dependencies
- 🔵 **Dependency**: The PP-1022 edge is recorded only on this item's side
  **Location**: Dependencies
- 🔵 **Dependency**: PP-1022's fate on the failure path is unstated
  **Location**: Requirements
- 🔵 **Dependency**: Other ubuntu verdicts recorded under the old classes are not addressed
  **Location**: Context
- 🔵 **Scope**: The macOS calibration statement sits outside the ubuntu purpose
  **Location**: Requirements
- 🔵 **Completeness/Testability**: README duties, per-measure report, calibration-file rationale, placement outcomes and record schema bump lack criteria
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Injected 10% regression is a weak test of detection near the 5% rule
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Probe budget criterion samples too few runs
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "A/A-like" sits uneasily with no-rejection on release-guard; Assumption's "it" unclear
  **Location**: Summary / Assumptions
- 🔵 **Clarity**: Cross-bullet pronouns and ambiguous fixture quantities in AC1–AC3
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: Some evidence phrasing has unclear baselines or units
  **Location**: Context

#### Suggestions

- 🔵 **Completeness**: Name where the design decision is recorded and that the 20 s budget can rule designs out first
- 🔵 **Dependency**: Re-fetching saved runs depends on GitHub Actions log retention
- 🔵 **Testability**: State how the regression is injected into saved records
- 🔵 **Clarity**: Gloss inherited shorthand (holds, fails, too cold, E1, A/A)

### Strengths

- ✅ Context figures match the ledger and PP-1043 Findings exactly; the correlation discrepancy is disclosed.
- ✅ One coherent unit of value with a well-chosen Out of scope list fencing off the decision rule.
- ✅ False-rejection check paired with an injected-regression check; "at least one judged class" guard.
- ✅ Narrow, reasoned Blocks edge; PP-1043 merge ordering and runner-hour budget explicit.
- ✅ Criteria name exact experiments and tools, reproducible from saved records.

### Recommended Changes

1. **Split the ACs by outcome and define the failure path's close** (addresses: failure-path findings, PP-1022 on failure)
   Add a "when no design qualifies" AC group; the follow-up takes over the PP-1022 edge.
2. **Make design selection an explicit first phase with a re-sizing checkpoint** (addresses: scope bundling, decision point)
3. **Define classifying measure, placing figure and agreement** (addresses: undefined terms)
4. **Specify fixtures fully in figure/lowest/highest terms** (addresses: design-dependent fixture, AC1–AC3 ambiguity)
5. **Rework the E1 criterion** (addresses: coverage, release-guard reliance): pre-lane tasks primary, coverage floor, release-guard recorded.
6. **Add a held-out re-judgement of `e1-release-guard-ubuntu-without-lane`** (addresses: in-sample, other verdicts)
7. **Capture PP-1068, PP-1065, retention, and the PP-1022 inverse edge** (addresses: dependency findings)
8. **Add ACs for uncovered requirements and tighten injection and budget checks** (addresses: minor testability/completeness findings)

## Per-Lens Results

### Clarity

**Summary**: Precise and evidence-led; gaps are new undefined terms, a design-dependent fixture, and the fallback's meaning for done.

**Findings**: major — AC2 fixture design-dependent; major — undefined terms; major — fallback vs done; minor — "A/A-like" vs release-guard; minor — AC pronouns and quantities; minor — evidence units; suggestion — inherited shorthand.

### Completeness

**Summary**: Structurally complete; gaps are the fallback's missing criteria and some documentation and contract duties without criteria.

**Findings**: major — fallback has no AC; minor — README duties; minor — record and calibration-file contracts; suggestion — design decision point.

### Dependency

**Summary**: Main couplings mapped; sibling items PP-1068 and PP-1065 missing, PP-1022 edge one-sided and undefined on failure.

**Findings**: major — PP-1068; minor — PP-1065; minor — PP-1022 inverse edge; minor — PP-1022 on failure; minor — other recorded verdicts; suggestion — log retention.

### Scope

**Summary**: One coherent purpose; risk is the open design search bundled with build-out, plus an uncovered failure ending and a macOS side analysis.

**Findings**: major — design search bundled; minor — failure ending; minor — macOS statement.

### Testability

**Summary**: Mostly concrete and checkable; weaknesses in the evidence criteria (coverage, release-guard, in-sample) and a design-dependent fixture.

**Findings**: major — coverage; major — release-guard reliance; major — fixture; major — in-sample; minor — failure path; minor — 10% injection; minor — probe budget sample; minor — uncovered requirements; suggestion — injection method.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-26

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Completeness/Clarity/Testability**: Failure path has no AC — Resolved (own AC group)
- 🟡 **Clarity/Testability**: Design-dependent "fails" fixture — Resolved (figure/lowest/highest given), though it sat on the strict-inequality boundary
- 🟡 **Clarity**: Undefined new terms — Resolved (Terms section)
- 🟡 **Testability**: E1 coverage — Resolved (80% floor)
- 🟡 **Testability**: Release-guard reliance — Partially resolved (job figure still contains release-guard)
- 🟡 **Testability**: In-sample evidence — Resolved (held-out without-lane), but held-out rule unverifiable
- 🟡 **Dependency**: PP-1068 — Resolved
- 🟡 **Scope**: Design search bundled — Resolved (first phase, re-sizing checkpoint)
- 🔵 Minor dependency, completeness and clarity findings — Resolved or mostly resolved

### New Issues Introduced

- 🟡 **Testability**: Detectability injection lands on release-guard, which already shows a possibly real +9.6% rise
- 🟡 **Testability/Clarity**: Job-figure clause cannot fail under the old calibration and contains release-guard
- 🟡 **Testability**: Held-out and A/A criteria vacuous if no class is judged
- 🟡 **Clarity**: Record- and probe-change paths contradict judging evidence on saved records
- 🟡 **Clarity**: Unclear what code ships when no candidate qualifies
- 🔵 **Clarity**: Two candidates indistinguishable under the placement rule; selection tie-break unstated; 17 s vs 20 s budget
- 🔵 **Testability**: "Any calibration records" unbounded; macOS derivation undefined
- 🔵 **Completeness**: First-phase duties lack ACs; PP-1022 edge removal on failure unstated
- 🔵 **Dependency**: Record change needs uncaptured new E1 runs; PP-1065 goldens clash; PP-1043 saved copies source
- 🔵 **Scope**: Probe-change outcome split rule; per-candidate report permanence

### Assessment

Needs another pass. Addressed in the item by: limiting candidates to
measures the record already supports (no probe or record change; those
go to the negative path's follow-up); making pre-lane tasks the only
pass/fail signal and injecting on `build:server:dev`; coverage floors on
the held-out and A/A judgements; marking the selection criteria and a
tie-break; moving fixture and report ACs under "When a candidate
qualifies"; a 0.03 s gap against a 0.02 s band; a commit-order held-out
check; defining the macOS derivation; edge removal on failure; and
PP-1065/PP-1068 promotion notes.

## Re-Review (Pass 3) — 2026-12-26

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: Injection on release-guard — Resolved (injected on `build:server:dev`)
- 🟡 **Testability/Clarity**: Job-figure clause — Resolved (pre-lane tasks only; job and release-guard recorded)
- 🟡 **Testability**: Held-out and A/A vacuity — Resolved (coverage floors)
- 🟡 **Clarity**: Record- and probe-change paths — Resolved (candidates limited to what the record holds)
- 🟡 **Clarity**: What ships on the negative path — Resolved (Requirement 5 and its AC group)
- 🔵 Pass-2 minor clarity, completeness, dependency and scope issues — Resolved

### New Issues Introduced

No critical or major findings. Minor ones, all addressed in the item
after this pass:

- 🔵 **Testability**: Smallest rejected rise could be set by other tasks — now "every judged class names `build:server:dev`"
- 🔵 **Testability**: Held-out verdict clause could not fail — now also no pre-lane task named
- 🔵 **Testability/Clarity**: Fixture left other placing figures and within-group layout open — specified
- 🔵 **Testability**: Disagree AC conditional unclear — made conditional on a multi-figure measure
- 🔵 **Testability**: Candidate results not reproducible — plan records values and a reproducing command
- 🔵 **Clarity**: Tie-break "E1 runs" ambiguous — names `e1-release-guard-ubuntu-2`
- 🔵 **Clarity/Testability**: macOS statement form and sources — third case and named slugs added
- 🔵 **Completeness**: Negative-path edge checked on one side — both sides checked
- 🔵 **Completeness**: Evidence durability — committed test or task over uncommitted run copies
- 🔵 **Dependency**: Readers of re-judged verdicts; in-flight PP-1043 judgements — ordering note added
- 🔵 **Scope**: Negative ending credible — pre-lane normalised figures added to Context
- 🔵 **Testability**: Old calibration shown failing on the same input — clause added

### Assessment

The work item is acceptable and ready for planning.
