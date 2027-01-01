---
type: "work-item-review"
id: "PP-1148-publish-a-release-s-files-faster-without-weakening-its-review-1"
title: "Work Item Review: Publish a release's files faster without weakening its checks"
date: "2027-01-01T16:14:27+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1148"
work_item_id: "PP-1148"
reviewer: "Toby Clemson"
verdict: "REVISE"
lenses: ["clarity", "dependency", "scope", "testability"]
review_number: 1
review_pass: 1
tags: []
last_updated: "2027-01-01T16:14:27+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Publish a release's files faster without weakening its checks

**Verdict:** REVISE, with four major findings. All are answered in the item.

The item is coherent and well bounded, and its figures agree. The main risk was
in acceptance: the criteria could pass with checks that still run one at a time,
or with some of today's checks dropped.

### Findings

#### Major

- 🟡 **Testability**: No criterion fails if the checks still run one after another
  **Location**: Acceptance Criteria
  *Answer:* a criterion now asks that six run at once and never more.
- 🟡 **Testability**: The guarantees that must stay are only partly covered
  **Location**: Acceptance Criteria
  *Answer:* criteria now name the 65 checks, the order for both kinds of release,
  and that no call deletes anything.
- 🟡 **Clarity**: It is unclear what resumes an interrupted draft
  **Location**: Requirements
  *Answer:* a person who runs the upload step again. A re-run of the job does not.
- 🟡 **Dependency**: GitHub's hourly limit on creating content is not considered
  **Location**: Assumptions
  *Answer:* GitHub's page confirms 500 an hour. The item now says what then
  happens.

#### Minor

- 🔵 **Dependency**: PP-1019 will still ask for the parallel upload
  **Location**: Dependencies
  *Answer:* this task leaves PP-1019 as it is. The user decides.
- 🔵 **Testability**: The growing wait between tries is not verified
  **Location**: Acceptance Criteria
  *Answer:* the requirement gives the waits and the criterion checks them.

### Strengths

- ✅ The figures of today name their run and cause.
- ✅ The guarantees that must stay are listed, with the order of publishing.
- ✅ The fourth measure and PP-1019's publishing for each pin are left out.
- ✅ Each way for an upload to fail has its own scenario.
