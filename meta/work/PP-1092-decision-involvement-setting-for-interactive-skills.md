---
type: "work-item"
id: "PP-1092"
external_id: "PP-1092"
aliases: ["draft-mxb7vb"]
title: "Decision-Involvement Setting for Interactive Skills"
date: "2026-12-28T18:09:17+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
relates_to: ["work-item:PP-757", "work-item:PP-1088", "work-item:PP-1089", "work-item:PP-1090", "work-item:PP-1086"]
tags: []
last_updated: "2026-12-28T18:09:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1092: Decision-Involvement Setting for Interactive Skills

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Add one configuration value (overridable by argument) that every interactive
skill reads, mapping the user's chosen involvement level to which decisions
the skill takes itself and which it escalates, replacing ad hoc "decide
automatically" instructions in coordinator briefs.

## Context

Coordinators currently steer each delegated skill with free-text instructions
such as "decide automatically", which every skill interprets differently and
which leave no consistent record of what was decided. A single, named setting
gives every skill the same vocabulary.

## Requirements

- Define a small set of named involvement levels and, for each, the classes of
  decision a skill takes itself and the classes it escalates.
- Expose the level as a configuration value readable through
  `accelerator config`, and allow a per-invocation argument to override it.
- Every interactive skill under `skills/` that prompts for decisions reads the
  level and follows the mapping (including the stress-test, review, create and
  refine skills under `skills/work/` and `skills/planning/`).
- Decisions a skill takes itself are recorded where the skill already records
  decisions or assumptions.
- The default level preserves today's interactive behaviour.

## Acceptance Criteria

- [ ] Given the setting is absent, when any interactive skill runs, then it
      prompts exactly as it does today.
- [ ] Given the setting names the most autonomous level, when an interactive
      skill meets a decision in a class that level allows, then it decides
      without prompting and records the decision.
- [ ] Given a decision in a class the level escalates, when the skill meets it,
      then it escalates (prompting, or writing it out in delegated runs).
- [ ] Given both the configuration value and an argument, when the skill runs,
      then the argument wins.
- [ ] Given an unknown level value, when `accelerator config` validation or the
      skill reads it, then it fails with a message listing the valid levels.

## Open Questions

- How many levels, and what are they called?
- Which configuration section holds the key?
- Do the stress-test delegation policy (PP-1088) and the review escalation
  classes (PP-1089) become expressions of this setting, or stay separate
  inputs? Settle this, and how PP-1090 detects a delegated run, before any of
  the four is planned, so they share one vocabulary.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- "Interactive skill" means any skill that today uses `AskUserQuestion` or
  conversational prompts to take a decision.

## Technical Notes

- Configuration is read through `accelerator config <section> <key>`; PP-757
  (`accelerator config validate`) would be the natural home for validating the
  value.

## Drafting Notes

- Kept the level names and mapping open, since the source names the idea but
  not the levels.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 4)
- Related: PP-757
