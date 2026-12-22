---
type: "work-item"
id: "PP-1060"
external_id: "PP-1060"
aliases: ["draft-84tk92"]
title: "The domutils and es-toolkit advisories fail the docs audit"
date: "2026-12-22T21:17:04+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "done"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-1053", "work-item:PP-1055", "work-item:PP-1027", "work-item:PP-1061"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "bug"]
last_updated: "2026-12-22T22:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1060: The domutils and es-toolkit advisories fail the docs audit

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

`mise run docs:audit:check` fails on every branch again, because npm audit
reports three high-severity advisories in the `docs-site` dependency tree:
GHSA-42h4-gpjh-8xhf against `domutils` (excessive CPU use in
`removeSubsets()` on deeply nested or wide documents), GHSA-67qx-9g9r-35qr
against `domutils` (nested feed items multiply media objects in
`getFeed()`) and GHSA-mc5p-3gj7-h877 against `es-toolkit` (the `compat`
`template` function compiles attacker-controlled options into executable
source). The audit is part of `docs:check`, a CI lane and a dependency of
the bare `mise run` default task, so no pull request can go green and no
change can meet the repository's definition of done until all three are
resolved. PP-1027's pull request is among those blocked.

## Context

The docs site (`docs-site/`, Astro Starlight) is guarded by
`docs:audit:check`, which fails on any high or critical npm advisory not
listed, with a dated reason, in `docs-site/audit-ignores.toml` (whose
`ignore` list is empty since PP-1053). All three advisories were published
against packages already locked on `main`, so the failure appeared on every
branch at once without any change in this repository, as PP-1053's did.

Reproduced on `main@origin` (`ab1bde243c20`) on 2026-12-22: the gate first
failed naming GHSA-42h4-gpjh-8xhf and GHSA-mc5p-3gj7-h877; by the time the
codebase research ran the same day, GHSA-67qx-9g9r-35qr had been published
and the gate names all three, and nothing else. npm audit reports 14
vulnerabilities (3 high, 8 moderate, 3 low); `css-select`'s high rating is
inherited from `domutils` and names no advisory of its own.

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

Both `domutils` advisories are fixed in 4.1.0 (GHSA-42h4-gpjh-8xhf affects
`>=1.3.0, <=4.0.2`; GHSA-67qx-9g9r-35qr affects `>=2.8.0, <=4.0.2`); the
latest is 4.1.2. No patched 3.x exists, so the fix is a major move of a
transitive dependency. Unlike PP-1053's parse5, upstream has **not** made
that move within the ranges the locked tree declares:

- `css-select@6.0.0` is the newest 6.x and declares `domutils ^3.2.2`;
  only `css-select@7.0.0` declares `domutils ^4.0.2`.
- `svgo@4.1.0` is the newest svgo and declares `css-select ^6.0.0`.
- `astro@7.4.13` declares `svgo ^4.1.0`.

So no lock-only update within the existing ranges reaches a patched
`domutils`. Moving it needs a change to `docs-site/package.json`: an
`overrides` entry. That is the case PP-1053's requirements anticipated with
"`package.json` unchanged unless strictly needed".

The override moves `css-select` under `svgo` to `^7.0.0`, the release built
for `domutils` 4, rather than forcing `domutils` alone (see Drafting
Notes). `css-select@7`, `domutils@4.1.x` and their `domhandler@6`,
`dom-serializer@3` and `domelementtype@3` are ESM-only with a Node
`>=20.19.0` floor; the mise-pinned Node 22.23.4, which both CI and local
runs build the docs site with, meets it.

The codebase research found that the docs build loads none of `svgo`,
`css-select`, `domutils` or `es-toolkit`:

- `docs-site/astro.config.mjs` configures no `svgOptimizer`, so Astro never
  calls svgo; an instrumented build made 0 `optimize()` calls and loaded
  none of those modules.
- Mermaid diagrams are rendered in Chromium from `mermaid/dist/mermaid.js`,
  a self-contained bundle carrying its own inlined `es-toolkit`, so the
  installed `es-toolkit` is never loaded.

That is why the built site stays byte-identical to `main`'s with either
change in place.

npm audit also reports three moderate `css-what` advisories
(GHSA-4x64-245j-54h4, GHSA-2xp8-p559-r942, GHSA-9j36-46c5-8qff) on
`css-what@7.0.0`, which `svgo` depends on directly, and four moderate
`domutils` advisories. None of them blocks the gate.

## Requirements

Reproduction (in a clean workspace on `main@origin`):

1. Run `mise run docs:audit:check`.
2. Inside `docs-site/`, run `npm ls domutils es-toolkit`.

Actual behaviour: the task fails with `npm audit reported high or critical
advisories:` naming GHSA-42h4-gpjh-8xhf and GHSA-67qx-9g9r-35qr
(`domutils`) and GHSA-mc5p-3gj7-h877 (`es-toolkit`), and `npm ls` shows
`domutils@3.2.2` under `css-select@6.0.0` and `es-toolkit@1.49.0` under
`mermaid@11.17.2`.

Expected behaviour: `docs:audit:check` passes because the installed
`domutils` and `es-toolkit` are patched versions, not because any
advisory is ignored.

The fix must:

- Move `es-toolkit` to `>=1.53.1` with a lock-only update naming only
  `es-toolkit`, inside the `^1.45.1` range `mermaid@11.17.2` declares,
  changing no other lock entry and not `docs-site/package.json`.
- Move every installed `domutils` to `>=4.1.0` by moving the `css-select`
  that `svgo` resolves to onto `^7.0.0`: replace the existing flat
  `"svgo": "^4.1.0"` override in `docs-site/package.json` with
  `"svgo@4.1.0": { "css-select": "^7.0.0" }`, scoped to the `svgo` it was
  written for so it lapses once `svgo` moves. `svgo` itself still
  resolves to 4.1.0 through `astro`'s own `svgo ^4.1.0`. Add no `domutils`
  override and no entry
  for any other package. In the lock, besides `es-toolkit`, only the
  `css-select` entry `svgo` resolves to and packages reached only through
  it may change, be added or be removed.
- Write the lock with the explicitly versioned npm 11.21.3 inside
  `docs-site/` (as PP-1053 did; see PP-1055), not with the npm 10.9.9 that
  the mise-pinned Node bundles, so the diff carries no unrelated changes
  such as stripped `libc` fields:
  `npx -y npm@11.21.3 update --package-lock-only es-toolkit` for
  `es-toolkit`, then, after rewriting the override,
  `npx -y npm@11.21.3 install --package-lock-only`. If PP-1055 has landed
  on `main` when the lock is written, use the npm (and any Node) it pins
  instead. If it lands before this item merges, rewrite the lock with that
  npm after rebasing and re-run every acceptance criterion against the
  rebased `main` (see Dependencies).
- Not suppress any advisory: `docs-site/audit-ignores.toml` is unchanged.
- Not run `npm audit fix`, `mise run docs:audit:fix`, or `npm update`
  across the whole tree.
- Not move any direct dependency (`astro`, `@astrojs/starlight`,
  `rehype-mermaid` and the rest) or `svgo`, `mermaid` or
  `mermaid-isomorphic`.
- Keep the built site unchanged from `main`, as the page-comparison
  criterion defines it. This comparison is "the page comparison" the
  re-scope triggers refer to.
- Show that svgo's `css-select` matching, the code the `css-select`
  override affects, behaves the same with the fix as on `main`.

## Acceptance Criteria

- [x] Given the fix is applied, when `mise run docs:audit:check` runs, then
  it exits 0 and its output names none of GHSA-42h4-gpjh-8xhf,
  GHSA-67qx-9g9r-35qr and GHSA-mc5p-3gj7-h877.
- [x] Given the fix is applied, when `npm ls es-toolkit` runs inside
  `docs-site/`, then it exits 0, marks no entry `invalid` or `missing`, and
  every listed `es-toolkit` is 1.53.1 or later.
- [x] Given the fix is applied, when `npm ls domutils` runs inside
  `docs-site/`, then it exits 0, marks no entry `invalid` or `missing`
  (entries marked `overridden` are expected), and every listed `domutils`
  is 4.1.0 or later and none is 3.x.
- [x] Given the fix is applied, when the `docs-site/audit-ignores.toml`
  diff against `main` is read, then it is empty.
- [x] Given the fix is applied, when the `docs-site/package.json` diff
  against `main` is read, then its only change is the flat `svgo` entry
  of `overrides` replaced, in place, by exactly
  `"svgo@4.1.0": { "css-select": "^7.0.0" }`.
- [x] Given the fix is applied, when the `docs-site/package-lock.json` diff
  against `main` is read, then the only entries added, removed or changed
  are `node_modules/es-toolkit`, the `css-select` entry that `svgo`
  resolves to, and packages that `npm ls <package>` shows are reached only
  through that `css-select` (run in the fix's tree for added or changed
  entries, in `main`'s for removed ones). Every other entry, including the
  `svgo` entry, every top-level key and every `libc` field, is unchanged.
- [x] Given the new lock is committed, when `npm ci` runs inside
  `docs-site/` with the mise-pinned Node 22.23.4 and its bundled npm
  10.9.9 (or the Node and npm PP-1055 pins, if it has landed), then it
  succeeds and leaves `docs-site/package-lock.json` byte-identical.
- [x] Given the fix is applied, when `mise run docs:check` runs, then it
  exits 0.
- [x] Given an SVG containing a `<style>` element with class, id,
  attribute and descendant selectors, each matching exactly one element
  (the default `inlineStyles` inlines only selectors matched once),
  when svgo's `optimize()` runs on it with the default preset in the fix's
  `docs-site/` tree and in `main`'s, then in `main`'s output each of the
  four targeted elements carries its selector's declarations (values
  possibly minified) as a `style` or presentation attribute and none of
  the four selectors remains in a `<style>` element, and the two outputs
  are byte-identical. The SVG and both outputs are recorded in
  the pull request description, together with whether the docs build
  passes any SVG through svgo.
  Met: the SVG, both outputs (sha1 `c363d59c…`) and the `optimize()`
  count (0 during the build) are recorded in the PR #328 description.
- [x] Given the site is built twice from the `main` revision the fix
  descends from (recorded in the pull request description, and rebuilt
  after any rebase) and once from the fix, when `diff -rq` compares the
  fix's `docs-site/dist/` tree with the first `main` build, then it
  reports no difference other than any that also appears between the two
  `main` builds. The site has no `*.svg` files and its Mermaid diagrams
  are `data:image/svg+xml` URIs inside `<img>` and `<source>` attributes,
  so this whole-file byte comparison is what covers the SVG output. Any
  other difference fails the criterion unless every page's visible text
  and Expressive Code blocks are still identical and the difference is
  traced to a named entry in the release notes of a moved package; each
  excused difference is listed in the pull request description.
  Met: `diff -rq` printed nothing, and the baseline revision
  (`ab1bde243c20`) is recorded in the PR #328 description.
- [x] Given the fix is applied, when the bare `mise run` default task runs,
  then it exits 0 end-to-end.
- [x] For the `docs:audit:check`, `docs:check` and bare `mise run`
  criteria: a failure caused only by an advisory not involving `domutils`
  or `es-toolkit`, or by a lane outside `docs-site/` that also fails on
  `main`, is recorded in the pull request description and does not count
  against this item.

## Open Questions

- None. The codebase research answered whether the fix changes the built
  site (it does not: the build loads none of the moved packages) and which
  `domutils` route meets the criteria (the `css-select` override; see
  Drafting Notes).

## Dependencies

- Blocked by: none. The patched releases (`es-toolkit@1.53.1`,
  `domutils@4.1.0`, `css-select@7.0.0`) are published.
- Blocks: every open pull request's `docs:check` CI lane, any change that
  must reach a green bare `mise run`, and PP-1027's pull request.
- External: the gate reads the live npm advisory feed, which has already
  added a third advisory since this item was first written, so a newly
  published advisory can fail `docs:audit:check` independently of this
  fix; re-run the audit and re-check the advisory list just before
  merging.
- Merge order: merge this before any other change to
  `docs-site/package.json` or `docs-site/package-lock.json`, so the
  lock-file diff stays minimal. PP-1055 is the exception: it may land
  first, and the diff criteria are then judged against the rebased
  `main`. After this item merges, blocked pull requests (PP-1027's among
  them) rebase onto it, and any open Dependabot `docs-site` lock pull
  request is recreated; each must still resolve `domutils` >=4.1.0 and
  `es-toolkit` >=1.53.1. These are expectations on those pull requests,
  outside this item's definition of done.
- PP-1055 (which pins the npm that writes the docs lock): this item does
  not wait for it. If PP-1055 is on `main` when the lock is written, write
  the lock with the npm it pins instead of `npx -y npm@11.21.3`. If it
  lands later but before this item merges, rewrite the lock with that npm
  after rebasing and re-run every acceptance criterion against the
  rebased `main`. Either way, check the `npm ci` criterion with the Node
  and npm it pins; any Node it pins must also meet the `>=20.19.0` floor
  of `css-select` 7 and `domutils` 4.
- Upstream: the `css-select` override is a workaround for `svgo@4.1.0`
  declaring `css-select ^6.0.0`. Removing or revisiting it is PP-1061,
  triggered once a released `svgo` declares a `css-select` range other
  than `^6`. If that release is a 4.x, removing the override is a pure
  deletion; a new `svgo` major makes it an `svgo` upgrade instead.
  PP-1061's trigger is a periodic `npm view svgo dependencies` check,
  since Dependabot raises no version updates for a transitive `svgo`.
  Because the override is scoped to `svgo@4.1.0`, a locked `svgo` that
  moves while still declaring `css-select ^6` makes the override lapse
  and the docs audit fail on `domutils`, which also prompts PP-1061.
- Dependabot: if it opens a security pull request for `es-toolkit` while
  this item is in progress, close it in favour of this item, which
  writes the same lock entry with npm 11.21.3 (or the npm PP-1055 pins).

## Assumptions

- The docs build keeps not invoking svgo (no `svgOptimizer` is
  configured) and keeps rendering Mermaid from its self-contained bundle,
  so neither change alters what the site renders. The page comparison
  checks this.
- `es-toolkit` 1.53.1+ is a drop-in replacement for 1.49.0 for mermaid's
  use of `es-toolkit/compat`, being a minor release within mermaid's
  declared range.
- Re-scope triggers, which stop the work rather than widen the fix:
  - If the `es-toolkit` update, applied on its own, breaks the build or
    fails the page comparison, stop and re-scope. The same holds for a
    failure that appears only with both changes together.
  - If the `css-select` override, applied on its own, breaks the build,
    fails the svgo check, the page comparison or the lock-diff criterion,
    or leaves `npm ls domutils` marking an entry `invalid` or `missing`,
    stop and re-scope the whole item. The `es-toolkit` update is not
    landed on its own: the gate stays red without the `domutils` fix, so
    it would unblock nothing.
  - If the fix needs a direct dependency, `svgo`, `mermaid` or
    `mermaid-isomorphic` to move, stop and re-scope.

## Technical Notes

- es-toolkit, inside `docs-site/`:
  `npx -y npm@11.21.3 update --package-lock-only es-toolkit`. Expected lock
  move: `es-toolkit` 1.49.0 → 1.54.0 (or the newest in-range release at the
  time), whose entry also gains es-toolkit's own published `workspaces`
  metadata.
- domutils: replace the flat `svgo` override with
  `"svgo@4.1.0": { "css-select": "^7.0.0" }`, then run
  `npx -y npm@11.21.3 install --package-lock-only` inside `docs-site/`.
  The research's run moved `css-select` 6.0.0 → 7.0.0, `domutils` 3.2.2 →
  4.1.2, `dom-serializer` 2.0.0 → 3.2.0, `domhandler` 5.0.3 → 6.0.1 and
  `domelementtype` 2.3.0 → 3.0.0 at the top level; nested `boolbase@2.0.0`,
  `css-what@8.1.0` and `nth-check@3.0.1` under `css-select`; and removed
  `dom-serializer/node_modules/entities@4.5.0`. The top-level `boolbase`,
  `css-what` and `nth-check` stay for `svgo` and `hast-util-select`.
- The svgo check can be a short Node ES module run from inside each
  `docs-site/` tree: `import { optimize } from "svgo"`, applied to a fixed
  SVG with a `<style>` block, its output written to a file and compared
  between the two trees. Whether the docs build passes any SVG through
  svgo is found by counting `optimize()` calls during one build, with a
  temporary log line in the installed svgo.
- The lock-writing commands in these notes use npm 11.21.3; the npm PP-1055
  pins replaces it when the Requirements' PP-1055 condition applies.
- `docs:audit:check` depends on `deps:install:docs`, so it runs `npm ci`
  against the committed lock first; the lock is what must change.
- The page comparison builds the baseline `main` revision in a sibling jj
  workspace, as PP-1053's plan did. If `diff -rq` reports a difference the
  control does not share, the research's extended `compare_sites.py`
  (never committed; its additions are described in the PP-1060 research
  document, on top of PP-1053's) checks the visible text and code blocks.
- A lock-only `npm audit --package-lock-only --json` on `main` reproduces
  the gate's input without installing anything.

## Drafting Notes

- Classified as a bug rather than a task because a previously green gate
  now fails on unchanged code and blocks the definition of done, as
  PP-1053 was.
- Priority high because it fails every pull request's CI, the bare
  `mise run` and PP-1027's pull request, not because any advisory is
  reachable: the build loads neither `domutils` nor the installed
  `es-toolkit`.
- The advisories are captured in one item because they fail the same gate
  on the same day and land in the same lock file, and no single fix turns
  the gate green; a re-scope covers them all rather than splitting them.
- Allowed a `package.json` `overrides` change because no in-range update
  reaches a patched `domutils`; this is the "strictly needed" exception,
  not a widening of PP-1053's approach.
- Chose the `css-select ^7` override over a standalone
  `"domutils": "^4.1.0"` override. The item first preferred the
  standalone override, with the `css-select` route as a fallback if it
  failed. The research found that its lock change cannot meet the
  criterion as written: `dom-serializer@2.0.0`'s only dependent is
  `domutils@3.2.2`, so npm prunes it and moves the top-level
  `dom-serializer` to 3.2.0 rather than nesting it under `domutils`. The
  item's own rule therefore sent the fix to the fallback, which passes
  every check. It is also the better tree: `css-select@7` is built for
  `domutils@4`, so every package resolves inside its declared ranges
  (the standalone override forces `domutils@4` under a `css-select@6`
  that declares `^3.2.2`), and it is the tree a future 4.x `svgo`
  declaring `css-select ^7` would resolve, so removing the override then
  is a pure deletion. The cost is a larger lock change, with four packages
  in the chain moving a major each.
- Scoped the `css-select` override to `svgo@4.1.0` in review, in place of
  the nested `"svgo": { ".": "^4.1.0", "css-select": "^7.0.0" }` form
  first implemented, so it cannot outlive the `svgo` it was written for.
  npm ignores a scoped key that sits beside a flat `svgo` key, so the
  flat key went; `astro`'s own `svgo ^4.1.0` keeps the floor. The lock is
  byte-identical to the nested form's.
- Added GHSA-67qx-9g9r-35qr when the research found it blocking `main`;
  the same `domutils` move fixes it.
- Left the moderate `css-what` and `domutils` advisories out of scope:
  they do not fail the gate.
- Left without a parent, as PP-1053 was.

## References

- Advisories: https://github.com/advisories/GHSA-42h4-gpjh-8xhf,
  https://github.com/advisories/GHSA-67qx-9g9r-35qr,
  https://github.com/advisories/GHSA-mc5p-3gj7-h877
- Research:
  `meta/research/codebase/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md`
- Prior fix: `meta/work/PP-1053-the-parse5-advisory-fails-the-docs-audit.md`,
  `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`,
  `meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
  (source of the page-comparison script)
- Audit gate: `mise.toml` (`docs:audit:check`, `docs:check`),
  `tasks/shared/npm_audit.py`, `docs-site/audit-ignores.toml`
- Related: PP-1053 (the parse5 advisory), PP-1055 (the npm that writes the
  docs lock), PP-1027 (blocked pull request)
