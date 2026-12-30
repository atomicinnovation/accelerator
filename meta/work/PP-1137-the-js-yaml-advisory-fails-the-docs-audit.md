---
type: "work-item"
id: "PP-1137"
external_id: "PP-1137"
aliases: ["draft-sqzvqd"]
title: "The js-yaml advisory fails the docs audit"
date: "2026-12-30T23:07:35+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-1053", "work-item:PP-1060"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "bug"]
last_updated: "2026-12-30T23:07:35+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1137: The js-yaml advisory fails the docs audit

**Kind**: Bug
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

`mise run docs:audit:check` fails on every branch, because npm audit reports
the high-severity advisory GHSA-2xrw-5p2q-h55j (uncontrolled resource
consumption) against both copies of `js-yaml` in the `docs-site` dependency
tree. The audit is part of `docs:check`, a CI lane that prereleases need and
a dependency of the bare `mise run`, so no pull request can go green until
the packages move.

## Context

The advisory was published on 2026-12-30 at 21:02 UTC against versions
already locked on `main`, so every branch failed at once without a change in
this repository, as in PP-1053 and PP-1060.

| Lock entry | Locked | Affected | Fixed in |
| --- | --- | --- | --- |
| `node_modules/js-yaml` | 4.3.2 | `>=4.0.0 <4.3.3` | 4.3.3 |
| `node_modules/gray-matter/node_modules/js-yaml` | 3.15.2 | `>=3.0.0 <3.15.3` | 3.15.3 |

Both fixed versions were published on 2026-12-06 and lie inside the ranges
`docs-site/package.json` already declares in `overrides` (`^4.3.2`, and
`^3.15.2` under `gray-matter`), so a lock-only update reaches them. No other
lock file in the repository holds `js-yaml`.

## Requirements

Reproduction: on `main` (`58f8539c`), run `mise run docs:audit:check`.

Actual behaviour: it fails with `npm audit reported high or critical
advisories: GHSA-2xrw-5p2q-h55j js-yaml`.

Expected behaviour: it passes because the installed `js-yaml` copies are
fixed versions, not because the advisory is ignored.

The fix must:

- Move both `js-yaml` entries to a fixed version in
  `docs-site/package-lock.json` and change no other entry.
- Leave `docs-site/package.json` and `docs-site/audit-ignores.toml`
  unchanged.

## Acceptance Criteria

- [ ] Given the fix, when `mise run docs:audit:check` runs, then it exits 0
  and does not name GHSA-2xrw-5p2q-h55j.
- [ ] Given the fix, when the `docs-site` diff against `main` is read, then
  only the `version`, `resolved` and `integrity` of the two `js-yaml` lock
  entries change, each resolved from `registry.npmjs.org`.
- [ ] Given the fix, when `mise run docs:check` runs, then it exits 0.
- [ ] Given the fix, when the bare `mise run` runs, then it exits 0.

## Open Questions

- None.

## Dependencies

- Blocked by: none. Both fixed versions are published.
- Blocks: every open pull request's documentation CI job, and prereleases.

## Assumptions

- Both moves are patch releases inside the declared ranges, so the docs
  build needs no other change.

## Technical Notes

- `mise run docs:audit:fix` moves many unrelated packages, `@astrojs/mdx`
  and the Astro compiler among them, and strips `libc` fields. Inside
  `docs-site/`, use the command PP-1060 used, naming only this package:
  `npx -y npm@11.21.3 update --package-lock-only js-yaml`.

## Drafting Notes

- High priority because it blocks every pull request, not because the
  advisory is known to be reachable: the docs build parses only this
  repository's own YAML.
- Moderate and low advisories do not fail the gate and are out of scope.

## References

- Advisory: https://github.com/advisories/GHSA-2xrw-5p2q-h55j
- Related: PP-1053, PP-1060, PP-1055
