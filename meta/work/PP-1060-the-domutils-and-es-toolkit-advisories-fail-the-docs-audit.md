---
type: "work-item"
id: "PP-1060"
external_id: "PP-1060"
aliases: ["draft-84tk92"]
title: "The domutils and es-toolkit advisories fail the docs audit"
date: "2026-12-22T21:17:04+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "high"
relates_to: ["work-item:PP-1053", "work-item:PP-1055", "work-item:PP-1027"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "bug"]
last_updated: "2026-12-22T21:29:55+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1060: The domutils and es-toolkit advisories fail the docs audit

**Kind**: Bug
**Status**: Ready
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
svgo never calls into `domutils` at build time. That is unverified; the
svgo check, the build and the page comparison in the Acceptance Criteria
test it. The repository's mise-pinned Node 22.23.4 meets the `>=20.19.0`
floor, and both CI and local runs build the docs site with that Node.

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
  `docs-site/package.json`, alongside the existing targeted overrides.
  In the lock it moves `domutils` and adds only the `domhandler`,
  `dom-serializer` and `domelementtype` versions it requires, at
  `node_modules/domutils/node_modules/`; `package.json` gains no entry for
  those three.
  The `domutils` override counts as failing if, with it applied on its
  own, the build, the svgo check, the page comparison or the lock-diff
  criterion fails, or `npm ls domutils` marks an entry `invalid` or
  `missing`. A failure on the combined fix is attributed by re-running the
  failing check with each change applied on its own, and the result is
  recorded in the pull request description. A failure that follows
  `es-toolkit` alone, or that appears only with both changes together, is
  a re-scope trigger (see Assumptions), not an override failure. An svgo
  check whose control does not hold in `main`'s tree means the test SVG is
  unsuitable: fix the SVG and re-run, rather than count it as a failure.
  Only if the `domutils` override fails, replace it with the fallback:
  move `css-select` to `^7.0.0` under `svgo` by rewriting the existing
  flat `"svgo": "^4.1.0"` override into the nested
  `"svgo": { ".": "^4.1.0", "css-select": "^7.0.0" }` form, so `svgo`
  itself still resolves to 4.1.0, and drop the `domutils` override. The
  fallback's lock change is not predicted entry by entry. It is bounded by
  the lock-diff criterion: besides `es-toolkit`, only the `css-select`
  entry `svgo` resolves to and packages reached only through it may
  change, be added or be removed. `css-select@6.0.0` and `domutils@3.2.2`
  are reached only that way, so they may move or go. The fallback cures
  the failure when the same checks pass with it in place, and must be
  justified in the pull request description.
- Write the lock with the explicitly versioned npm 11.21.3 inside
  `docs-site/` (as PP-1053 did; see PP-1055), not with the npm 10.9.9 that
  the mise-pinned Node bundles, so the diff carries no unrelated changes
  such as stripped `libc` fields:
  `npx -y npm@11.21.3 update --package-lock-only es-toolkit` for
  `es-toolkit`, then, after adding the override,
  `npx -y npm@11.21.3 install --package-lock-only` for `domutils` (or the
  fallback). If PP-1055 has landed on `main` when the lock is written, use
  the npm (and any Node) it pins instead. If it lands before this item
  merges, rewrite the lock with that npm after rebasing and re-run every
  acceptance criterion against the rebased `main` (see Dependencies).
- Not suppress either advisory: `docs-site/audit-ignores.toml` is unchanged.
- Not run `npm audit fix`, `mise run docs:audit:fix`, or `npm update`
  across the whole tree.
- Not move any direct dependency (`astro`, `@astrojs/starlight`,
  `rehype-mermaid` and the rest) or `svgo`, `mermaid` or
  `mermaid-isomorphic`.
- Keep the built site unchanged from `main`, as the page-comparison
  criterion defines it: the same HTML files, the same visible text on each
  page, the same code blocks and the same SVG output. This comparison is
  "the page comparison" the fallback and the re-scope triggers refer to.
- Show that svgo's `css-select` matching, the code the `domutils`
  override affects, behaves the same with the fix as on `main`.

## Acceptance Criteria

- [ ] Given the fix is applied, when `mise run docs:audit:check` runs, then
  it exits 0 and its output names neither GHSA-42h4-gpjh-8xhf nor
  GHSA-mc5p-3gj7-h877.
- [ ] Given the fix is applied, when `npm ls es-toolkit` runs inside
  `docs-site/`, then it exits 0, marks no entry `invalid` or `missing`, and
  every listed `es-toolkit` is 1.53.1 or later.
- [ ] Given the fix is applied, when `npm ls domutils` runs inside
  `docs-site/`, then it exits 0, marks no entry `invalid` or `missing`
  (entries marked `overridden` are expected), and every listed `domutils`
  is 4.1.0 or later and none is 3.x.
- [ ] Given the fix is applied, when the `docs-site/audit-ignores.toml`
  diff against `main` is read, then it is empty.
- [ ] Given the fix is applied, when the `docs-site/package.json` diff
  against `main` is read, then it makes exactly one change to `overrides`
  and nothing else: on the preferred path, one added
  `"domutils": "^4.1.0"` entry; under the fallback, the `svgo` entry
  rewritten to exactly `{ ".": "^4.1.0", "css-select": "^7.0.0" }`, with
  the justification recorded in the pull request description.
- [ ] Given the fix is applied, when the `docs-site/package-lock.json` diff
  against `main` is read, then on the preferred path the only entries
  added, removed or changed are `node_modules/es-toolkit`,
  `node_modules/domutils` and
  `node_modules/domutils/node_modules/{domhandler,dom-serializer,domelementtype}`;
  under the fallback they are `node_modules/es-toolkit`, the `css-select`
  entry that `svgo` resolves to, and packages that `npm ls <package>` shows are
  reached only through that `css-select` (run in the fix's tree for added
  or changed entries, in `main`'s for removed ones). Every other entry,
  including the top-level `domhandler`, `dom-serializer` and
  `domelementtype` and every `libc` field, is unchanged.
- [ ] Given the new lock is committed, when `npm ci` runs inside
  `docs-site/` with the mise-pinned Node 22.23.4 and its bundled npm
  10.9.9 (or the Node and npm PP-1055 pins, if it has landed), then it
  succeeds and leaves `docs-site/package-lock.json` byte-identical.
- [ ] Given the fix is applied, when `mise run docs:check` runs, then it
  exits 0.
- [ ] Given an SVG containing a `<style>` element with class, id,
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
- [ ] Given the site is built twice from the `main` revision the fix
  descends from (recorded in the pull request description, and rebuilt
  after any rebase) and once from the fix, when the fix's
  `docs-site/dist/` tree is compared with the first `main` build (as in
  PP-1053's plan), then both contain the same set of
  `*.html` files; each file's visible text (`<script>` and `<style>`
  contents dropped, each HTML tag replaced by a space, entities decoded,
  whitespace collapsed) is identical in both builds; each file holds the
  same number of Expressive Code blocks (elements with the
  `expressive-code` class) with identical visible text; after
  content-hashed asset names are normalised, every `*.svg` file and every
  inline `<svg>` element is byte-identical, except for differences that
  also appear between the two `main` builds; and every other difference
  either also appears between the two `main` builds or is traced to a
  named entry in the release notes of a moved package. Every excused
  difference is listed in the pull request description, with the `main`
  builds' matching difference or the release-note entry.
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
  build, the svgo check and the page comparison answer it; the
  Requirements and Assumptions say what happens if any of them fails.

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
  and npm it pins; any Node it pins must also meet `domutils` 4's
  `>=20.19.0` floor.
- Upstream: the `domutils` override (or the `css-select` fallback) is a
  workaround for `svgo@4.1.0` declaring `css-select ^6.0.0`. Once a
  released `svgo` declares `css-select ^7`, the override becomes
  unnecessary. Removing it is follow-up work, captured as a new work item
  at the end of this item's implementation, with its ID recorded in the
  pull request description. Its trigger is a periodic
  `npm view svgo dependencies` check, since Dependabot raises no version
  updates for a transitive `svgo`.
- Dependabot: if it opens a security pull request for `es-toolkit` while
  this item is in progress, close it in favour of this item, which
  writes the same lock entry with npm 11.21.3 (or the npm PP-1055 pins).

## Assumptions

- svgo never calls into `domutils` through `css-select` at build time,
  because it always supplies its own adapter, so forcing `domutils` 4
  under `css-select@6.0.0` (which declares `^3.2.2`) does not change what
  the site renders.
- `es-toolkit` 1.53.1+ is a drop-in replacement for 1.49.0 for mermaid's
  use of `es-toolkit/compat`, being a minor release within mermaid's
  declared range.
- Re-scope triggers, which stop the work rather than widen the fix:
  - If the `es-toolkit` update, applied on its own, breaks the build or
    fails the page comparison, stop and re-scope; the `css-select`
    fallback does not apply to it. The same holds for a failure that
    appears only with both changes together.
  - If the `domutils` override fails (as the Requirements define it) and
    the `css-select` fallback does
    not cure it, or if npm cannot apply either without moving packages
    outside the allowed set, stop and re-scope the whole item. The
    `es-toolkit` update is not landed on its own: the gate stays red
    without the `domutils` fix, so it would unblock nothing.
  - If the fix needs a direct dependency, `svgo`, `mermaid` or
    `mermaid-isomorphic` to move, stop and re-scope.

## Technical Notes

- es-toolkit, inside `docs-site/`:
  `npx -y npm@11.21.3 update --package-lock-only es-toolkit`. Expected lock
  move: `es-toolkit` 1.49.0 → 1.54.0 (or the newest in-range release at the
  time).
- domutils: add `"domutils": "^4.1.0"` to `overrides`, then run
  `npx -y npm@11.21.3 install --package-lock-only` inside `docs-site/`.
  Expected: `domutils` 3.2.2 → 4.1.2, with
  `domhandler@6`, `dom-serializer@3` and `domelementtype@3` nested under
  `node_modules/domutils/` (`dom-serializer@3` needs `entities ^9.0.0`,
  which the top-level `entities@9.0.0` already satisfies); the top-level
  `domhandler@5.0.3`, `dom-serializer@2.0.0` and `domelementtype@2.3.0`
  stay for their other dependents.
- Fallback: a nested override `"svgo": { "css-select": "^7.0.0" }` cannot
  sit alongside the existing flat `"svgo": "^4.1.0"` override as written;
  it would need the `"svgo": { ".": "^4.1.0", "css-select": "^7.0.0" }`
  form. Since `css-select@6.0.0` and `domutils@3.2.2` have no dependents
  besides `svgo`'s chain, npm may move them at the top level rather than
  nest new copies; either shape is acceptable if the lock-diff criterion
  holds. If npm changes an entry that something outside that chain also
  uses, that is a re-scope trigger.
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
- The page comparison can reuse the throwaway `compare_sites.py` approach
  from PP-1053, building the baseline `main` revision in a sibling jj
  workspace. The script was never committed; its source is in PP-1053's
  research document, section "Comparing two builds with tools the repo
  already has". It needs extending with the SVG check.
- A lock-only `npm audit --package-lock-only --json` on `main` reproduces
  the gate's input without installing anything.

## Drafting Notes

- Classified as a bug rather than a task because a previously green gate
  now fails on unchanged code and blocks the definition of done, as
  PP-1053 was.
- Priority high because it fails every pull request's CI, the bare
  `mise run` and PP-1027's pull request, not because either advisory is
  likely reachable: svgo appears not to call `domutils` in its selector
  matching (an assumption this item tests), and mermaid renders only the
  site's own diagrams at build time.
- Both advisories are captured in one item because they fail the same gate
  on the same day and land in the same lock file, and neither fix alone
  turns the gate green; a re-scope covers both rather than splitting them.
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
  `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`,
  `meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
  (source of the page-comparison script)
- Audit gate: `mise.toml` (`docs:audit:check`, `docs:check`),
  `tasks/shared/npm_audit.py`, `docs-site/audit-ignores.toml`
- Related: PP-1053 (the parse5 advisory), PP-1055 (the npm that writes the
  docs lock), PP-1027 (blocked pull request)
