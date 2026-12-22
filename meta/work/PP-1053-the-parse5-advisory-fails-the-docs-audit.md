---
type: "work-item"
id: "PP-1053"
external_id: "PP-1053"
aliases: ["draft-7ddmge"]
title: "The parse5 advisory fails the docs audit"
date: "2026-12-22T00:26:41+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-699", "work-item:PP-755"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "bug"]
last_updated: "2026-12-22T00:26:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1053: The parse5 advisory fails the docs audit

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

`mise run docs:audit:check` now fails on every branch, because npm audit
reports a high-severity advisory against `parse5` in the `docs-site`
dependency tree (GHSA-wp8c-jm64-5g84, denial of service through incorrect
low-surrogate pairing). The audit is part of `docs:check`, which is a CI lane
and a dependency of the bare `mise run` default task, so no pull request can
go green and no change can meet the repository's definition of done until the
advisory is resolved.

## Context

The docs site (`docs-site/`, Astro Starlight) is guarded by
`docs:audit:check`, which fails on any high or critical npm advisory not
listed, with a dated reason, in `docs-site/audit-ignores.toml`. The advisory
was published against code already locked on `main`, so the failure appeared
on every branch at once without any change in this repository.

The locked tree pulls `parse5@7.3.0` in through `@astrojs/markdown-remark`
(a direct dependency, and also reached through `astro`, `@astrojs/starlight`
and `@astrojs/mdx`):

```
@astrojs/markdown-remark@7.3.1
├─┬ hast-util-from-html@2.0.3
│ └── parse5@7.3.0
└─┬ rehype-raw@7.0.0
  └─┬ hast-util-raw@9.1.0
    └── parse5@7.3.0 (deduped)
```

The advisory affects `parse5 >=7.0.0 <8.1.1`; npm audit consequently also
flags `hast-util-from-html <=2.0.3` and `hast-util-raw 8.0.0 - 9.1.1`. The
only patched release is `parse5@8.1.1` (the current `latest`); no fixed 7.x
release exists, so the fix is a major-version move of a transitive
dependency. Upstream has already made that move: `hast-util-from-html@2.1.0`
depends on `parse5 ^8.0.0` and `hast-util-raw@9.2.2` on `parse5 ^8.1.0`.
Both lie within the ranges their dependents already declare
(`hast-util-from-html ^2.1.0` in the latest `@astrojs/markdown-remark`,
`hast-util-raw ^9.0.0` in `rehype-raw@7.0.0`).

The obvious remedy has already been tried and rejected: `mise run
docs:audit:fix` (`npm audit fix`) rewrote about 1,500 lines of
`docs-site/package-lock.json`, and `docs:build` then failed with
`rehype-expressive-code` throwing "Cannot read properties of undefined
(reading 'type')" while rendering `reference/skills/github/respond-to-pr.md`.
A blanket audit fix moves far more of the tree than the advisory needs and
breaks the build.

## Requirements

Reproduction (in a clean workspace on `main`):

1. Run `mise run docs:audit:check`.
2. Inside `docs-site/`, run `npm ls parse5`.

Actual behaviour: the task fails with `npm audit reported high or critical
advisories: GHSA-wp8c-jm64-5g84 parse5: ... (high)`, and `npm ls` shows
`parse5@7.3.0` under `hast-util-from-html@2.0.3` and `hast-util-raw@9.1.0`.

Expected behaviour: `docs:audit:check` passes because the installed `parse5`
is a patched version, not because the advisory is ignored.

The fix must:

- Resolve the advisory by moving every installed `parse5` to `>=8.1.1`, with
  the smallest change to `docs-site/package.json` and
  `docs-site/package-lock.json` that achieves it — preferably moving only
  `hast-util-from-html` and `hast-util-raw` to their parse5-8 releases within
  their existing ranges, or failing that a targeted `overrides` entry.
- Not suppress the advisory: `docs-site/audit-ignores.toml` gains no entry.
- Not run a blanket `npm audit fix` or `npm update`.
- Keep the docs site rendering as it does today, in particular the pages that
  go through `rehype-expressive-code`.

## Acceptance Criteria

- [ ] Given the fix is applied, when `mise run docs:audit:check` runs, then it
  exits 0 and reports no high or critical advisory.
- [ ] Given the fix is applied, when `npm ls parse5` runs inside `docs-site/`,
  then every listed `parse5` is version 8.1.1 or later and none is 7.x.
- [ ] Given the fix is applied, when the change is compared with `main`, then
  `docs-site/audit-ignores.toml` is unchanged.
- [ ] Given the fix is applied, when the `docs-site/package-lock.json` diff is
  read, then it changes only `parse5` and the packages it strictly requires
  (its own dependencies, and the `hast-util-from-html` / `hast-util-raw`
  entries that must move for it), and every other package keeps its locked
  version.
- [ ] Given the fix is applied, when `mise run docs:build` and
  `mise run docs:generate:check` run, then both exit 0.
- [ ] Given the fix is applied, when the site is built, then the
  `reference/skills/github/respond-to-pr` page is present in
  `docs-site/dist/` with its code blocks rendered by Expressive Code.
- [ ] Given the fix is applied, when the bare `mise run` default task runs,
  then it exits 0 end-to-end.

## Open Questions

- Do `hast-util-from-html@2.1.0` and `hast-util-raw@9.2.2` work unchanged
  with `@astrojs/markdown-remark@7.3.1`, or does the fix also need
  `@astrojs/markdown-remark@7.4.0` (which requires
  `hast-util-from-html ^2.1.0`)? Only a build answers this.

## Dependencies

- Blocked by: none.
- Blocks: every open pull request's `docs:check` CI lane, and any change
  that must reach a green bare `mise run`.

## Assumptions

- parse5 8 is a drop-in replacement for parse5 7 for the HTML parsing
  `hast-util-from-html` and `hast-util-raw` do in the docs build; the hast
  maintainers' releases moving to parse5 8 within the same major suggest so,
  but the build is the test.
- The `rehype-expressive-code` failure after `npm audit fix` came from the
  unrelated packages it also moved, not from parse5 itself. If parse5 8
  alone reproduces it, the fix grows to whatever that failure needs and this
  item should be re-scoped.

## Technical Notes

- Candidate minimal fix: `npm update hast-util-from-html hast-util-raw`
  inside `docs-site/`, which moves only those two transitive packages (and
  so parse5) within their declared ranges, or an `overrides` entry
  `"parse5": "^8.1.1"` alongside the existing overrides in
  `docs-site/package.json`. The first keeps every package on a release its
  maintainers paired with parse5 8; the second is a one-line change but
  forces parse5 8 under `hast-util-from-html@2.0.3` and
  `hast-util-raw@9.1.0`, which declare `parse5 ^7.0.0`, so npm audit may
  still flag those two by range.
- `docs-site/package.json` already carries targeted `overrides` (`devalue`,
  `svgo`, `js-yaml`), so either shape has precedent.
- `docs:audit:check` depends on `deps:install:docs`, so it runs `npm ci`
  against the committed lock first; the lock file is what must change.

## Drafting Notes

- Classified as a bug rather than a task because a previously green gate now
  fails on unchanged code, and it blocks the definition of done.
- Priority high because it fails every pull request's CI and the bare
  `mise run`, not because the denial of service is reachable: parse5 only
  parses the site's own Markdown at build time.
- Left without a parent: the open epics are feature or documentation
  umbrellas (PP-722 covers documentation content and the site) and PP-1014
  is about CI speed; none is a dependency-maintenance epic.
- Treated suppression via `audit-ignores.toml` as out of scope because a
  patched release exists; the file's own rule reserves ignores for advisories
  with no upstream fix.

## References

- Advisory: https://github.com/advisories/GHSA-wp8c-jm64-5g84
- Audit gate: `mise.toml` (`docs:audit:check`, `docs:audit:fix`,
  `docs:check`), `docs-site/audit-ignores.toml`
- Related: PP-699 (the documentation site), PP-755 (scheduled advisory
  guards for the vendored runtime pins)
