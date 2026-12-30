---
type: "work-item"
id: "PP-1136"
external_id: "PP-1136"
aliases: ["draft-44k2vh"]
title: "Review Pages Show Raw Markdown, Hide Labels and Miss Findings"
date: "2026-12-30T22:46:08+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "medium"
tags: ["explore-pr"]
last_updated: "2026-12-30T23:02:36+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1136: Review Pages Show Raw Markdown, Hide Labels and Miss Findings

**Kind**: Bug
**Status**: Ready
**Priority**: Medium
**Author**: Toby Clemson

## Summary

The pages that the local skill `explore-pr` builds for a pull request have
four faults. Markdown shows its raw signs, timeline labels are invisible, a
jump lands under the top bar, and most findings of an earlier review are
missing. They were found on the pages for PRs #378 and #383 and mislead the
reviewer who relies on the page.

## Context

`explore-pr` lives in `.claude/skills/explore-pr`. It is a tool of this
repository, not part of the plugin. The next page, for PR #391, is to be built
with the corrected tool.

`review-pr` caps its inline comments at ten and moves the rest to the
summary's "Additional Findings" list. The page's parser knows neither that
list nor the summary's "General Findings". In ten of this repository's saved
reviews it reads no inline comment either, because the severity is written in
a form that it does not know.

## Requirements

To reproduce, build any page whose content has a list or italics in its prose,
a `timeline` figure with marks, and a Design article with several sections.
Give it findings parsed from a review that has "Additional Findings".

| Part | Actual | Expected |
|---|---|---|
| Prose | `- item` and `*word*` appear as typed | A list and italics |
| Timeline | Marks and their labels are not displayed | Both are visible |
| `#design/design-<section>` | The section starts at the top of the window, behind the 57 px top bar | It starts just below the top bar |
| `scripts/parse_review.py` | Only the inline comments and per-lens lists are read | The summary's two lists are read as well, and every inline comment |

The causes are two name clashes and two gaps:

- The page's own function `marked` hides the Markdown library's global of the
  same name.
- The page's CSS class `mark`, for the verdict marks, also matches the marks
  of the timeline notation, and hides a mark without a verdict.
- The rule that keeps an item clear of the top bar names some kinds of item
  and leaves out sections, figures, terms and tests.
- The review parser has no reader for the two lists of the summary, and one
  strict pattern for the severity of an inline comment.

## Acceptance Criteria

- [x] Given prose with a list and italics, when the page is opened, then both
      are drawn as such and no raw sign shows.
- [x] Given a timeline with labelled marks, when the page is opened, then
      every mark and label is visible.
- [x] Given an address that names a Design section, a figure, a domain term
      or a test, when it is opened, then the item starts at most 24 px
      below the top bar, or below the filters where the view has them, unless
      the page is too short to scroll that far.
- [x] Given a review with inline comments and the summary's lists "General
      Findings" and "Additional Findings", when it is parsed, then each entry
      becomes a finding with its whole text, its severity, the lenses it names
      and, where it has one, its place.
- [x] Given each saved review in `meta/reviews/prs/`, when it is parsed, then
      it gives one inline finding for each heading with a path under "Inline
      Comments", and one listed finding for each entry of the two lists that
      starts with a severity sign (🔴, 🟡 or 🔵). Entries without a sign, such as
      "None", are not findings.
- [x] A test fails if any name declared by the page hides a library or a model
      that it loads, or if any class of the page also styles a drawn notation.

## Open Questions

None.

## Dependencies

- Blocked by: none
- Blocks: the page for PR #391

## Assumptions

- Findings that a review repeats in its per-lens lists stay in the result. The
  existing marking of duplicates handles them where wording or place agree.

## Technical Notes

- The page is `assets/page.html`. The library is `assets/vendor/marked.min.js`.
- The tests run with `uv run pytest .claude/skills/explore-pr/tests`. They do
  not start a browser, so the clashes are tested in the page's source and
  checked once by hand in Chrome, at 390 and 1240 px, with a jump to each
  kind of item.

## Drafting Notes

- The per-lens comment lists of older reviews come in many forms. Reading all
  of them is left out: the summary lists and inline comments hold what the
  review posted.
- No redesign of the page is meant.

## References

- `meta/reviews/prs/`: the saved reviews used as samples
- PRs #378 and #383: the pages on which the faults were found
