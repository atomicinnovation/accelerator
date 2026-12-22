---
type: "work-item"
id: "draft-84tk92"
title: "The domutils and es-toolkit advisories fail the docs audit"
date: "2026-12-22T21:17:04+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-1053", "work-item:PP-1055"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "bug"]
last_updated: "2026-12-22T21:17:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# draft-84tk92: The domutils and es-toolkit advisories fail the docs audit

**Kind**: Bug
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

`mise run docs:audit:check` fails on every branch again, because npm audit
reports two high-severity advisories, both published on 2026-12-22, in the
`docs-site` dependency tree: GHSA-42h4-gpjh-8xhf against `domutils`
(excessive CPU use in `removeSubsets()` on deeply nested or wide documents)
and GHSA-mc5p-3gj7-h877 against `es-toolkit` (the `compat` `template`
function compiles attacker-controlled options into executable source). The
audit is part of `docs:check`, a CI lane and a dependency of the bare
`mise run` default task, so no pull request can go green and no change can
meet the repository's definition of done until both are resolved. PP-1027's
pull request is among those blocked.

## Context

The docs site (`docs-site/`, Astro Starlight) is guarded by
`docs:audit:check`, which fails on any high or critical npm advisory not
listed, with a dated reason, in `docs-site/audit-ignores.toml` (whose
`ignore` list is empty since PP-1053). Both advisories were published
against packages already locked on `main`, so the failure appeared on every
branch at once without any change in this repository, as PP-1053's did.

Reproduced on `main@origin` (`ab1bde243c20`) on 2026-12-22: the gate fails
naming exactly these two advisories and nothing else. npm audit reports 14
vulnerabilities (3 high, 8 moderate, 3 low); the gate blocks only on the two
high advisories, since `css-select`'s high rating is inherited from
`domutils` and names no advisory of its own.

### es-toolkit

The locked tree has one `es-toolkit`, at 1.49.0, reached through a single
chain:

```
docs-site
└─┬ rehype-mermaid@3.0.0
  └─┬ mermaid-isomorphic@3.1.0
    └─┬ mermaid@11.17.2   (declares es-toolkit ^1.45.1)
      └── es-toolkit@1.49.0
```

The advisory affects `es-toolkit >=1.26.0 <1.53.1`; the first patched
release is 1.53.1 and the current `latest` is 1.54.0, which has no
dependencies of its own. Both lie inside the `^1.45.1` range the locked
`mermaid@11.17.2` declares, so a lock-only update of `es-toolkit` alone
reaches a patched version with no change to `docs-site/package.json` and no
other package moving.

### domutils

The locked tree has one `domutils`, at 3.2.2, reached only through SVG
optimisation in Astro:

```
docs-site
└─┬ astro@7.4.13      (declares svgo ^4.1.0; package.json also overrides svgo ^4.1.0)
  └─┬ svgo@4.1.0      (declares css-select ^6.0.0)
    └─┬ css-select@6.0.0   (declares domutils ^3.2.2)
      └── domutils@3.2.2
```

`astro` is reached directly and through `@astrojs/starlight`,
`@astrojs/mdx`, `astro-expressive-code`, `starlight-image-zoom`,
`starlight-links-validator` and `astro-rehype-relative-markdown-links`;
every chain ends in the same `svgo@4.1.0` → `css-select@6.0.0` →
`domutils@3.2.2`.

The advisory affects `domutils >=1.3.0, <=4.0.2`; the first patched release
is 4.1.0 (latest 4.1.2). No patched 3.x exists, so the fix is a major move
of a transitive dependency. Unlike PP-1053's parse5, upstream has **not**
made that move within the ranges the locked tree declares:

- `css-select@6.0.0` is the newest 6.x and declares `domutils ^3.2.2`;
  only `css-select@7.0.0` declares `domutils ^4.0.2`.
- `svgo@4.1.0` is the newest svgo and declares `css-select ^6.0.0`.
- `astro@7.4.13` declares `svgo ^4.1.0`.

So no lock-only update within the existing ranges reaches a patched
`domutils`. Moving it needs a change to `docs-site/package.json`: an
`overrides` entry. That is the case PP-1053's requirements anticipated with
"`package.json` unchanged unless strictly needed".

`domutils@4.1.x` is ESM-only (`"type": "module"`, Node `>=20.19.0`) and
depends on `domhandler ^6`, `dom-serializer ^3` and `domelementtype ^3`,
where the locked tree has `domhandler@5.0.3`, `dom-serializer@2.0.0` and
`domelementtype@2.3.0`. `css-select@6.0.0` imports `domutils` as its default
DOM adapter, but `svgo` (`lib/xast.js`) always passes its own adapter
(`createAdapter` from `lib/svgo/css-select-adapter.js`), which suggests
svgo never calls into `domutils` at build time. The build is the test.

npm audit also reports three moderate `css-what` advisories
(GHSA-4x64-245j-54h4, GHSA-2xp8-p559-r942, GHSA-9j36-46c5-8qff) on
`css-what@7.0.0` under `css-select@6.0.0`, and four moderate `domutils`
advisories. None of them blocks the gate.

## Requirements

Reproduction (in a clean workspace on `main@origin`):

1. Run `mise run docs:audit:check`.
2. Inside `docs-site/`, run `npm ls domutils es-toolkit`.

Actual behaviour: the task fails with `npm audit reported high or critical
advisories: GHSA-42h4-gpjh-8xhf domutils: ... (high); GHSA-mc5p-3gj7-h877
es-toolkit: ... (high)`, and `npm ls` shows `domutils@3.2.2` under
`css-select@6.0.0` and `es-toolkit@1.49.0` under `mermaid@11.17.2`.

Expected behaviour: `docs:audit:check` passes because the installed
`domutils` and `es-toolkit` are patched versions, not because either
advisory is ignored.

The fix must:

- Move `es-toolkit` to `>=1.53.1` with a lock-only update naming only
  `es-toolkit`, inside the `^1.45.1` range `mermaid@11.17.2` declares,
  changing no other lock entry and not `docs-site/package.json`.
- Move every installed `domutils` to `>=4.1.0` with the smallest change to
  `docs-site/package.json` and `docs-site/package-lock.json` that achieves
  it. Since no in-range update reaches a patched release, the preferred
  shape is a single `"domutils": "^4.1.0"` entry in the `overrides` of
  `docs-site/package.json`, alongside the existing targeted overrides,
  which moves `domutils` and adds only the `domhandler`, `dom-serializer`,
  `domelementtype` versions it requires, nested under it.
  Fall back to an `overrides` entry moving `css-select` to `^7.0.0` under
  `svgo` only if the `domutils` override fails the build or the page
  comparison; that fallback also moves `css-what`, `boolbase`, `nth-check`
  and `domhandler` and must be justified in the pull request description.
- Write the lock with the pinned
  `npx -y npm@11.21.3 update --package-lock-only <packages>` inside
  `docs-site/` (as PP-1053 did; see PP-1055), so the diff carries no
  unrelated changes such as stripped `libc` fields. `npm install
  --package-lock-only` with the same npm is allowed where an override must
  be applied.
- Not suppress either advisory: `docs-site/audit-ignores.toml` is unchanged.
- Not run `npm audit fix`, `mise run docs:audit:fix`, or `npm update`
  across the whole tree.
- Not move any direct dependency (`astro`, `@astrojs/starlight`,
  `rehype-mermaid` and the rest) or `svgo`, `mermaid` or
  `mermaid-isomorphic`.
- Keep the built site unchanged from `main`: the same HTML files, the same
  visible text on each page and the same code blocks.

## Acceptance Criteria

- [ ] Given the fix is applied, when `mise run docs:audit:check` runs, then
  it exits 0 and its output names neither GHSA-42h4-gpjh-8xhf nor
  GHSA-mc5p-3gj7-h877.
- [ ] Given the fix is applied, when `npm ls es-toolkit` runs inside
  `docs-site/`, then every listed `es-toolkit` is 1.53.1 or later.
- [ ] Given the fix is applied, when `npm ls domutils` runs inside
  `docs-site/`, then every listed `domutils` is 4.1.0 or later and none is
  3.x.
- [ ] Given the fix is applied, when the `docs-site/audit-ignores.toml`
  diff against `main` is read, then it is empty.
- [ ] Given the fix is applied, when the `docs-site/package.json` diff
  against `main` is read, then it adds a single entry to `overrides` (the
  `domutils` override, or the `css-select` fallback with its justification
  recorded in the pull request description) and changes nothing else.
- [ ] Given the fix is applied, when the `docs-site/package-lock.json` diff
  against `main` is read, then every package entry whose version changes,
  or that is added or removed, is `node_modules/es-toolkit`,
  `node_modules/domutils`, or a package that `npm ls <package>` shows is
  reached only through `domutils` (or, under the fallback, through
  `css-select`); every other entry, including every `libc` field, is
  unchanged.
- [ ] Given the new lock is committed, when `npm ci` runs inside
  `docs-site/` with the repository's pinned Node and npm, then it succeeds
  and leaves `docs-site/package-lock.json` byte-identical.
- [ ] Given the fix is applied, when `mise run docs:check` runs, then it
  exits 0.
- [ ] Given the site is built from `main` and from the fix, when the two
  `docs-site/dist/` trees are compared (as in PP-1053's plan), then both
  contain the same set of `*.html` files, each file's visible text
  (`<script>` and `<style>` contents dropped, each HTML tag replaced by a
  space, entities decoded, whitespace collapsed) is identical in both
  builds, each file holds the same number of Expressive Code blocks with
  identical visible text, and every other difference, after content-hashed
  asset names are normalised, is listed in the pull request description.
- [ ] Given the fix is applied, when the bare `mise run` default task runs,
  then it exits 0 end-to-end.
- [ ] For the `docs:audit:check`, `docs:check` and bare `mise run`
  criteria: a failure caused only by an advisory not involving `domutils`
  or `es-toolkit`, or by a lane outside `docs-site/` that also fails on
  `main`, is recorded in the pull request description and does not count
  against this item.

## Open Questions

- Does `svgo@4.1.0` behave identically with `domutils@4.1.x` forced under
  `css-select@6.0.0`, given `domutils` 4 expects `domhandler` 6 nodes? The
  build and page comparison answer it; the Assumptions say what happens if
  they do not.

## Dependencies

- Blocked by: none. The patched releases (`es-toolkit@1.53.1`,
  `domutils@4.1.0`) are published.
- Blocks: every open pull request's `docs:check` CI lane, any change that
  must reach a green bare `mise run`, and PP-1027's pull request.
- External: the gate reads the live npm advisory feed, so a newly published
  advisory can fail `docs:audit:check` independently of this fix; re-run
  the audit just before merging.
- Merge order: merge this before any other change to
  `docs-site/package.json` or `docs-site/package-lock.json`, so the
  lock-file diff stays minimal.

## Assumptions

- svgo never calls into `domutils` through `css-select` at build time,
  because it always supplies its own adapter, so forcing `domutils` 4
  under `css-select@6.0.0` (which declares `^3.2.2`) does not change what
  the site renders.
- `es-toolkit` 1.53.1+ is a drop-in replacement for 1.49.0 for mermaid's
  use of `es-toolkit/compat`, being a minor release within mermaid's
  declared range.
- Re-scope triggers: if either move breaks the build or fails the page
  comparison and the `css-select` fallback does not cure it, if the fix
  needs a direct dependency, `svgo` or `mermaid` to move, or if npm cannot
  apply the override without moving packages outside the allowed set, stop
  and re-scope this item rather than widen the fix.

## Technical Notes

- es-toolkit, inside `docs-site/`:
  `npx -y npm@11.21.3 update --package-lock-only es-toolkit`. Expected lock
  move: `es-toolkit` 1.49.0 → 1.54.0 (or the newest in-range release at the
  time).
- domutils: add `"domutils": "^4.1.0"` to `overrides`, then write the lock
  with the same npm. Expected: `domutils` 3.2.2 → 4.1.2, with
  `domhandler@6`, `dom-serializer@3` and `domelementtype@3` nested under
  `node_modules/domutils/` (`dom-serializer@3` needs `entities ^9.0.0`,
  which the top-level `entities@9.0.0` already satisfies); the top-level
  `domhandler@5.0.3`,
  `dom-serializer@2.0.0` and `domelementtype@2.3.0` stay for their other
  dependents.
- Fallback: a nested override `"svgo": { "css-select": "^7.0.0" }` cannot
  sit alongside the existing flat `"svgo": "^4.1.0"` override as written;
  it would need the `"svgo": { ".": "^4.1.0", "css-select": "^7.0.0" }`
  form.
- `docs:audit:check` depends on `deps:install:docs`, so it runs `npm ci`
  against the committed lock first; the lock is what must change.
- The page comparison can reuse the throwaway `compare_sites.py` approach
  from PP-1053's plan, building `main@origin` in a sibling jj workspace.
- A lock-only `npm audit --package-lock-only --json` on `main` reproduces
  the gate's input without installing anything.

## Drafting Notes

- Classified as a bug rather than a task because a previously green gate
  now fails on unchanged code and blocks the definition of done, as
  PP-1053 was.
- Priority high because it fails every pull request's CI, the bare
  `mise run` and PP-1027's pull request, not because either advisory is
  reachable: `domutils` is not called by svgo's selector matching, and
  mermaid renders only the site's own diagrams at build time.
- Both advisories are captured in one item because they fail the same gate
  on the same day and land in the same lock file; they could be split if
  the `domutils` override needs re-scoping while `es-toolkit` is ready.
- Allowed a `package.json` `overrides` entry for `domutils` because no
  in-range update reaches a patched release; this is the "strictly needed"
  exception, not a widening of PP-1053's approach.
- Left the moderate `css-what` and `domutils` advisories out of scope:
  they do not fail the gate, and the `css-select` fallback would happen to
  fix `css-what` but is not preferred for that reason.
- Left without a parent, as PP-1053 was.

## References

- Advisories: https://github.com/advisories/GHSA-42h4-gpjh-8xhf,
  https://github.com/advisories/GHSA-mc5p-3gj7-h877
- Prior fix: `meta/work/PP-1053-the-parse5-advisory-fails-the-docs-audit.md`,
  `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
- Audit gate: `mise.toml` (`docs:audit:check`, `docs:check`),
  `tasks/shared/npm_audit.py`, `docs-site/audit-ignores.toml`
- Related: PP-1053 (the parse5 advisory), PP-1055 (the npm that writes the
  docs lock), PP-1027 (blocked pull request)
