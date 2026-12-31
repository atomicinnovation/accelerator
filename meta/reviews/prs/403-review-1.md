---
type: "pr-review"
id: "403-review-1"
title: "[PP-1136] Fix raw Markdown, hidden labels and missed findings in explore-pr pages"
date: "2026-12-31T00:26:46+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:403"
reviewer: "Toby Clemson"
verdict: "REQUEST_CHANGES"
lenses: ["correctness", "test-coverage"]
review_number: 1
pr_number: 403
tags: ["explore-pr"]
last_updated: "2026-12-31T00:26:46+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #403 - [PP-1136] Fix raw Markdown, hidden labels and missed findings in explore-pr pages

**Verdict:** REQUEST_CHANGES

Not yet safe to merge, for one small reason. The parser reads none of the ten inline comments of #397's review, which joins the same stack. The change's own test over the saved reviews then fails. A change to one pattern fixes both. The page fixes are right and complete.

Reviewed at `481051c2` against `58f8539c`, before a pull request existed.

The three inline findings are fixed in the commit "Read colon headings, bracketed lenses and pointers in explore-pr reviews", each with tests. The general suggestion needs no change, because the work item accepts it.

### Strengths

- ✅ **The renamed function and class are changed everywhere.** No call of the old page function and no `.mark` of a verdict is left in the assets, scripts, reference, examples, evals or tests. The remaining `marked` names are the library and local variables. The remaining `.mark` classes belong to the timeline and to the example simulator's ruler, and both are visible again in Chrome.
- ✅ **The scroll margins are right.** In Chrome, with a 57 px top bar and 50 px of filters, a section and a figure above the filters get 73 px. Items after the filters get 123 px at any depth. Risks, which stand in a section of their own without filters, rightly get the smaller margin.
- ✅ **Every signed entry and every inline heading of the 103 saved reviews is read, and nothing is made up.** Nine reviews that gave no finding before now give all of theirs.
- ✅ **The clash tests are general.** They compare all names and classes, not only the two that clashed.

### General Findings

- 🔵 **Correctness** (suggestion): In older reviews with per-lens lists, some findings appear twice, because the summary and the lens list word them differently and the marking of duplicates misses them. #168 and #170 have the most. The work item accepts this, and reviews since #345 have no such lists.

### Not Covered

- No full page was built and `smoke.js` was not run. The styles were checked in Chrome on a small page that holds the real style sheets.
- The page for #391 was not opened.

## Inline Comments

### `.claude/skills/explore-pr/scripts/parse_review.py:27` — An inline heading with a colon is skipped, and the whole comment with it
**Severity**: major | **Confidence**: high | **Lens**: correctness, test-coverage

`INLINE_HEADING` accepts a dash after the path, or nothing. The review of #397 writes a colon: a path in backquotes, then `: ` and the title. All ten of its inline comments are skipped without a message, and the parser reports 5 findings instead of 15.

**Impact**: A page for #397 would show none of its inline findings. `test_every_finding_the_saved_reviews_posted_is_read` counts ten headings and none read, so it fails as soon as both branches are in one stack. No CI lane runs these tests, so nobody would be told.

**Suggestion**: Let the pattern take a colon as well: `(?:(?:\s+[—-]|:)\s+(.*))?$`. Tried on the 103 saved reviews and eight newer ones: #397 then gives all ten, and no other review changes. Add the form to the cases of `test_an_inline_comment_is_read_however_its_severity_is_written`.

---

### `.claude/skills/explore-pr/scripts/parse_review.py:48` — Lenses and severity that stand after a bold title are not read
**Severity**: minor | **Confidence**: high | **Lens**: correctness

The reviews of #380 (both) and #382 write an entry as a bold title, then `(usability; minor)` or `(Architecture)`, then the text. `CLOSING_LENSES` looks only at the end of the entry and knows no semicolon. These 45 entries get no lens. In #382, eight suggestions are shown as minor, because only the blue sign is left to go by.

**Impact**: The page shows a wrong severity and cannot filter these findings by lens. The criterion "its severity, the lenses it names" is ticked but does not hold for them.

**Suggestion**: Also read a bracket directly after a leading bold title, and split names at `;` too. Extend the test over the saved reviews: no entry that names a known lens in brackets may end up without one.

---

### `.claude/skills/explore-pr/scripts/parse_review.py:204` — A summary entry that only points at an inline comment becomes a second finding
**Severity**: minor | **Confidence**: high | **Lens**: correctness

The one general finding of #388 repeats its one inline comment and ends with "See the inline comment." The parser gives two major findings, R1-01 and R1-02, and does not mark the second as a duplicate. The per-lens lists already have `POINTS_AT_INLINE` for this; `summary_findings` does not use it.

**Impact**: The reader checks and answers the same major finding twice. It is the only case in the reviews since #345.

**Suggestion**: When a summary entry ends with such a pointer and an inline comment shares its lens, merge it as the lens lists do. Leave entries that point at a named file and say more, as in #316, on their own. Add a case from #388.

---

## Per-Lens Results

### Correctness

**Summary**: The page fixes are complete. The parser reads far more than before, but skips one heading form in use, loses some lenses and severities, and doubles one finding.

### Test Coverage

**Summary**: The 1,145 tests of the skill pass. The test over the saved reviews is a good guard, but it counts entries only and does not check lenses or severity, and it fails once #397's review is beside it.

---
*Review generated by /accelerator:review-pr*
