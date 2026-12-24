---
type: "work-item"
id: "PP-1055"
external_id: "PP-1055"
aliases: ["draft-77vgfj"]
title: "Align the npm That Writes the Docs Lock With the Pinned Toolchain"
date: "2026-12-22T01:40:49+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
relates_to: ["work-item:PP-1053"]
tags: ["docs", "dependencies", "tooling"]
last_updated: "2026-12-22T01:40:49+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1055: Align the npm That Writes the Docs Lock With the Pinned Toolchain

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

`docs-site/package-lock.json` is written by npm 11 (Dependabot), but the
toolchain mise pins (Node 22.23.4) bundles npm 10.9.9, which strips the
`libc` fields npm 11 writes on Linux native-binding entries. Any lock
change made with the pinned toolchain, including `mise run
docs:audit:fix`, therefore produces a noisy diff that drops those fields.
The npm that writes the lock should be the npm the repository pins.

## Context

PP-1053 had to update four lock entries. Running `npm update` with the
pinned npm 10.9.9 stripped `libc` from 20 entries, so it wrote the lock
with `npx -y npm@11.21.3 update --package-lock-only` instead (its plan's
decision D2), outside the pinned toolchain. `mise run docs:audit:fix` runs
`npm --prefix docs-site audit fix` with the pinned npm and would strip the
fields again.

## Requirements

- The npm used by `mise` tasks that write `docs-site/package-lock.json`
  (`docs:audit:fix`, and any documented manual update) is the same major
  version that Dependabot writes the lock with, or Dependabot and local
  writes are otherwise made to agree.
- The choice is pinned in `mise.toml` (or the task), not left to whatever
  `npx` resolves.

## Acceptance Criteria

- [ ] Given the committed lock, when `mise run docs:audit:fix` runs with no
  advisory to fix, then `docs-site/package-lock.json` is unchanged (no
  `libc` field removed).
- [ ] Given a targeted `npm update --package-lock-only <pkg>` run through the
  pinned toolchain, when the lock is diffed, then only the updated entries
  change.
- [ ] Given the pinned toolchain, when `npm --prefix docs-site ci` runs on
  the lock, then it exits 0.

## Open Questions

- Pin npm 11 explicitly (for example a mise `npm` tool or `corepack`), or
  move the Node pin to a release that bundles npm 11?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- Dependabot keeps writing the lock with npm 11 or later.

## Drafting Notes

- Drafted non-interactively as a follow-up captured during PP-1053's
  implementation; PP-1053 explicitly kept npm pinning out of scope.

## References

- Source: `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
  (decision D2)
- Related: PP-1053
