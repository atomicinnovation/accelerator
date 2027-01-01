---
type: "work-item-review"
id: "draft-k5xfvy-make-the-slowest-unit-tests-of-the-tasks-faster-review-1"
title: "Work Item Review: Make the slowest unit tests of the tasks faster"
date: "2027-01-01T11:40:12+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1144"
work_item_id: "PP-1144"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "scope", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2027-01-01T11:40:12+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Make the slowest unit tests of the tasks faster

**Verdict:** COMMENT

The cost is measured per file, each requirement names one repeated piece of
work, and most criteria are shown by a test or a run. This was a brief review
through three lenses.

### Findings

#### Major

- 🟡 **Scope**: The first draft asked for the filter examples of `test_mise.py`
  to be collected together, which a trial showed to be no faster and partly
  broken
  **Location**: Requirements
  *Resolved: the file is out of scope, and the notes give the trial's result.*

#### Minor

- 🔵 **Testability**: The limits of the last criterion are estimates, not
  results of a hosted run
  **Location**: Acceptance Criteria
  *Accepted: the notes say so, and the criterion stays open until the merge.*
- 🔵 **Clarity**: "Generated workflow" could mean every possible design
  **Location**: Acceptance Criteria
  *Resolved: the criterion names one workflow for each job that an experiment
  can repeat.*
