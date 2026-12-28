---
type: "work-item"
id: "PP-1091"
external_id: "PP-1091"
aliases: ["draft-kmxmmd"]
title: "Per-Phase implement-plan Runs With Automatic Manual Checks"
date: "2026-12-28T18:09:17+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
tags: []
last_updated: "2026-12-28T18:09:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1091: Per-Phase implement-plan Runs With Automatic Manual Checks

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Let `implement-plan` run a single named phase, run the plan's manual checks
for that phase itself where they can be automated, and report the checks that
remain manual in its result block.

## Context

`skills/planning/implement-plan/SKILL.md` takes only a plan path
(`argument-hint: "[path to plan file]"`) and works through phases in order,
pausing for the user to confirm manual verification. A coordinator wants each
phase in its own fresh subagent and cannot answer the manual-verification
pause.

## Requirements

- Accept a phase selector alongside the plan path; when given, implement only
  that phase and stop.
- Refuse to run a phase whose earlier phases are not complete, naming them.
- For the phase's manual success criteria, run those that can be performed by
  the agent (for example a command, a browser check through the browser
  agents) and record the results.
- Report the manual checks it could not automate in the result block (see
  PP-1090), without pausing for the user.
- When a phase is selected, settle the commit granularity without asking (by
  argument, or by default one commit per phase), and report a mismatch between
  the plan and the code in the result block rather than asking how to
  proceed.
- Without a phase selector, behaviour is unchanged.

## Acceptance Criteria

- [ ] Given a plan with three phases and phase 2 selected, when the skill runs,
      then only phase 2's changes are made and phases 1 and 3 are untouched.
- [ ] Given phase 2 selected while phase 1 is incomplete, when the skill runs,
      then it stops without changes and names phase 1.
- [ ] Given a manual check that is a runnable command, when the phase finishes,
      then the skill has run it and records pass or fail.
- [ ] Given a manual check that needs a human, when the phase finishes, then it
      is listed as remaining in the result block and the run does not wait.
- [ ] Given a phase selected and no commit-granularity argument, when the
      skill runs, then it makes no `AskUserQuestion` call about how to commit.
- [ ] Given no phase selector, when the skill runs, then it behaves as today.

## Open Questions

- How are phases selected: by number, by heading, or both?
- How does the skill decide a manual check "can be automated", and does it
  record that judgement?

## Dependencies

- Blocked by: PP-1090 (for where remaining
  checks are reported)
- Blocks: none

## Assumptions

- Phase completion is read from the plan's existing checkboxes.

## Technical Notes

- `skills/planning/validate-plan/SKILL.md` already separates automated and
  manual criteria; its assessment of manual criteria may be reusable.

## Drafting Notes

- Added the refusal for incomplete earlier phases, which the source does not
  state, to keep per-phase runs safe.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 7)
