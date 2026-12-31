---
type: "pr-review"
id: "394-review-1"
title: "Record two deferred template follow-ups and close the read-only token item"
date: "2026-12-30T15:56:40+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:394"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["documentation", "correctness"]
review_number: 1
pr_number: 394
tags: ["work-management"]
last_updated: "2026-12-30T15:56:40+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #394 - Record two deferred template follow-ups and close the read-only token item

**Verdict:** COMMENT

The records are true and complete enough to merge. PP-1119's last criterion is met by the run it cites. Both new items say plainly that they are deferred drafts, and name the right files. There are two minor findings, both about references a later reader cannot follow yet. Neither needs to hold the merge.

### Strengths

- ✅ PP-1119's evidence holds. In attempt 1 of run 52770717043, on `51a301ba`, all six jobs succeeded. Each log lists only `Contents: read` and `Metadata: read`, and a search for a 401, a 403 or "Resource not accessible by integration" finds nothing. The smoke check passed on both systems. The frontmatter, the body label, the criterion and the plan agree.
- ✅ The two bare-ID commands in PP-1130 do what it says. With CLI 1.24.0-pre.139, both `--append blocks=7` and `--set parent=7` exit 0 and write the bare ID. The frontmatter check then refuses `blocks` with the quoted message.
- ✅ Every file the two items name exists, and the places they describe in the affected skills, lens and output format read as described.
- ✅ `last-sync.json` differs from `main` in three entries only: PP-1119 updated, PP-1130 and PP-1131 added.

### General Findings

- 🔵 **Documentation**: The description says that PP-1115's plan "lists the places it leaves out". The plan pushed in #391 (`730c8b1d`) has no such list yet. See the first inline comment.

The pull request's own checks were cancelled on purpose, so this review does not rely on them. The local test results in the description were not repeated.

## Inline Comments

### `meta/work/PP-1130-refine-work-items-without-an-acceptance-criteria-section.md:178` — The PP-1115 table cited here is not published yet
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

This cites the table under "The rule for done" in PP-1115's plan. The plan now pushed in #391 (`730c8b1d`) has no such section. It still describes commands that need a section named `## Acceptance Criteria`, not "any section that has check boxes". The same reference is on line 134 of PP-1131, and both Context sections rest on it.

**Impact**: Until the newer plan is pushed, a reader who follows the reference finds a plan that contradicts these items.

**Suggestion**: Push the newer PP-1115 plan to #391. No change is needed here if that happens. Naming #391 beside PP-1115 in both items would also help while its file is not on `main`.

---

### `meta/work/PP-1130-refine-work-items-without-an-acceptance-criteria-section.md:112-113` — The companion item is not named
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

"A companion follow-up of PP-1115" is PP-1131, but the item never gives its ID. PP-1131 does name PP-1130.

**Impact**: Someone who starts from this item has to search for the other half of the work.

**Suggestion**: Write "PP-1131 covers them", when the item is next edited.

---

## Per-Lens Results

### Documentation

**Summary**: Both new items are clear to a reader without this session's history, and state that they are deferred drafts. Two references need a little help.

**Comments**: the two inline comments above.

**General Findings**: the description's sentence about PP-1115's plan depends on the same unpushed text.

### Correctness

**Summary**: The run, the job IDs, the permissions, the statuses, the sync record and the reproduced fault all check out.

**Comments**: none.

**General Findings**: none.
