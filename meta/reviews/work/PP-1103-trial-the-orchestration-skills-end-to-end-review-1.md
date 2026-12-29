---
type: "work-item-review"
id: "PP-1103-trial-the-orchestration-skills-end-to-end-review-1"
title: "Work Item Review: Trial the Orchestration Skills End to End"
date: "2026-12-29T20:00:00+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1103"
work_item_id: "PP-1103"
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 18
tags: []
last_updated: "2026-12-29T20:59:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Trial the Orchestration Skills End to End

**Verdict:** REVISE

The item was extended to check the four rules of the first round of user
feedback (PP-1109). The first pass found the acceptance criteria
could pass vacuously (no merge required, conditional criteria with no
trigger, self-certifying evidence), and that the tracker, GitHub and the
gating hook's installation were unrecorded couplings.

### Cross-Cutting Themes

- **Vacuous criteria** (flagged by: testability, completeness, scope) —
  the trial could close without a merge, a compaction, a hand-over or an
  item created in the run.
- **Evidence provenance** (flagged by: testability, clarity) — VCS history
  cannot show whether a write was made by a skill or by hand.
- **External couplings** (flagged by: dependency) — Linear, GitHub and
  the gating hook's installation were not captured.

### Findings

#### Major

- 🟡 **Testability**: AC1 lets the trial pass with no merge through land-pr
- 🟡 **Testability**: Conditional criteria pass when their trigger never happens
- 🟡 **Testability**: AC4's evidence cannot tell a skill edit from a hand edit
- 🟡 **Testability**: No criterion checks the unprompted run PP-1098 exists for
- 🟡 **Clarity**: Two criteria define a completed item differently
- 🟡 **Dependency**: Tracker integration needed for the sync check not captured

### Strengths

- ✅ Each criterion named the artefact it is checked against.
- ✅ The four feedback rules each had their own criterion.

### Recommended Changes

1. Make the merge, compaction, hand-over and created item explicit.
2. Name provenance evidence (transcripts) for the work-item-skills rule.
3. Record Linear, GitHub and the hook's installation as dependencies.

## Per-Lens Results

Pass 1: clarity 1 major, completeness 0, dependency 1, scope 0,
testability 4.

## Re-Review (Passes 2 to 18) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues
- 🟡 Each pass's majors — Resolved in the following pass

### New Issues Introduced
- 🟡 **Testability / Clarity**: each pass resolved its majors by adding
  evidence procedure (tables of writes and decisions, invocation spans,
  prompt classification, dry checks, time anchors), and the next pass found
  new majors in the added procedure. The item grew to about 460 lines.

### Assessment
The procedure is design work for the trial's plan, not scope for the work
item. The item was rewritten to state outcomes and to require a reviewed
plan that fixes the evidence procedures; review 2 assesses that version.
