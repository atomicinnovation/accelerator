---
type: "pr-description"
id: "403"
title: "[PP-1136] Fix hidden Markdown, labels, jumps and findings in explore-pr"
date: "2026-12-31T14:52:00+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1136"
parent: "work-item:PP-1136"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/403"
pr_number: 403
tags: ["explore-pr"]
revision: "a05c2550bbb337ed5738a927469de6c51a005281"
repository: "accelerator"
last_updated: "2026-12-31T14:52:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1136] Fix hidden Markdown, labels, jumps and findings in explore-pr

## Summary

The review pages that the local skill `explore-pr` builds had four faults.
Markdown showed its raw signs, timeline labels were invisible, a jump put its
target behind the top bar, and most findings of an earlier review were
missing. All four are fixed. The skill is a tool of this repository, so
nothing changes in the plugin.

**This pull request merges as part of one stack of seven.** From the bottom up
it is #401, #397, #398, #399, #400, #403 (this one), #404. They merge together
through #404. #397 and #398 must never merge alone.

## Changes

| Fault | Cause | Fix |
| --- | --- | --- |
| Lists and italics show raw signs | A function of the page called `marked` hid the Markdown library's global of that name | The function is now `wrapTextNode` |
| Timeline marks and labels are hidden | The CSS class `mark` of the verdict marks also matched the timeline's marks, and hides a mark without a verdict | The class is now `verdict-mark` |
| A jump hides its target's heading | Sections, figures, terms and tests had no scroll margin, so they landed 57 px too high | Every item gets the margin. The filter strip's height is added only where the strip stays above the item |
| Findings of an earlier review are missing | `parse_review.py` did not read the summary's "General Findings" and "Additional Findings", nor an inline comment whose severity was written in another way | It reads both lists and each way of writing the severity that the saved reviews use |

- A finding without a line is now recorded at its file, not at `path:null`.
- The review of this change found three more gaps in the parser, which are
  fixed too. An inline comment headed `path: title` was skipped, as all ten of
  #397's review were. Lenses and a severity in brackets inside an entry were
  not read. An entry that only points at an inline comment became a second
  finding.
- `smoke.js`, `prose-references.js` and their tests use the new class name.
- `meta/` and the Linear sync record: the work item, its review and this
  description.

## Context

- Work item:
  `meta/work/PP-1136-review-pages-show-raw-markdown-hide-labels-and-miss-findings.md`
- The two reviews of #391 now give 32 and 20 findings. Before, each gave 10.
- In nine saved reviews no inline comment was read before.

## Testing

- [x] The skill's tests pass: 1,160. Each fault has a test that failed before
      its fix. One checks that no name of the page hides a library or model,
      and one that no class of the page styles what a notation draws
- [x] Every saved review in `meta/reviews/prs/` is parsed in a test, and its
      headings and listed entries are counted on their own
- [x] A page of made-up data, opened in Chrome at 390 and 1240 px: lists,
      italics, a labelled timeline and all five findings of a sample review
      show, and each kind of item lands 16 px below what covers the page
- [x] The fixture page of the tests, built with the final code, passes
      `smoke.js` in headless Chrome
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0. They ran
      at the top of the stack, not at this pull request alone

## Notes for Reviewers

- The skill's tests start no browser, so the clashes are tested in the page's
  source.
- An older review can now show a finding twice, once from the summary and once
  from a lens's own list. The existing marking of duplicates joins them only
  where place or wording agree.
- A page rebuilt from the same review can number its findings anew, because
  more are read. Verdicts already given on such a page belong to the old
  numbers.
- The lens lists of older reviews come in many more forms. Those that were not
  read before are still not read.
