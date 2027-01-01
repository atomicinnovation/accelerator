---
type: "work-item-review"
id: "PP-1150-build-the-visualiser-server-once-per-target-in-the-release-review-1"
title: "Work Item Review: Build the visualiser server once per target in the release jobs"
date: "2027-01-01T18:21:27+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1150"
work_item_id: "PP-1150"
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["clarity", "dependency", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2027-01-01T18:21:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Build the visualiser server once per target in the release jobs

**Verdict:** REVISE, with three major findings. All are answered in the item.

The problem, its evidence and the risk of changed features are clear. The gaps
were in acceptance: a decision of the user that no criterion asked for, two
requirements without a full criterion, and a choice between options without a
limit.

### Findings

#### Major

- 🟡 **Testability**: No criterion asks that the user hears the result first
  **Location**: Acceptance Criteria
  *Answer:* a criterion now asks for it, before the merge.
- 🟡 **Testability**: Requirements 3 and 5 are only partly covered
  **Location**: Acceptance Criteria
  *Answer:* criteria now cover the order of the frontend build, the embedded
  files, and the published digests against the manifest and the attestation.
- 🟡 **Clarity**: "About the same time" does not decide between the options
  **Location**: Requirements
  *Answer:* the limit is now four fifths of the fastest option's saving.

#### Minor

- 🔵 **Testability**: Running behaviour is checked on one computer only
  **Location**: Acceptance Criteria
  *Answer:* the item says that the unit comparison is enough for the others.
- 🔵 **Testability**: "Every read request" has no defined set
  **Location**: Acceptance Criteria
  *Answer:* the criterion names the set and asks for the number.
- 🔵 **Dependency**: PP-1026 would change the same build selection again
  **Location**: Dependencies
  *Answer:* the item says that PP-1026 must compare the features again.

### Strengths

- ✅ The item says why this is not a pure deletion.
- ✅ The stand-in for cargo and the unit comparison cover all four targets.
- ✅ The time of the first prerelease is a fact to record, not a limit.
