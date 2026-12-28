---
type: "work-item"
id: "PP-1094"
external_id: "PP-1094"
aliases: ["draft-rvr5dv"]
title: "update-body Posts the Description's Frontmatter Into the PR Body"
date: "2026-12-28T18:09:17+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "bug"
priority: "medium"
relates_to: ["work-item:PP-885", "work-item:PP-727", "work-item:PP-93"]
tags: []
last_updated: "2026-12-28T18:09:17+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1094: update-body Posts the Description's Frontmatter Into the PR Body

**Kind**: Bug
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`accelerator collaboration pr update-body` publishes the body file it is given
as is, apart from unwrapping soft line breaks, so a description document passed
with its YAML frontmatter lands in the PR body. The command must post only the
body, with no hard wrapping.

## Context

`describe-pr` saves `{prs directory}/{number}-description.md` with unified
frontmatter. Stripping that frontmatter is left to the model: Step 9 of
`skills/github/describe-pr/SKILL.md` tells it to copy everything after the
closing `---` into `{tmp directory}/pr-body-{number}.md` before calling
`update-body`. When a caller (a coordinator, `.claude/skills/raise-pr`, or a
delegated run) passes the description file directly, or the copy step goes
wrong, the frontmatter is published.

Confirmed in the CLI code:

- `cli/collaboration-cli/src/main.rs` (`run_update_body`) reads the
  `--body-file` with `std::fs::read_to_string` and passes the whole string to
  `update_pull_request_body`.
- `cli/collaboration/src/update_body.rs` (`update_pull_request_body`) calls
  `forge.prepare_for_publishing(body)` and PATCHes the result.
- `cli/github/src/pull_request_body_publishing.rs` implements
  `prepare_for_publishing` as `markdown::github::unwrap_soft_line_breaks` only.
- `cli/markdown/src/github.rs` parses with `pulldown-cmark` without the YAML
  metadata-block option, so frontmatter is read as Markdown: the opening `---`
  is a thematic break, the YAML lines are a paragraph whose line breaks are
  unwrapped into one line, and the closing `---` turns that line into a setext
  heading. The PR shows the whole frontmatter as one large heading.

No code path removes frontmatter.

## Requirements

Reproduction:

1. Write a description file that starts with a `---` … `---` YAML frontmatter
   block followed by a Markdown body.
2. Run `accelerator collaboration pr update-body <n> --body-file <file>`.

Expected: the PR body is the Markdown body only, with soft line breaks
unwrapped.

Actual: the PR body begins with a horizontal rule followed by the frontmatter
fields joined into one line and rendered as a heading.

The fix must:

- strip a leading YAML frontmatter block from the body before publishing;
- leave `---` lines later in the body (horizontal rules) untouched;
- keep unwrapping soft line breaks, so the posted body has no hard wrapping;
- leave a body with no frontmatter unchanged apart from unwrapping.

## Acceptance Criteria

- [ ] Given a body file that opens with a YAML frontmatter block, when
      `update-body` runs, then the published body starts at the first line
      after the closing `---` and contains none of the frontmatter keys.
- [ ] Given a body file with no frontmatter but a `---` horizontal rule in the
      body, when `update-body` runs, then the horizontal rule is kept.
- [ ] Given a frontmatter-bearing body file wrapped at 80 columns, when
      `update-body` runs, then the published body contains no soft line breaks
      inside paragraphs.
- [ ] Given the CLI strips frontmatter, when `skills/github/describe-pr` Step 9
      is read, then it no longer instructs the model to strip frontmatter by
      hand and passes the description file directly.

## Open Questions

- Should the stripping live in the `collaboration` domain (as part of preparing
  a description) or in the GitHub publishing adapter?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The frontmatter reaches the PR because the description file is passed as the
  body file; no GitHub-side behaviour is involved (confirmed from code only,
  nothing posted to GitHub).

## Technical Notes

- The end-to-end tests in `cli/collaboration-cli/tests/end_to_end.rs`
  (`update_body_succeeds`) and `cli/github/tests/pull_request_body_publishing.rs`
  are the natural places for the failing tests.
- Unwrapping was added by PP-885; this item keeps that behaviour.

## Drafting Notes

- Treated "no hard wrapping" as a regression guarantee, since PP-885 already
  unwraps soft line breaks; the observed hard-wrapped heading comes from the
  frontmatter being parsed as Markdown.
- Extracted from source documents without interactive enrichment.
  Acceptance criteria, dependencies, and kind may need refinement before
  promoting from `draft` to `ready`.

## References

- Source: `~/.local/share/accelerator/coordinator/skill-design/core-skill-improvements.md` (item 5)
- Code: `cli/collaboration-cli/src/main.rs`, `cli/collaboration/src/update_body.rs`, `cli/github/src/pull_request_body_publishing.rs`, `cli/markdown/src/github.rs`
- Related: PP-885, PP-727, PP-93
