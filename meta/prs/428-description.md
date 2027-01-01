---
type: "pr-description"
id: "428"
title: "Hide the closed boxes of a hosted review page"
date: "2027-01-01T18:17:14+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/428"
pr_number: 428
tags: ["explore-pr", "skills", "smoke-check"]
revision: "f228f7d2"
repository: "accelerator"
last_updated: "2027-01-01T18:17:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Hide the closed boxes of a hosted review page

## Summary

A review page built with `build.py --hosted` showed three empty boxes over its
content: the tooltip, the undo message and the keyboard help, all closed. Only
the standalone file had the document head that hides them. Both builds now
share that head, and the smoke check looks at the hosted page too.

## What the hosted page lacked

Measured on the fixture deck, served over http from 127.0.0.1 with no charset
in its headers:

| | Before | After |
|---|---|---|
| Closed boxes on show | 3 | none |
| Gap round the page | 8px | none |
| Rendering mode | quirks | standards |
| Text read as | windows-1252, so arrows and dots were garbled | UTF-8 |
| Layout width on a 390px phone | 980px | 390px |
| Page language | not declared | `en-GB` |

The shared head also brings the safe-area padding, the light colour scheme and
the limit on image width.

## Changes

- **`build.py`**: one function, `complete_document`, wraps the page for both
  builds. The rules stay in one place, and a workspace with its own copy of
  `page.html` gets them on its next build.
- **`smoke.js`**: takes `--hosted DIR`, serves that folder on 127.0.0.1 and
  visits every view at 1280 and 390 pixels. It fails when an element marked
  `hidden` is displayed, and on each fault in the table except the language.
  The server answers only for the five files the build writes.
- **`SKILL.md`**: step 9 builds the hosted layout and gives it to the smoke
  check; step 10 publishes what step 9 built.
- **Tests**: `smoke-options.test.js` was not run by pytest. It is now, beside
  the new hosted suite.

## Testing

- [x] The skill's tests: 1,163 passed
- [x] `mise run check` exits 0
- [x] The smoke check fails on a hosted deck built before the fix, naming the
  three boxes, and passes on one built after it
- [x] Looked at the hosted page in headless Chrome at 1280 and 390 pixels,
  before and after
- [ ] Not seen on claude.ai: no artifact was published or changed

## Notes for Reviewers

- Without `--hosted`, the smoke check reports the hosted layout as skipped and
  can still pass. Step 9 always gives it.
- Decks already published keep the fault until they are built and published
  again.
