---
type: "work-item"
id: "PP-1053"
external_id: "PP-1053"
aliases: ["draft-7ddmge"]
title: "The parse5 advisory fails the docs audit"
date: "2026-12-22T00:26:41+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-699", "work-item:PP-755"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "bug"]
last_updated: "2026-12-22T01:45:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1053: The parse5 advisory fails the docs audit

**Kind**: Bug
**Status**: Done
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
Both lie within the ranges their dependents already declare in the locked
tree: the locked `@astrojs/markdown-remark@7.3.1` declares
`hast-util-from-html ^2.0.3`, and `rehype-raw@7.0.0` declares
`hast-util-raw ^9.0.0`. No direct dependency has to move. `parse5@8.1.1`
itself depends on `entities ^9.0.0`; parse5 is the only consumer of the
top-level `entities@6.0.1` (the other copy, `entities@4.5.0` under
`dom-serializer`, is unaffected).

The obvious remedy has already been tried and rejected: `mise run
docs:audit:fix` (`npm audit fix`) rewrote about 1,500 lines of
`docs-site/package-lock.json`, and `docs:build` then failed with
`rehype-expressive-code` throwing "Cannot read properties of undefined
(reading 'type')" while rendering `reference/skills/github/respond-to-pr.md`.
A blanket audit fix moves far more of the tree than the advisory needs and
breaks the build. That attempt's lock diff was not kept, so which of the
packages it moved caused the failure is not known.

Research (`meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`)
found that the targeted update alone reproduces that failure.
`hast-util-raw` 9.2.x drops the empty text node of an empty fenced code
block, and `rehype-expressive-code` (unguarded, even in its latest release)
then crashes on it. The only empty fences on the site are two leftover
fence pairs in `skills/github/respond-to-pr/SKILL.md`, left behind by a
2026-06-27 edit that moved prose out of a fenced block. On `main` they
render as two empty code frames. Removing them is a content fix in its own
right and lets the build pass.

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

- Resolve the advisory by moving every installed `parse5` to `>=8.1.1`,
  with the smallest change to `docs-site/package.json` and
  `docs-site/package-lock.json` that achieves it. The preferred shape moves
  only `hast-util-from-html` (to 2.1.0+) and `hast-util-raw` (to 9.2.2+)
  within the ranges their dependents declare in the locked tree,
  which brings `parse5` 8.1.1+ and the
  `entities` 9 it requires, and leaves `docs-site/package.json` unchanged.
- Fall back to a single `"parse5": "^8.1.1"` entry in the `overrides` of
  `docs-site/package.json` only if npm cannot move `hast-util-from-html`
  to 2.1.0+ and `hast-util-raw` to 9.2.2+ within the ranges their
  dependents declare in the locked tree, and
  only if `docs:audit:check` then passes; if npm audit still flags
  `hast-util-from-html` or `hast-util-raw` by range, the override is not
  a fix. A build or rendering failure under parse5 8 is not a reason to
  fall back; it is a re-scope trigger (see Assumptions).
- Delete the two leftover empty fence pairs from
  `skills/github/respond-to-pr/SKILL.md` and change nothing else in that
  file.
- Write the lock with npm 11 (`npx -y npm@11 update hast-util-from-html
  hast-util-raw` inside `docs-site/`), the npm that wrote the committed
  lock, so the diff carries only the four moved entries; the pinned npm
  10 also strips unrelated `libc` fields.
- Not suppress the advisory: `docs-site/audit-ignores.toml` gains no entry.
- Remove the now-unused picomatch ignore (GHSA-fc5q-39xc-vjpf) from
  `docs-site/audit-ignores.toml`: npm audit no longer reports it, and the
  gate run without any ignore blocks on nothing but `parse5`. The entry
  would otherwise lapse on 2027-01-03 and fail the gate.
- Not run `npm audit fix` or `npm update` across the whole tree; an
  `npm update` naming only `hast-util-from-html` and `hast-util-raw` is
  allowed.
- Keep the built site unchanged from `main` apart from the two empty code
  frames: the same pages, the same visible text on each page and the same
  Expressive Code blocks. Markup
  differences that leave all three alone (for example entity encoding or
  attribute order from the newer parser) are allowed but must be listed in
  the pull request description.

## Acceptance Criteria

- [x] Given the fix is applied, when `mise run docs:audit:check` runs, then
  it exits 0 and its output names neither GHSA-wp8c-jm64-5g84 nor `parse5`,
  `hast-util-from-html` or `hast-util-raw`.
- [x] Given the fix is applied, when `npm ls parse5` runs inside
  `docs-site/`, then every listed `parse5` is version 8.1.1 or later and
  none is 7.x.
- [x] Given the fix is applied, when the `docs-site/audit-ignores.toml`
  diff against `main` is read, then its only change is the removal of the
  GHSA-fc5q-39xc-vjpf entry, and it adds no entry.
- [x] Given the picomatch ignore is removed, when `mise run
  docs:audit:check` runs, then it exits 0 and reports no lapsed ignore.
- [x] Given the fix is applied, when the
  `skills/github/respond-to-pr/SKILL.md` diff against `main` is read, then
  it removes exactly the two empty fence pairs and nothing else, and no
  fenced code block anywhere under `docs-site/src/content/docs/` (after
  `mise run docs:generate`) is empty.
- [x] Given the new lock is committed, when `npm ci` runs inside
  `docs-site/` with the repository's pinned Node and npm, then it succeeds
  and leaves `docs-site/package-lock.json` byte-identical.
- [x] Given the fix is applied, when the `docs-site/package-lock.json` diff
  against `main` is read, then every package entry whose version changes,
  or that is added or removed, is `node_modules/parse5`,
  `node_modules/hast-util-from-html`, `node_modules/hast-util-raw`,
  `node_modules/entities`, or a package that `npm ls <package>` shows is
  reached only through those four (run in the fix's `docs-site/` for added
  or changed entries, and in `main`'s for removed ones); every other entry,
  including `node_modules/dom-serializer/node_modules/entities@4.5.0`,
  keeps its locked version.
- [x] Given the fix is applied, when the `docs-site/package.json` diff
  against `main` is read, then it is empty, or adds only a single
  `"parse5"` entry to `overrides`; if it adds the override, the pull
  request description records the `npm update hast-util-from-html
  hast-util-raw` output that shows why the preferred shape could not
  resolve.
- [x] Given the fix is applied, when `mise run docs:check` runs, then it
  exits 0.
- [ ] Given the site is built from `main` and from the fix, when the two
  `docs-site/dist/` trees are compared, then both contain the same set of
  `*.html` files; each file's visible text (`<script>` and `<style>`
  contents dropped, each HTML tag replaced by a space, entities decoded,
  whitespace collapsed) is identical in both builds; each file other than
  `reference/skills/github/respond-to-pr/index.html` holds the same number
  of Expressive Code blocks (elements with the `expressive-code` class),
  and each block's visible text, measured the same way, is identical; and
  every other difference between the two files, after content-hashed
  asset names are normalised, is listed in the pull request description.
  Met except the listing: the comparison passes and the differences (table
  whitespace on the 33 pages holding tables) are recorded for the pull
  request description, which the PR step owns.
- [x] Given the fix is applied and the site built, when
  `docs-site/dist/reference/skills/github/respond-to-pr/index.html` is
  read, then it exists and holds exactly two fewer Expressive Code blocks
  than the same page built from `main`, the two missing ones being the
  empty blocks, and every other block's visible text matches `main`'s in
  order.
- [x] Given the fix is applied, when the bare `mise run` default task runs,
  then it exits 0 end-to-end.
- [ ] For the `docs:audit:check`, `docs:check` and bare `mise run`
  criteria: a failure caused only by an advisory not involving `parse5`,
  `hast-util-from-html` or `hast-util-raw`, or by a lane outside
  `docs-site/` that also fails on `main`, is recorded in the pull request
  description and does not count against this item. No such failure
  occurred (only a known-flaky test, green on re-run); recording that in
  the pull request description is owned by the PR step.

## Open Questions

- None. The locked `@astrojs/markdown-remark@7.3.1` already admits
  `hast-util-from-html@2.1.0`, so no direct dependency needs to move;
  whether the parse5-8 releases build cleanly is answered by the
  Acceptance Criteria, and the Assumptions say what happens if they do not.

## Dependencies

- Blocked by: none. The upstream releases the fix needs
  (`parse5@8.1.1`, `hast-util-from-html@2.1.0`, `hast-util-raw@9.2.2`) are
  published.
- Blocks: every open pull request's `docs:check` CI lane, and any change
  that must reach a green bare `mise run`.
- External: the gate reads the live npm advisory feed, so a newly published
  advisory can fail `docs:audit:check` independently of this fix; re-run
  the audit just before merging.
- The bare `mise run` criterion also needs every other default-task lane
  green on `main`; a failure there unrelated to `docs-site/` is fixed
  elsewhere, not in this item.
- Merge order: merge this before any other change to
  `docs-site/package.json` or `docs-site/package-lock.json`, so the
  lock-file diff stays minimal; blocked pull requests rebase onto it to go
  green.

## Assumptions

- parse5 8 is a drop-in replacement for parse5 7 for the HTML parsing
  `hast-util-from-html` and `hast-util-raw` do in the docs build; the hast
  maintainers released the move to parse5 8 within their own existing
  majors (`hast-util-from-html` 2.x, `hast-util-raw` 9.x), which suggests
  so, but the build is the test.
- The `rehype-expressive-code` failure is caused by the allowed packages
  themselves (`hast-util-raw` 9.2.x dropping the empty text node of an
  empty fence), not by the unrelated packages `npm audit fix` also moved;
  removing the two empty fences is enough to avoid it.
- Re-scope triggers: if parse5 8 breaks the build for any reason other
  than an empty fence, or fails the page comparison in the Acceptance
  Criteria, if neither the preferred shape nor
  the `parse5` override clears `docs:audit:check`, or if any package
  outside the allowed set in the lock-file criterion (for example
  `@astrojs/markdown-remark`) has to move, stop and re-scope this item
  rather than widen the fix.

## Technical Notes

- Candidate minimal fix: inside `docs-site/`, run
  `npm update hast-util-from-html hast-util-raw`, which moves only those two
  transitive packages (and so `parse5` and `entities`) within the ranges
  their dependents declare in the locked tree. Expected lock moves:
  `hast-util-from-html` 2.0.3 → 2.1.0, `hast-util-raw` 9.1.0 → 9.2.2,
  `parse5` 7.3.0 → 8.1.1, `entities` 6.0.1 → 9.x.
- Fallback: an `overrides` entry `"parse5": "^8.1.1"` alongside the
  existing targeted overrides (`devalue`, `svgo`, `js-yaml`) in
  `docs-site/package.json`. It is a one-line change but forces parse5 8
  under `hast-util-from-html@2.0.3` and `hast-util-raw@9.1.0`, which
  declare `parse5 ^7.0.0`, so npm audit may still flag those two by range.
- `docs:audit:check` depends on `deps:install:docs`, so it runs `npm ci`
  against the committed lock first; the lock file is what must change.
- The page comparison can use the Python standard-library script in the
  research document, which does not depend on the parse5 being changed.
- Possible follow-up, not in this item: a guard (for example a lint or a
  `sanitise_body` rule) against empty fenced blocks in `SKILL.md` files.
- Expressive Code wraps each rendered code block in an element with the
  `expressive-code` class, which the page comparison counts.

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
  patched release exists; the file's only current ignore is justified by
  the absence of a patched release, and the same standard is applied here.

- Re-scoped after research: the build failure was traced to the allowed
  packages meeting two leftover empty fences, so the content fix, the
  npm 11 lock write and the removal of the unused picomatch ignore were
  added, and the criteria amended to match.

## References

- Advisory: https://github.com/advisories/GHSA-wp8c-jm64-5g84
- Research: `meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
- Audit gate: `mise.toml` (`docs:audit:check`, `docs:audit:fix`,
  `docs:check`), `docs-site/audit-ignores.toml`
- Related: PP-699 (the documentation site), PP-755 (scheduled advisory
  guards for the vendored runtime pins)
