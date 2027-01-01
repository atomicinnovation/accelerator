---
type: "work-item"
id: "PP-1145"
external_id: "PP-1145"
aliases: ["draft-gm2ef7"]
title: "Clear the npm security alerts and generate the frontend notices ourselves"
date: "2027-01-01T16:04:30+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "in-progress"
kind: "task"
priority: "high"
relates_to: ["work-item:PP-733", "work-item:PP-1060", "work-item:PP-1061"]
tags: ["dependencies", "security", "licences", "frontend", "docs"]
last_updated: "2027-01-01T16:04:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1145: Clear the npm security alerts and generate the frontend notices ourselves

**Kind**: Task
**Status**: In progress
**Priority**: High
**Author**: Toby Clemson

## Summary

Clear the 38 open Dependabot alerts that come from npm packages none of our
users receive: 3 against `css-what` in the docs site, and 35 against `tar`,
`glob` and `minimatch` in the visualiser frontend. The 35 all come through
one development dependency, `license-checker-rseidelsohn`, which reads the
frontend's licence data for the third-party notices. Replace it with a small
reader of our own in `tasks/`.

## Context

`css-what` 7.0.0 reaches `docs-site/package-lock.json` through `astro` and
`svgo@4.1.0`. `docs-site/package.json` already overrides the `css-select` of
that `svgo`, so the same scoped override can move `css-what`.

`license-checker-rseidelsohn` and its own dependencies hold 150 of the 489
entries in the frontend lock. It runs only in
`notices:check`, `notices:update` and `test:unit:frontend-licenses`. We use
a small part of it, and that part has gaps: it names only the first licence
file of a package, guesses a licence from the README when none is declared,
writes "UNKNOWN" when it cannot guess, and accepts every licence.

## Requirements

- Extend the `svgo@4.1.0` override so its `css-what` is `^8.1.0`.
- Read the frontend's production packages, their licences and their licence
  texts from the installed tree with our own code, without a new dependency.
- Remove `license-checker-rseidelsohn` and everything only it needed.
- Fail, naming each package, when a production package declares no licence,
  declares one we have not accepted, ships no licence text, or is required
  but not installed.

## Acceptance Criteria

- [ ] Given the changed override, when the docs lock is compared with the
  one before, then only `css-what` moved: every copy is 8.1.0.
- [ ] Given the docs site, when `mise run docs:check` runs, then it exits 0
  with `docs-site/audit-ignores.toml` still empty.
- [ ] Given today's frontend tree, when `mise run notices:update` runs, then
  `licenses/accelerator-third-party-notices.txt` does not change by a byte.
- [ ] Given the changed frontend lock, when it is compared with the one
  before, then the packages only the old tool needed are gone, no entry was
  added and no other entry changed.
- [ ] Given small trees with several licence files, SPDX expressions,
  missing and odd licence fields, scoped and nested duplicate packages,
  development packages and private packages, when they are read, then a unit
  test pins each result.

## Open Questions

- None.

## Dependencies

- Blocked by: nothing.
- Blocks: nothing. PP-1061 later removes the `svgo@4.1.0` override; its text
  has to name both packages.

## Assumptions

- The accepted licences are those today's frontend carries: 0BSD,
  BSD-3-Clause, ISC, MIT and Unlicense. Adding one is a reviewed change.

## Technical Notes

- Write the docs lock with npm 11, as PP-1060 did, so that it keeps its
  `libc` fields (PP-1055).
- Some source addresses in the notices look odd
  (`https://github.com/owner/repo.git#main`), because the old tool wrote
  them so. They stay, to keep the file unchanged.

## Drafting Notes

- The remaining Dependabot alert, `gix`, needs a different change and has
  its own item.

## References

- Related: PP-733, PP-1055, PP-1060, PP-1061
