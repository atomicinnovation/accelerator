---
type: "work-item"
id: "PP-1087"
external_id: "PP-1087"
aliases: ["draft-87wpm5"]
title: "Non-Interactive Depth Choice for explore-pr"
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
# PP-1087: Non-Interactive Depth Choice for explore-pr

**Kind**: Story
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Let `explore-pr` take its depth (quick, standard or deep) as an argument, so a
coordinator can pick it from the PR's size and risk and build the review page
without a prompt.

## Context

`.claude/skills/explore-pr/SKILL.md` asks one `AskUserQuestion` call covering
goal, depth, interactive views and delivery, recommending a depth from its
reconnaissance. It already says to "skip any question the arguments answer",
but its `argument-hint` is only `[PR number or URL] [optional focus]`, so
there is no defined way to pass the depth.

## Requirements

- Add a depth argument accepting `quick`, `standard` or `deep`, and document it
  in the skill's `argument-hint`.
- When the depth is given, the skill does not ask the depth question and uses
  the given depth throughout (passes, views, chapters).
- When every question is answered by arguments, the skill makes no prompt.
- Without the argument, behaviour is unchanged.

## Acceptance Criteria

- [ ] Given `explore-pr <n> --depth quick`, when the skill runs, then no depth
      question is asked and no subagents are spawned for reading passes.
- [ ] Given `--depth deep`, when the skill runs, then it runs the deep plan of
      passes and views described in its depth table.
- [ ] Given an invalid depth value, when the skill starts, then it stops with a
      message listing the valid depths.
- [ ] Given depth plus arguments for goal, views and delivery, when the skill
      runs, then it makes no `AskUserQuestion` call.

## Open Questions

- Should goal, views and delivery get arguments in the same change, so a
  coordinator can run the skill fully without prompts?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- "The review deck skill" in the source is `explore-pr`.

## Technical Notes

- `explore-pr` is a repo-local skill under `.claude/skills/explore-pr/`, not a
  shipped plugin skill under `skills/`.

## Drafting Notes

- Added the other three questions as an open question rather than a
  requirement, since the source asks only for depth.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 6)
