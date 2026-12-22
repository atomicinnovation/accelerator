---
type: "work-item"
id: "PP-1056"
external_id: "PP-1056"
aliases: ["draft-y45we8"]
title: "Disagreement Prompt in respond-to-pr Keeps Its AskUserQuestion Instruction Inside the Fence"
date: "2026-12-22T01:55:58+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "low"
relates_to: ["work-item:PP-1053"]
tags: ["skills", "docs"]
last_updated: "2026-12-22T01:55:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1056: Disagreement Prompt in respond-to-pr Keeps Its AskUserQuestion Instruction Inside the Fence

**Kind**: Bug
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

In `skills/github/respond-to-pr/SKILL.md`, Step 4b's Disagreement template
still holds its "Use the `AskUserQuestion` tool with three options:"
instruction and the three numbered options inside the fenced code block. The
other two templates in the step close their fence first and give the
instruction as prose, so the Disagreement case is the one where the agent may
show the instruction to the user instead of calling `AskUserQuestion`.

## Context

The 2026-06-27 edit that moved the `AskUserQuestion` instructions out of the
"correct feedback" and "question" templates missed the Disagreement template,
and left the two empty fences PP-1053 later removed. The review of PR #323
(PP-1053) raised it; PP-1053 deferred it because fixing it changes the
rendered reference page and that PR's built-site comparison against `main`.

## Requirements

- Steps to reproduce: open `skills/github/respond-to-pr/SKILL.md` at Step 4b
  and read the "For items where the feedback seems incorrect" template
  (around lines 321-338), or view its generated docs reference page.
- Actual: the `AskUserQuestion` sentence and its options **Push back**,
  **Implement anyway** and **Propose alternative** sit before the closing
  fence, so they render as part of the code block.
- Expected: the fence closes after the `**Draft response**` line, and the
  `AskUserQuestion` sentence and its three options follow as prose, matching
  the other two templates in Step 4b.
- The trailing blank line before the closing fence of the other two
  templates goes too.

## Acceptance Criteria

- [ ] Given `skills/github/respond-to-pr/SKILL.md`, when Step 4b is read,
  then each of its three templates closes its fence before its
  `AskUserQuestion` instruction, and no fence in the step holds the text
  `AskUserQuestion`.
- [ ] Given the three templates, when their fences are read, then none ends
  with a blank line before its closing fence.
- [ ] Given the change, when `mise run docs:build` runs, then it passes and
  the respond-to-pr reference page shows the Disagreement options as prose,
  not inside a code block.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- No other skill carries the same pattern; this item covers respond-to-pr
  only.

## Drafting Notes

- Drafted non-interactively from the PR #323 review; kind `bug` and priority
  `low` because the other two cases already behave correctly and the
  Disagreement case still offers the right options.

## References

- Source: `meta/reviews/prs/323-review-1.md`
- Related: PP-1053, PP-1054
