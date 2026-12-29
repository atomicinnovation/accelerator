---
type: "work-item"
id: "PP-1103"
external_id: "PP-1103"
aliases: ["draft-b5rn2k"]
title: "Trial the Orchestration Skills End to End"
date: "2026-12-29T13:48:43+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "medium"
tags: ["skills", "orchestration"]
last_updated: "2026-12-29T20:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1103: Trial the Orchestration Skills End to End

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Run the orchestration skills end to end on a small set of real work items,
once the skill-script gating hook (PP-1098) is installed, and record what
the trial shows. The skills landed as a first version without an end-to-end
run; this trial is the first time the coordinator, the step runner, the
landing and the progress report run together.

## Context

The five orchestration skills (`orchestrate-work`, `advance-work-item`,
`land-pr`, `report-progress`, `create-decision-journal`) are project skills
in `.claude/skills/`. Their scripts are unit tested by hand, but no run has
taken work items from the queue through to merged pull requests. Outside
auto mode, script calls in turns that did not invoke a skill prompt until
the gating hook is installed, so a trial before PP-1098 would measure the
prompts rather than the skills.

## Requirements

- With the gating hook installed, start a run with `/orchestrate-work`
  through the set-up interview, over two to four small work items, at least
  one of which reaches a merged pull request through `land-pr`.
- Let the run take at least one compaction, with the compaction hook
  installed in local settings, and one hand-over or resume.
- Record each defect or friction found as a work item, or fix it in the
  skills when the fix is small.
- Write a short trial report as a note: what ran, what failed, what
  prompted, and what changed.

## Acceptance Criteria

- [ ] Given PP-1098 is merged and its hook installed, when a run of two to
  four items is started with `/orchestrate-work`, then every item reaches a
  terminal state (merged, or handed back with a recorded reason).
- [ ] Given the run, when it is inspected, then its state file, step reports
  and decision journal exist, and `report-progress` renders the run.
- [ ] Given the run took a compaction, when the coordinating session
  resumes, then it continues the same run without the user re-invoking it.
- [ ] Given the trial ends, then a note records its findings, and every
  defect found is either fixed or recorded as a work item.
- [ ] Given the PP-1098 gate installed, in a normal interactive session in
  default permission mode (not auto mode), when an `explore-pr` script call
  (`python3 ${CLAUDE_SKILL_DIR}/scripts/…`) is made in a later turn than
  the one that invoked the skill, then it runs without a permission prompt.

## Open Questions

- Which work items make a fair first trial: small, independent, and low
  risk to land.

## Dependencies

- Blocked by: PP-1098 (skill-script gating hook) and PP-1102 (the
  orchestration skills as a first version).

## Assumptions

- The trial runs in a separate workspace, on `main` with both changes
  merged.

## Decision Log

- 2026-12-29: the user decided (PP-1098's D11, option C) that PP-1098's
  interactive check, that a later turn's `explore-pr` script call runs
  without a prompt in default permission mode with the gate installed,
  moves to this trial, so it is an acceptance criterion here. See the
  Decision Log of `meta/work/PP-1098-allow-skill-scripts-through-a-gating-pretooluse-hook-in-the.md`.

## References

- Related: PP-1098 (skill-script gating hook), PP-1102 (the skills as a
  first version)
