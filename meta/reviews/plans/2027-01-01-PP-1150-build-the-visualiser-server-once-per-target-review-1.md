---
type: "plan-review"
id: "2027-01-01-PP-1150-build-the-visualiser-server-once-per-target-review-1"
title: "Plan Review: Build the Visualiser Server Once per Target"
date: "2027-01-01T18:43:22+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2027-01-01-PP-1150-build-the-visualiser-server-once-per-target"
target: "plan:2027-01-01-PP-1150-build-the-visualiser-server-once-per-target"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "safety", "test-coverage"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2027-01-01T18:43:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Build the Visualiser Server Once per Target

**Verdict:** COMMENT. Two major findings, both corrected in the plan.

A short review by the plan's author, who checked each figure against the lists of
build units.

### Findings

#### Major

- 🟡 **Correctness**: The count of changed libraries was wrong
  **Location**: What changes in the shipped server
  The first draft said 25 libraries. One of them is a second version of
  `rand_core`, which the old server lacks.
  *Answer:* 24 libraries gain features, seven are new, and the plan names both.
- 🟡 **Safety**: The static-link check is new for the server
  **Location**: Desired End State
  A Linux server that is not static would now stop a release, and no pull request
  lane would show it first.
  *Answer:* the evidence for the pull request includes that check on a Linux server
  from the workspace build.

#### Minor

- 🔵 **Test Coverage**: CI does not test the server with the shipped features
  **Location**: What We're NOT Doing
  *Answer:* the plan and `tasks/README.md` now say so. The tests run with those
  features once, for this change.
- 🔵 **Correctness**: "Not called" is a reading and not a proof
  **Location**: What changes in the shipped server
  *Answer:* the plan says so, and names the two proofs.

### Strengths

- ✅ The option that changes no features was found and measured, not dismissed.
- ✅ `--exclude` is shown to take features away from eleven other programs.
- ✅ The canary's command is built from the shipped one, which stays the same.
