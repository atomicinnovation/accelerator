---
type: "work-item-review"
id: "PP-1022-redesign-or-remove-release-guard-review-2"
title: "Work Item Review: Redesign or remove release-guard"
date: "2026-12-25T13:45:26+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1014"
target: "work-item:PP-1022"
relates_to: ["work-item-review:PP-1022-redesign-or-remove-release-guard-review-1"]
work_item_id: "PP-1022"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 2
review_pass: 2
tags: ["build-system", "ci", "release-guard", "gate-change"]
last_updated: "2026-12-25T13:50:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Redesign or remove release-guard

**Verdict:** REVISE

The re-scoped item is thorough. It defines its terms, names who decides
what, maps its couplings and gives the guarded properties falsifiable
fixture tests. Five lenses converge on two structural problems. First,
candidate (d) adds runner time, which conflicts with the new runner-cost
acceptance rule. Second, the definitions the item borrows from PP-1043
(Time-box, complete arms, Findings) cannot be found in the referenced
document. Testability also flags that the runner-cost question assumes
the re-run has an arm without the lane, and that the post-merge
pull-request comparison has no regression threshold. Review 1 ended at
COMMENT on the pre-#335 scope; this review judges the re-scoped item
fresh.

### Cross-Cutting Themes

- **(d) against the runner-cost measure** (flagged by: scope, clarity)
  — (d) adds runner time by the item's own account, yet acceptance
  requires runner cost to fall, and the user's "worth its runner time"
  decision has no route to acceptance.
- **PP-1043's definitions do not resolve** (flagged by: completeness,
  dependency, clarity, testability) — the fallback trigger, the
  complete-arm definition and E1's Findings point at a PP-1043 that, in
  this workspace, is a draft skeleton.
- **The ubuntu half's value** (flagged by: scope, clarity) — the
  Summary justifies only macOS, while ubuntu runner cost is judged as a
  primary figure.

### Findings

#### Major

- 🟡 **Scope + Clarity**: Candidate (d) and the "job of its own"
  decision contradict the runner-cost acceptance rule
  **Location**: Requirements
  (d) adds runner time, but a candidate is accepted only if its runner
  cost falls below the baseline minimum.
- 🟡 **Completeness + Dependency + Clarity + Testability**: References
  into PP-1043 (Findings, Time-box, complete arms) do not resolve
  **Location**: Context, Requirements (Fallback), Dependencies
  The referenced PP-1043 has no Findings, Time-box or definition of a
  complete arm, so the gate on the design choice cannot be checked.
- 🟡 **Testability**: The runner-cost question assumes the re-run has
  an arm without the lane
  **Location**: Requirements (1)
  Nothing says the re-run drops release-guard from `test-integration`
  in any arm.
- 🟡 **Testability**: No pass/fail threshold for regression in the
  post-merge pull-request comparison
  **Location**: Acceptance Criteria
  Only the merge-to-prerelease comparison has an explicit regression
  rule.
- 🟡 **Scope**: One story bundles an unbounded design decision, an
  implementation and a long post-merge verification
  **Location**: Summary
  The delivered unit cannot be sized until the design note exists.

#### Minor

- 🔵 **Scope**: The shared seam crate's placement is left to the design
  note; it is an independent multi-crate refactor.
- 🔵 **Scope**: The primary measure counts only PR runs, while (e)
  shifts macOS minutes to `main` and nightly.
- 🔵 **Scope + Clarity**: The Summary justifies only macOS, but ubuntu
  is judged as a primary figure.
- 🔵 **Completeness + Testability**: There is no definition of done, and
  no threshold, for a "no change" outcome.
- 🔵 **Dependency**: No item is named for a macOS calibration (PP-1068
  is the visible candidate).
- 🔵 **Dependency**: No conditional blocker if
  `speed-calibration-ubuntu-2` no longer classifies post-#335 runs.
- 🔵 **Clarity**: The Fallback's two five-working-day clocks can be
  read two ways.
- 🔵 **Clarity**: The fidelity criterion's failure cases can be read as
  one fixture or three.
- 🔵 **Clarity**: "Critical path" is defined differently here and in the
  epic.
- 🔵 **Clarity**: "Integration-job duration" covers added jobs too, and
  "guardrail" collides with the epic's term.
- 🔵 **Clarity**: The regression clause does not say it compares
  medians.
- 🔵 **Testability**: Runner cost in seconds may not track billed
  minutes when a job is added.
- 🔵 **Testability**: Property 4's commit half relies on an existing
  check whose failure is not shown.
- 🔵 **Testability**: "Explained by a change outside this item" has no
  evidence rule.

#### Suggestions

- 🔵 **Completeness**: Open Questions omit the scope-placement
  decisions (seam crate, calibration change, harness change carrier).
- 🔵 **Scope**: The post-merge comparison keeps the story open past
  delivery.
- 🔵 **Clarity**: "E1's re-run result must answer" puts the obligation
  on another item.
- 🔵 **Dependency**: PP-1045 missing from relates_to. Dismissed on
  inspection: `work-item:PP-1045` is already in relates_to.

### Strengths

- ✅ The four guarded properties are numbered, and each has a negative
  fixture test, so the safety criteria can be falsified.
- ✅ The fidelity check has both fail and pass cases.
- ✅ Ordering is mechanically checkable through commit timestamps and
  dated approvals.
- ✅ Dependencies are thorough: conditional blockers are tied to the
  designs that trigger them, Blocks match the consumers' frontmatter,
  and preconditions outside the tracker are named.
- ✅ The split rule gives growing scope a defined exit, and exclusions
  ((a), (c), E1's diagnostics) are explicit.
- ✅ The re-scope is told consistently across the Summary, Context and
  Drafting Notes.

### Recommended Changes

1. **Reconcile (d) with runner cost** (addresses: (d) contradiction)
   Keep (d) as a candidate, but under the same runner-cost rule. The
   user's decision about a job of its own becomes only whether its
   extra concurrent macOS job is worth it.
2. **Make the E1 gate self-contained** (addresses: PP-1043 references,
   fallback clocks, "must answer")
   Define a complete arm and both fallback clocks inline. State where
   E1's Findings and iterations are recorded, and put the re-run's scope
   on PP-1043 as a dependency condition.
3. **Name the without-lane evidence** (addresses: runner-cost arm)
   Require a re-run arm without the lane, or a stated derivation.
4. **Give the post-merge comparison PP-1063's rule** (addresses:
   post-merge threshold, regression median)
5. **Run the split rule immediately after the design note, and make
   the seam crate always a sibling** (addresses: bundling, seam crate)
6. **Tidy the minors** in the Summary (ubuntu), Requirements 4 and 5
   ((e)'s net minutes, the billed-minutes proxy, the critical-path
   definition, naming), the Acceptance Criteria (no change, the numbered
   fidelity list, explanation evidence, the property 4 commit test) and
   Dependencies (PP-1068, the ubuntu calibration).

## Per-Lens Results

### Clarity

**Summary**: Terms are well defined and actors are explicit. The main
problem is that (d) contradicts the runner-cost acceptance rule. There
are also unresolved PP-1043 references, dense fallback and fidelity
sentences, and drifting terms.

**Findings**: one major ((d) against runner cost), one major (PP-1043
references), and minors on the fallback clocks, the fidelity list, the
critical-path definition, ubuntu in the Summary, "integration-job
duration" naming and the regression statistic, plus a suggestion on
"E1's re-run result must answer".

### Completeness

**Summary**: The item is structurally complete. The gap is in its
references: PP-1043 and the ledger lack the E1 content cited.

**Findings**: one major (referenced E1 sources), a minor on no
definition of done for "no change", and a suggestion on Open Questions.

### Dependency

**Summary**: The couplings are mapped thoroughly. The main gap is that
the blocker PP-1043 does not record the re-run, Time-box or
completeness.

**Findings**: one major (PP-1043), minors on PP-1068 and on an ubuntu
recalibration, and a suggestion on PP-1045 (dismissed).

### Scope

**Summary**: The item has a single purpose. (d) conflicts with it, and
the delivered unit is undecided until the design note exists.

**Findings**: two majors ((d), bundling), minors on the seam crate,
(e)'s main and nightly minutes, and ubuntu's value, and a suggestion on
the post-merge tail.

### Testability

**Summary**: The item is highly verifiable. Its weak spots are the
external PP-1043 definitions, the assumed without-lane arm and the
post-merge threshold.

**Findings**: three majors (the PP-1043 definitions, the without-lane
arm, the post-merge threshold), and minors on billed minutes, the
no-change threshold, property 4's commit check and the "explained by"
evidence.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-25

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Scope + Clarity**: (d) against the runner-cost rule — Resolved
- 🟡 **Completeness + Dependency + Clarity + Testability**: PP-1043
  references do not resolve — Resolved
- 🟡 **Testability**: Without-lane arm assumed — Resolved
- 🟡 **Testability**: No post-merge regression threshold — Resolved
- 🟡 **Scope**: Bundled decision, implementation and verification —
  Resolved
- 🔵 **Scope**: Seam crate placement — Resolved
- 🔵 **Scope**: (e) moves minutes to `main` and nightly — Resolved
- 🔵 **Scope + Clarity**: ubuntu's value in the Summary — Partially
  resolved, then fixed after the pass
- 🔵 **Completeness + Testability**: No definition of done or threshold
  for "no change" — Resolved
- 🔵 **Dependency**: PP-1068 and the ubuntu recalibration — Resolved
- 🔵 **Clarity**: Fallback clocks, fidelity list, critical-path
  definition, figure naming, regression statistic — Resolved
- 🔵 **Testability**: Billed minutes, property 4's commit check,
  explanation evidence — Resolved
- 🔵 **Completeness**: Open Questions omissions — Resolved

### New Issues Introduced

These were all minor or suggestions, and all were fixed after the pass:

- 🔵 **Dependency**: The ubuntu recalibration's ordering conflicted with
  the timing of the design note and the split rule. It is now checked
  while the baseline is gathered and blocks the design note.
- 🔵 **Testability**: No evidence was required that a fallback trigger
  fired. The design note now names the trigger and its dates.
- 🔵 **Testability**: The pause clock had no start. It now starts once
  every blocker but PP-1043 is done.
- 🔵 **Clarity**: Property 1 still mentioned LTO. It now refers to
  whatever the release profile applies.
- 🔵 **Clarity**: "Whichever design" contradicted the no-change
  exception. The exception now appears in the Summary.
- 🔵 **Clarity**: The design note's location for a no-change outcome
  was undefined. It now goes in a ledger iteration of its own.

### Assessment

No critical or major findings remain. Every finding from pass 1 is
resolved, and the minors that pass 2 raised were fixed in the work item.
The item is acceptable for its blockers (E1's re-run and PP-1063) to
gate it.
