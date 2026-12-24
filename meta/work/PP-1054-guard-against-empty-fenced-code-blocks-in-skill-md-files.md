---
type: "work-item"
id: "PP-1054"
external_id: "PP-1054"
aliases: ["draft-k0yat0"]
title: "Guard Against Empty Fenced Code Blocks in SKILL.md Files"
date: "2026-12-22T01:40:49+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
relates_to: ["work-item:PP-1053"]
tags: ["docs", "lint", "skills"]
last_updated: "2026-12-22T01:40:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1054: Guard Against Empty Fenced Code Blocks in SKILL.md Files

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

An empty fenced code block in a `SKILL.md` file now crashes `docs:build`
with an Expressive Code stack trace rather than a message naming the file
and line. A named check should reject empty fences before the site build
runs, so the failure says what is wrong and where.

## Context

PP-1053 moved the docs site to parse5 8 (`hast-util-raw` 9.2.x). Under it,
an empty fence reaches `rehype-expressive-code` as a `code` element with no
children, and its unguarded `code.children[0].type` read throws "Cannot read
properties of undefined (reading 'type')". PP-1053 removed the only two
empty fences (in `skills/github/respond-to-pr/SKILL.md`) and deliberately
added no guard (its plan's decision D5), leaving one as a follow-up.

Reference pages are generated from every `SKILL.md` by `docs:generate`
through `sanitise_body` in `tasks/shared/skill_pages.py`, which already
tracks CommonMark fences line by line.

## Requirements

- A check, run by `mise run check` (or by `docs:generate`, which
  `docs:build` runs), fails when any `SKILL.md` contains a fenced code block
  whose body is empty or whitespace only.
- The failure names the file and the line of the opening fence.
- Fence detection follows CommonMark: up to three spaces of indent, a run of
  three or more backticks or tildes, closed by a run of the same character
  at least as long with nothing but whitespace after it.

## Acceptance Criteria

- [ ] Given a `SKILL.md` with an empty backtick fence, when the check runs,
  then it fails and prints the file path and the opening fence's line.
- [ ] Given a `SKILL.md` with a whitespace-only tilde fence, when the check
  runs, then it fails the same way.
- [ ] Given a fence whose body is non-empty, or a shorter inner fence inside
  a longer outer one, when the check runs, then it passes.
- [ ] Given the repository as it stands, when `mise run check` runs, then
  the check passes.

## Open Questions

- Should the guard be a lint (failing `check`) or a `sanitise_body` rule
  (failing `docs:generate`)? A lint fails earlier and covers `SKILL.md`
  files whether or not the docs are built.

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- Only `SKILL.md` files need the guard; other Markdown rendered by the docs
  site is hand-written under `docs-site/` and already fails the build
  visibly.

## Technical Notes

- The crash site is `rehype-expressive-code`'s `dist/index.js`, reached
  because `starlight-image-zoom` runs `rehype-raw` before Expressive Code.
- PP-1053's scratch `find_empty_fences.py` implemented the same CommonMark
  rule and found exactly the two respond-to-pr fences on `main`.

## Drafting Notes

- Drafted non-interactively as a follow-up captured during PP-1053's
  implementation; kind `task` and priority `low` because the build already
  fails loudly, only unhelpfully.

## References

- Source: `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
  (decision D5)
- Related: PP-1053
