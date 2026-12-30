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
- Without the argument, behaviour is unchanged.

## Acceptance Criteria

- [ ] Given `/explore-pr <n> --depth quick`, when the skill runs, then it asks
      no depth question, spawns no subagent (no design, reading or
      tests-and-records pass), and `explore.json` records `"depth": "quick"`.
- [ ] Given `/explore-pr <n> --depth deep`, when the skill runs, then it asks
      no depth question, spawns a design pass and three to five reading
      passes, each followed by a tests-and-records pass, and `explore.json`
      records `"depth": "deep"`.
- [ ] Given a `--depth` whose value is missing or is not exactly `quick`,
      `standard` or `deep`, when the skill starts, then it stops before any
      `gh` command, workspace or subagent, with a message that names the
      rejected value and lists the three valid ones.

## Open Questions

- Should goal, views and delivery get arguments in the same change, so a
  coordinator can run the skill fully without prompts?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- "The review deck skill" in the source is `explore-pr`.

## Technical Notes

**Size**: S — edits to the prose of two skill documents (`explore-pr` and `land-pr`), new evals and static document tests; no script changes

- `explore-pr` is a repo-local skill under `.claude/skills/explore-pr/`, not a
  shipped plugin skill under `skills/`.
- `SKILL.md` is at its line limit: `tests/test_documents.py:44` and `:356`
  assert at most 363 lines, and it has 363. New wording has to replace old
  wording or go into a file under `reference/`.
- Where depth acts in `SKILL.md`: the question and its table (`:161-169`),
  the views question (`:175`), the commit export (`:200-202`), chapters
  (`:209-210`), passes (`:219-221`, `:228-237`) and custom views
  (`:251-252`). Step 4 records it in `explore.json` (`:182-183`).
- `scripts/build.py:2846-2862` already reports an unknown `depth` in
  `explore.json`, but only at build time, after the reading is done.
- The static checks of `SKILL.md` are in `tests/test_documents.py`; the
  behavioural cases are in `evals/evals.json`, where case 4 already takes
  "just a quick page" as the quick depth.
- Nearest precedent for the form: `--crawler code|runtime|hybrid` in
  `skills/design/inventory-design/SKILL.md:9`. `research-topic` has a
  `--depth N` too, but it takes a number.

## Drafting Notes

- Added the other three questions as an open question rather than a
  requirement, since the source asks only for depth.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 6)
