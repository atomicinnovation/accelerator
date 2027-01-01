---
type: "pr-description"
id: "424"
title: "[PP-1145] Clear 38 npm alerts and read the frontend's licences ourselves"
date: "2027-01-01T16:32:14+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1145"
parent: "work-item:PP-1145"
relates_to: ["work-item:PP-1061", "work-item:PP-1146", "work-item:PP-1147"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/424"
pr_number: 424
tags: ["dependencies", "security", "licences", "frontend", "docs"]
revision: "13a58cdc"
repository: "accelerator"
last_updated: "2027-01-01T16:32:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1145] Clear 38 npm alerts and read the frontend's licences ourselves

## Summary

38 of our 39 open Dependabot alerts sit in npm packages that we do not ship.
This clears all 38. The one left is `gix`, which we do ship; PP-1146 plans its
fix.

- **35 alerts** (`tar`, `glob`, `minimatch`) came through one development
  tool, `license-checker-rseidelsohn`, which read the frontend's licences for
  the third-party notices. A small reader in `tasks/` replaces it.
- **3 alerts** (`css-what`) are in the docs site, below `svgo`. The override
  we already have for that `svgo` now covers `css-what` too.

The notices file does not change by a byte.

## What changes for the notices

| A production package… | Old tool | Now |
|---|---|---|
| declares no licence | guessed from the README or the licence file | fails |
| has an unknown or unaccepted licence | written down as it is | fails |
| ships no licence text | README text, or a placeholder | fails |
| is required but not installed | left out in silence | fails |
| has several licence files | only the first | all of them, and its NOTICE |
| has a licence text that is not UTF-8 | garbled characters | fails |
| is private, but not linked from our own source | left out in silence | attributed |
| is installed twice in one version | one copy's dependencies followed | both followed |

A failure names every package at fault. Accepted today are exactly the
licences the frontend carries: 0BSD, BSD-3-Clause, ISC, MIT and Unlicense.

## Changes

- **`tasks/shared/npm_licences.py`**: follows the production dependencies
  through the installed tree, checks each licence as an SPDX expression and
  reads the licence files. It adds no dependency.
- **`tasks/notices.py`** and the frontend licence test use it.
- **Frontend lock**: 150 packages go. None is added and no other changes.
- **Docs lock**: one `css-what` 8.1.0 replaces 7.0.0 and the 8.1.0 copy below
  `css-select`. Nothing else changes.
- **Work items**: PP-1145 is this change. PP-1146 plans the `gix` update.
  PP-1147 proposes an npm audit of the frontend, which nothing audits today.
  PP-1061, which will remove the `svgo` override, now names both packages.

## Testing

- [x] The old tool and the new reader agree on licence, source, copyright and
      text for all 128 production packages
- [x] `mise run notices:update` leaves
      `licenses/accelerator-third-party-notices.txt` unchanged
- [x] Unit tests read small package trees: several licence files, SPDX
      expressions, missing and odd licence fields, scoped and nested
      duplicates, development and private packages
- [x] Every module in the built frontend is still covered by the notices
- [x] `svgo` still optimises an SVG with the new `css-what`
- [x] `mise run fix` changes nothing, and `mise run check`,
      `mise run docs:check` and the bare `mise run` exit 0

## Notes for Reviewers

- There is no exception list for a package without a licence or a text. Until
  one is needed, the choice is to accept the licence or replace the package.
- Some sources in the notices read `https://github.com/owner/repo.git#main`.
  The old tool wrote them so, and they stay to keep the file the same.
- `tslib` also ships a `CopyrightNotice.txt`. Neither the old tool nor the new
  reader includes it; its `LICENSE.txt` is included.
- `npm audit` reports one more high advisory in the frontend, `parse5` below
  the test dependency `jsdom`. Dependabot shows no alert for it. PP-1147 covers
  it.
