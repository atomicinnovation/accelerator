---
type: "work-item-review"
id: "draft-awnxed-make-the-runner-speed-probe-separate-multi-core-speed-review-1"
title: "Work Item Review: Make the runner-speed probe separate multi-core speed differences of a few percent"
date: "2026-12-26T19:12:59+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:draft-awnxed"
work_item_id: "draft-awnxed"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: ["build-system", "ci", "measurement"]
last_updated: "2026-12-26T19:22:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Make the runner-speed probe separate multi-core speed differences of a few percent

**Verdict:** REVISE

The item is well evidenced, with exact figures traced to the ledger entry,
a firm out-of-scope list and an explicit negative path. Its definition of
done is not yet single: the criteria assume speed classes while the
requirements allow designs without them, the "few percent" outcome is
recorded but never required, and "qualifies" and "the budget" are
undefined. Several couplings (PP-1068's checksum invariant, macOS probe
check, external runner and budget dependencies) are missing from
Dependencies.

### Cross-Cutting Themes

- **Criteria assume speed classes, requirements allow designs without
  them** (flagged by: clarity, scope, testability) — pairing or
  interleaving could never meet the class-based criteria.
- **"Qualifies" and "the budget" undefined** (flagged by: clarity,
  completeness, scope, testability) — the fork between implementing and
  deciding cannot be taken consistently.
- **Vocabulary defined only elsewhere** (flagged by: clarity,
  completeness) — terms come from draft-g3rqsw and PP-1063 without a
  pointer.
- **macOS effects of a probe change** (flagged by: scope, dependency,
  testability) — the step budget and probe check on macOS are not
  covered.

### Findings

#### Critical

None.

#### Major

- 🟡 **Scope**: Solution space spans everything from a record tweak to
  replacing the speed-class design
  **Location**: Requirements
  Designs beyond speed classes reach well beyond the probe and
  calibration modules and cannot be sized as one story.
- 🟡 **Scope / Clarity / Testability**: Title, Summary, Requirements and
  criteria describe different scopes; criteria assume speed classes
  **Location**: Acceptance Criteria
  A non-class design cannot meet the class-based criteria.
- 🟡 **Testability**: The "few percent" outcome is recorded but never
  required
  **Location**: Acceptance Criteria
  The calibration in force already rejects at +10%, so the rise criterion
  passes with no improvement.
- 🟡 **Testability**: The A/A criterion names no input
  **Location**: Acceptance Criteria
  The same check went unevaluated in the previous search.
- 🟡 **Testability**: The "no qualifying change" path has no defined test
  **Location**: Acceptance Criteria
  Any written argument would close the item.
- 🟡 **Clarity / Completeness**: "Qualifies" and "within the budget" have
  no single meaning; no run budget stated
  **Location**: Requirements
  The implement-or-decide fork depends on them.
- 🟡 **Clarity**: Domain vocabulary defined only in draft-g3rqsw and
  PP-1063, with no pointer
  **Location**: Context
  A reader cannot tell what the criteria require.
- 🟡 **Dependency**: Conflict with PP-1068's workload and checksum
  invariant has no ordering
  **Location**: Dependencies
  Whichever lands second may need rework.
- 🟡 **Dependency**: Probe change's effect on macOS strata and the macOS
  probe check is uncaptured
  **Location**: Requirements
  A probe change could pass on ubuntu and break macOS.
- 🟡 **Dependency**: External GitHub Actions dependencies absent from
  Dependencies
  **Location**: Dependencies
  Retention, hosted runners and the Actions budget appear only in Context
  or not at all.

#### Minor

- 🔵 **Completeness**: Success path does not say what artefacts it leaves
  behind
  **Location**: Requirements
- 🔵 **Scope**: The evaluation phase has no time-box or run budget
  **Location**: Requirements
- 🔵 **Scope**: Effects of a probe change on macOS strata are not scoped
  **Location**: Technical Notes
- 🔵 **Testability**: No criterion limits speed variation within a judged
  class
  **Location**: Acceptance Criteria
- 🔵 **Testability / Clarity**: The 2.5% criterion is unclear with several
  placing figures or fast classes; referents ambiguous
  **Location**: Acceptance Criteria
- 🔵 **Testability**: The probe-step check covers fewer runners than the
  budget
  **Location**: Acceptance Criteria
- 🔵 **Testability**: Unclear whether direction costs are estimated or
  measured
  **Location**: Acceptance Criteria
- 🔵 **Clarity**: "Noise" used in conflicting senses; "the decision path"
  unnamed
  **Location**: Assumptions
- 🔵 **Clarity**: "Against the same evidence" reads as circular
  **Location**: Requirements
- 🔵 **Dependency**: Hand-off couplings to draft-g3rqsw, PP-1014 and the
  ledger not recorded
  **Location**: Dependencies
- 🔵 **Dependency**: Reliance on PP-1043's E1 and on draft-g3rqsw's
  unmerged script uncaptured
  **Location**: Dependencies

#### Suggestions

- 🔵 **Scope**: Kind "story" fits poorly with an investigation-led item
  **Location**: Frontmatter: kind
- 🔵 **Clarity**: "Multi-core" versus "all-core"
  **Location**: Summary
- 🔵 **Clarity**: "Without-lane experiment, accepted in both classes"
  unexplained
  **Location**: Context
- 🔵 **Dependency**: Other PP-1014 comparisons carrying the exposure not
  named
  **Location**: Dependencies

### Strengths

- ✅ Claims are backed by exact figures and named sources from the ledger
  entry, so the reasoning can be checked.
- ✅ Out of scope names the fixed rules and the neighbouring item that
  owns Intel macOS sizing.
- ✅ The PP-1022 decision is recorded with its date and reason.
- ✅ It reuses draft-g3rqsw's selection criteria, so the two searches are
  judged alike.
- ✅ The negative path gives the item a definite end, and the evidence
  deadline is concrete.

### Recommended Changes

1. **Keep the outcome a speed-class calibration** (addresses: solution
   space, different scopes, class-based criteria) — move pairing and
   interleaving out of scope.
2. **Define the budget and "qualifies"** (addresses: budget, negative
   path, time-box) — a time-box, a run budget, and qualifying as meeting
   the success-path criteria; the negative path cites failed criteria
   with evidence.
3. **Tighten the criteria** (addresses: few percent, A/A input, class
   width, 2.5% referent, step check, costs) — a 5% smallest-rise bar, a
   named A/A input that must be evaluated, the E1 arms in different
   classes, every band against each class median, macOS in the step
   check, costs marked computed or estimated.
4. **Add Terms and fix wording** (addresses: vocabulary, noise, circular
   evidence, multi-core, without-lane).
5. **Complete Dependencies** (addresses: PP-1068, macOS, external, PP-1043,
   ordering, consumers) and the success path's artefacts.

## Per-Lens Results

### Clarity

**Summary**: Precise and number-heavy, but leans on vocabulary defined
elsewhere, has ambiguous referents in several criteria, and its criteria
assume speed classes while Requirement 1 allows designs without them.

**Findings**: major — vocabulary without pointer (Context); major —
criteria assume speed classes (Acceptance Criteria); major — "qualifies"
and "within the budget" (Requirements); minor — ambiguous referents
(Acceptance Criteria); minor — "noise" senses and "the decision path"
(Assumptions); minor — circular "same evidence" (Requirements);
suggestion — multi-core versus all-core (Summary); suggestion —
without-lane sentence (Context).

### Completeness

**Summary**: Every section present and substantive; gaps are the unstated
run budget, definitions living only in the source draft, and the success
path's artefacts.

**Findings**: major — run budget referenced but never stated
(Requirements); minor — terms only in the source draft (Context); minor —
success-path artefacts unstated (Requirements).

### Dependency

**Summary**: The PP-1022 decision is explicit; missing are PP-1068's
ordering, macOS effects, external dependencies, hand-off couplings and
PP-1043.

**Findings**: major — PP-1068 ordering (Dependencies); major — macOS
probe check (Requirements); major — external GitHub Actions dependencies
(Dependencies); minor — hand-off couplings (Dependencies); minor — PP-1043
and draft-g3rqsw's script (Dependencies); suggestion — other consumers
(Dependencies).

### Scope

**Summary**: One purpose with a clear boundary, but a very wide solution
space and criteria that assume speed classes.

**Findings**: major — solution space (Requirements); major — different
scopes (Acceptance Criteria); minor — no time-box or run budget
(Requirements); minor — macOS effects (Technical Notes); suggestion —
kind story (Frontmatter: kind).

### Testability

**Summary**: Most criteria are testable and reuse S1–S4; gaps are the
unrequired precision outcome, class-only criteria, an unnamed A/A input
and an untestable negative path.

**Findings**: major — few percent never required; major — class-only
criteria; major — A/A input unnamed; major — negative path untestable;
minor — class width; minor — 2.5% referent; minor — step check coverage;
minor — costs estimated or measured (all Acceptance Criteria).

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-26

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Scope**: Solution space spans a record tweak to replacing the
  speed-class design — Resolved
- 🟡 **Scope / Clarity / Testability**: Criteria assume speed classes —
  Resolved
- 🟡 **Testability**: "Few percent" outcome never required — Resolved
- 🟡 **Testability**: A/A criterion names no input — Resolved
- 🟡 **Testability**: Negative path has no defined test — Resolved
- 🟡 **Clarity / Completeness**: "Qualifies" and the budget undefined —
  Resolved
- 🟡 **Clarity**: Vocabulary without pointer — Partially resolved
- 🟡 **Dependency**: PP-1068 ordering — Resolved
- 🟡 **Dependency**: macOS probe check — Resolved
- 🟡 **Dependency**: External dependencies — Resolved
- 🔵 **Completeness**: Success-path artefacts — Resolved
- 🔵 **Scope**: Time-box and run budget — Resolved
- 🔵 **Testability**: Class width unbounded — Partially resolved
- 🔵 **Testability / Clarity**: 2.5% referent — Partially resolved
- 🔵 **Testability**: Step check coverage; costs estimated or measured —
  Resolved
- 🔵 **Clarity**: Noise senses; circular evidence; multi-core; without-lane
  — Resolved
- 🔵 **Dependency**: Hand-off couplings; PP-1043 and script — Resolved

### New Issues Introduced

- 🟡 **Clarity**: The Assumption sends the item to Requirement 4 before the
  directions that shrink repeat spread are evaluated
- 🟡 **Clarity / Testability**: The runner-separation clause of the E1
  criterion can pass vacuously on a re-run, and class span is unbounded
- 🔵 **Clarity / Testability**: "Judged class" used for a calibration in
  the 2.5% criterion
- 🔵 **Clarity**: Qualifying criteria unmarked; "least cost" undefined;
  positional reference to "the fourth criterion"
- 🔵 **Clarity**: PP-1063 has no path; "holds" not listed
- 🔵 **Testability**: Re-run trigger covers a changed probe but not a
  changed record
- 🔵 **Testability**: The 7% comparison has no rule
- 🔵 **Testability**: Negative path does not pin repository state or run
  budget use
- 🔵 **Dependency**: PP-1065 ordering one-way; running experiments; on-
  landing updates
- 🔵 **Scope**: No retry margin in the run budget; title narrower than the
  scope
- 🔵 **Completeness**: Duplicated H1

### Assessment

Three major findings remain, so the item needs one more revision: the
assumption's trigger for the negative path, and a re-run-independent
separation bar.

## Re-Review (Pass 3) — 2026-12-26

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: Assumption sends the item to Requirement 4 too early —
  Resolved
- 🟡 **Clarity / Testability**: Runner-separation clause vacuous on a
  re-run; class span unbounded — Resolved (a 5% class-span bar)
- 🔵 **Clarity / Testability**: "Judged class" for a calibration —
  Resolved
- 🔵 **Clarity**: Qualifying criteria unmarked; "least cost"; positional
  reference — Resolved
- 🔵 **Clarity**: PP-1063 path; "holds" — Resolved
- 🔵 **Testability**: Re-run trigger; 7% comparison rule; negative-path
  state — Resolved
- 🔵 **Dependency**: PP-1065 both ways; running experiments; on-landing
  updates — Resolved
- 🔵 **Scope**: Retry margin — Resolved; title narrower than scope —
  Still present (kept, with a drafting note)
- 🔵 **Completeness**: Duplicated H1 — Resolved

### New Issues Introduced

- 🔵 **Clarity**: The first evaluation's comparison is already settled by
  the item's own numbers — addressed after the pass (0.0519 s against
  0.0526 s stated, the Assumption and Open Question repointed)
- 🔵 **Clarity**: "Qualifies" at the choose step relies on post-
  implementation criteria — addressed after the pass (predicted, with a
  fallback to the next cheapest direction)
- 🔵 **Clarity**: The 2.5% band bar is implied by the 5% span bar —
  noted in Drafting Notes
- 🔵 **Dependency**: No downstream update on the negative path — addressed
  after the pass (on closing, on either path)
- 🔵 **Dependency**: Soft precondition beside "Blocked by: none" —
  addressed after the pass
- 🔵 **Scope**: No room for cold repetitions — addressed after the pass
  (re-pushed outside the budget)
- 🔵 **Testability**: On-landing updates have no criterion — addressed
  after the pass (added to the recalibration criterion)

### Assessment

No critical or major findings remain; the item is acceptable for
planning. The minor findings were addressed in the item after this pass.
