---
type: "work-item"
id: "PP-1090"
external_id: "PP-1090"
aliases: ["draft-gsey76"]
title: "Short Result Block for Delegated Skill Runs"
date: "2026-12-28T18:09:16+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "story"
priority: "medium"
blocks: ["work-item:PP-1091"]
relates_to: ["work-item:PP-1092"]
tags: []
last_updated: "2026-12-28T18:09:16+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1090: Short Result Block for Delegated Skill Runs

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

When a coordinator delegates a workflow skill to a subagent, the skill should
end with a fixed, machine-readable result block of at most about ten lines and
keep its full output in files, so the coordinator carries only the block and
can run for days without context compaction.

## Context

A coordinator session drives many work items through the accelerator skills,
each step in a fresh subagent. Today every workflow skill ends with long prose
that the caller must carry in its context. Across hundreds of delegated steps
that prose is what fills the coordinator's context.

## Requirements

- Define one result-block format shared by every workflow skill, carrying at
  least: outcome, files written, PR and check status (where relevant), whether
  the user is needed, and the next step.
- The block is at most about ten lines and appears at the end of the skill's
  final message.
- Everything else the skill would have said is written to files under the
  configured `meta/` paths (or the tmp directory), and the block names them.
- Cover the workflow skills:
  - work items: `skills/work/create-work-item`, `skills/work/refine-work-item`,
    `skills/work/review-work-item`, `skills/work/stress-test-work-item`
  - research: `skills/research/research-codebase`,
    `skills/research/research-issue`, `skills/research/conduct-spike`
  - plans: `skills/planning/create-plan`, `skills/planning/review-plan`,
    `skills/planning/stress-test-plan`, `skills/planning/implement-plan`,
    `skills/planning/validate-plan`
  - PRs: `skills/github/describe-pr`, `skills/github/review-pr`,
    `skills/github/respond-to-pr`

## Acceptance Criteria

- [ ] Given the result-block format is documented in one shared place, when any
      listed skill is read, then it references that format rather than
      restating its own variant.
- [ ] Given any listed skill run as a delegated subagent, when it finishes,
      then its final message ends with a result block of at most ten lines
      containing the fields outcome, files, needs-user and next-step (plus PR
      and checks for the PR skills).
- [ ] Given a delegated run, when its result block names files, then every
      named file exists and holds the detail omitted from the final message.
- [ ] Given a skill run that needs the user, when it finishes, then the block's
      needs-user field is set and names what is needed.
- [ ] Given an interactive (non-delegated) run, when it finishes, then the
      user still receives the readable summary they receive today.

## Open Questions

- How does a skill know it is running delegated: an argument, a
  configuration value (see PP-1092's decision-involvement setting), or always
  emitting the block?
- Should the block be plain `key: value` lines or a fenced YAML/JSON block that
  a parser can extract reliably?

## Dependencies

- Blocked by: none
- Blocks: PP-1091 (per-phase implement-plan runs), which reports
  remaining manual checks in this block

## Assumptions

- "PR skills" means the plugin's `skills/github/*` skills; the repo-local
  `.claude/skills/raise-pr` and `.claude/skills/explore-pr` are out of scope
  here.

## Technical Notes

- A skill-invocation or conformance test could assert the block's presence and
  shape, alongside the existing skill-invocation guard.

## Drafting Notes

- Took the list of workflow skills from the source's "work item, research,
  plan, implement, validate, PR skills" and mapped it onto the directories
  under `skills/`; `research-topic` is left out because it already writes
  everything to files and has its own verbs.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 1)
