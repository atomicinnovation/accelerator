---
type: "pr-description"
id: "328"
title: "[PP-1060] Move domutils and es-toolkit to patched releases to clear the docs audit"
date: "2026-12-22T22:22:30+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1060"
parent: "work-item:PP-1060"
relates_to: ["work-item:PP-1053", "work-item:PP-1055", "work-item:PP-1027", "work-item:PP-1061"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/328"
pr_number: 328
tags: []
revision: "57b6e0992acd043081658d912e05cf5197011443"
repository: "accelerator"
last_updated: "2026-12-22T22:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1060] Move domutils and es-toolkit to patched releases to clear the docs audit

## Summary

`mise run docs:audit:check` fails on every branch because npm audit
reports three high-severity advisories against packages already locked
on `main`: two in `domutils` and one in `es-toolkit`. This PR moves
`es-toolkit` to 1.54.0 with a lock-only update, and moves the
`css-select` under `svgo` to 7.0.0 (and with it `domutils` to 4.1.2)
through a `css-select` override scoped to `svgo@4.1.0`. No advisory is ignored, and the built
docs site is byte-identical to `main`'s.

## The advisories

| Advisory | Package | Affected | Patched | `main` | This PR |
| --- | --- | --- | --- | --- | --- |
| [GHSA-42h4-gpjh-8xhf](https://github.com/advisories/GHSA-42h4-gpjh-8xhf) (high) | `domutils` | `>=1.3.0 <=4.0.2` | `>=4.1.0` | 3.2.2 | **4.1.2** |
| [GHSA-67qx-9g9r-35qr](https://github.com/advisories/GHSA-67qx-9g9r-35qr) (high) | `domutils` | `>=2.8.0 <=4.0.2` | `>=4.1.0` | 3.2.2 | **4.1.2** |
| [GHSA-mc5p-3gj7-h877](https://github.com/advisories/GHSA-mc5p-3gj7-h877) (high) | `es-toolkit` | `>=1.26.0 <1.53.1` | `>=1.53.1` | 1.49.0 | **1.54.0** |

- GHSA-42h4-gpjh-8xhf: excessive CPU use in `removeSubsets()` on deeply
  nested or wide documents.
- GHSA-67qx-9g9r-35qr: nested feed items multiply media objects in
  `getFeed()`. It was published after the work item was first written.
- GHSA-mc5p-3gj7-h877: the `compat` `template` function compiles
  attacker-controlled options into executable source.

Each package now has one installed copy (`npm ls domutils es-toolkit`):

```
├─┬ astro@7.4.13
│ └─┬ svgo@4.1.0 overridden
│   └─┬ css-select@7.0.0 overridden
│     └── domutils@4.1.2
└─┬ rehype-mermaid@3.0.0
  └─┬ mermaid-isomorphic@3.1.0
    └─┬ mermaid@11.17.2
      └── es-toolkit@1.54.0
```

## Changes

### Manifest (`docs-site/package.json`)

The only change replaces the existing flat `svgo` override with a
`css-select` override scoped to `svgo@4.1.0`:

```diff
     "devalue": "^5.9.3",
-    "svgo": "^4.1.0",
+    "svgo@4.1.0": {
+      "css-select": "^7.0.0"
+    },
     "js-yaml": "^4.3.2",
```

`svgo` itself still resolves to 4.1.0: its only dependent,
`astro@7.4.13`, declares `svgo ^4.1.0`, so the flat override's floor is
kept by `astro`'s own range. npm does not honour a scoped `svgo@4.1.0` key
alongside a flat `svgo` key (the flat one wins and `domutils` falls back
to 3.2.2), so the flat key goes. There is no `domutils` override and no
entry for any other package.

**Why the `css-select` override (D1).** No patched 3.x `domutils` exists, and
upstream has not moved within the locked ranges: `svgo@4.1.0` (the
newest) declares `css-select ^6.0.0`, and `css-select@6.0.0` (the newest
6.x) declares `domutils ^3.2.2`. Only `css-select@7.0.0` is built for
`domutils` 4 (it declares `domutils ^4.0.2`). A standalone
`"domutils": "^4.1.0"` override could not meet the lock criterion: it
cannot keep the lock change to `domutils` alone. `dom-serializer@2.0.0`'s
only dependent is `domutils@3.2.2`, so npm prunes it and moves the
top-level `dom-serializer` to 3.2.0 too. It would also force `domutils@4` under a `css-select@6` that
declares `^3.2.2`. Overriding `css-select` beneath `svgo` keeps the tree
coherent.

**Why scoped to `svgo@4.1.0`.** The override applies only to the version
it was written for. Once the locked `svgo` moves, it stops applying and
`css-select` resolves to whatever that `svgo` declares. If that is still
`^6`, `domutils` falls back to 3.2.2 and the docs audit fails, forcing
the revisit PP-1061 tracks instead of silently forcing `css-select ^7`
under a release that never asked for it. Once a released `svgo` declares
a `css-select` range other than `^6`, removing the override is a pure
deletion only if that release is a 4.x; a new `svgo` major makes it an
`svgo` upgrade instead (PP-1061).

### Lock (`docs-site/package-lock.json`)

| Entry | Change | Published | Publisher (npm maintainers) |
| --- | --- | --- | --- |
| `es-toolkit` | 1.49.0 → 1.54.0 | 2026-12-11 | GitHub Actions (`toss-build-bot`, `raon0211`, `toss-public`) |
| `css-select` (under `svgo`) | 6.0.0 → 7.0.0 | 2026-03-22 | GitHub Actions (`fb55`) |
| `domutils` | 3.2.2 → 4.1.2 | 2026-12-04 | GitHub Actions (`fb55`) |
| `dom-serializer` | 2.0.0 → 3.2.0 | 2026-12-03 | GitHub Actions (`fb55`) |
| `domhandler` | 5.0.3 → 6.0.1 | 2026-03-17 | GitHub Actions (`fb55`) |
| `domelementtype` | 2.3.0 → 3.0.0 | 2026-03-17 | GitHub Actions (`fb55`) |
| `css-select/node_modules/boolbase` | added 2.0.0 | 2026-03-17 | GitHub Actions (`fb55`) |
| `css-select/node_modules/css-what` | added 8.1.0 | 2026-12-02 | GitHub Actions (`fb55`) |
| `css-select/node_modules/nth-check` | added 3.0.1 | 2026-03-17 | GitHub Actions (`fb55`) |
| `dom-serializer/node_modules/entities` | removed 4.5.0 | – | – |

- `es-toolkit` 1.54.0 is the in-range `latest` within the `^1.45.1` that
  `mermaid@11.17.2` declares; each `css-select`-chain version is its
  package's `latest`.
- Every moved or added `css-select`-chain package declares
  `engines.node >=20.19.0` and is ESM-only. The mise-pinned Node 22.23.4
  meets the floor, and `svgo`'s CommonJS entry loads the chain through
  `require(esm)`.
- Nothing else in the lock changes: `svgo` stays 4.1.0, the top-level
  `boolbase@1.0.0`, `css-what@7.0.0` and `nth-check@2.1.1` are unchanged,
  and so are every `libc` field and every top-level key. Apart from
  `es-toolkit`, each changed or added version is reached only beneath
  `svgo@4.1.0 → css-select@7.0.0`.
- The lock was written with npm 11.21.3, as the committed lock was. `npm
  ci` with the pinned Node 22.23.4 / npm 10.9.9 accepts it and leaves it
  byte-identical.

### Audit ignores (`docs-site/audit-ignores.toml`)

Unchanged (`ignore = []`).

## Built-site comparison against `main`

- **Baseline revision**: `ab1bde243c2010f0df032aa54b1d49dd4195cee2`
  (`main@origin`; still `main@origin` when this PR was raised).
- **Control**: `main` built twice (120 pages each); `diff -rq` between
  the two builds printed nothing.
- **This PR**: `diff -rq <main build> docs-site/dist` printed nothing,
  after the `es-toolkit` move and again after the `css-select` move. The
  built site is byte-identical to `main`'s, so no difference needs
  excusing. The site has no `*.svg` files and its Mermaid diagrams are
  `data:image/svg+xml` URIs inside HTML attributes, so this whole-file
  comparison covers the SVG output too.
- **Why it is identical**: the docs build loads none of `svgo`,
  `css-select`, `domutils` or `es-toolkit`. Astro calls svgo only when an
  `svgOptimizer` is configured, and `docs-site/astro.config.mjs`
  configures none. Mermaid renders in Chromium from
  `mermaid/dist/mermaid.js`, which inlines its own `es-toolkit`.

## The svgo `inlineStyles` check

svgo's `inlineStyles` plugin is the code that matches selectors through
`css-select`, so `optimize()` with the default preset was run in
`main`'s tree and in this PR's on an SVG whose `<style>` has a class, an
id, an attribute and a descendant selector, each matching exactly one
element.

Input:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40">
  <style>
    .alpha { fill: #ff0000; }
    #beta { stroke: #0000ff; stroke-width: 2px; }
    [data-kind="gamma"] { opacity: 0.5; }
    g.delta rect { fill: #00ff00; }
  </style>
  <rect class="alpha" x="0" y="0" width="10" height="10"/>
  <rect id="beta" x="20" y="0" width="10" height="10"/>
  <circle data-kind="gamma" cx="45" cy="5" r="5"/>
  <g class="delta">
    <rect x="60" y="0" width="10" height="10"/>
  </g>
  <rect x="80" y="0" width="10" height="10"/>
</svg>
```

Output from `main`'s tree (`css-select@6.0.0`, `domutils@3.2.2`):

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40"><path d="M0 0h10v10H0z" style="fill:red"/><path d="M20 0h10v10H20z" style="stroke:#00f;stroke-width:2px"/><circle cx="45" cy="5" r="5" data-kind="gamma" style="opacity:.5"/><path d="M60 0h10v10H60z" class="delta" style="fill:#0f0"/><path d="M80 0h10v10H80z"/></svg>
```

Output from this PR's tree (`css-select@7.0.0`, `domutils@4.1.2`):

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40"><path d="M0 0h10v10H0z" style="fill:red"/><path d="M20 0h10v10H20z" style="stroke:#00f;stroke-width:2px"/><circle cx="45" cy="5" r="5" data-kind="gamma" style="opacity:.5"/><path d="M60 0h10v10H60z" class="delta" style="fill:#0f0"/><path d="M80 0h10v10H80z"/></svg>
```

- Both outputs are byte-identical (`cmp`), sha1
  `c363d59c8953bab0fe2175012103123195318f07`.
- In `main`'s output all four declarations are inlined as `style` and no
  `<style>` element is left (`collapseGroups` moved `class="delta"` onto
  the path).
- **`optimize()` count**: with `optimize()` instrumented, the check above
  (the positive control) logged **1** call, and a full `docs:build` (120
  pages) logged **0**. The docs build passes no SVG through svgo. The
  instrumented module was restored with `npm ci`, leaving the lock
  unchanged.

## Testing

- [x] `mise run docs:audit:check` exits 0, naming none of the three
  advisories. Re-run against the live feed just before this PR was
  pushed (2026-12-22): exit 0.
- [x] `npm --prefix docs-site audit --json`, re-run at the same time: 0
  critical, 0 high, 8 moderate, 3 low, with no `domutils`, `css-select`
  or `es-toolkit` entry. The remaining moderates (`css-what`
  GHSA-4x64-245j-54h4, GHSA-2xp8-p559-r942 and GHSA-9j36-46c5-8qff, and
  the packages rated moderate through it) and the low `katex`
  GHSA-238p-pmpm-9mq7 are below the gate's threshold, predate this change
  and are out of scope.
- [x] `npm ls es-toolkit` and `npm ls domutils` exit 0 with no `invalid`
  or `missing` entry. `npm ls --all` exits 0 in both `main`'s tree and
  this PR's, with the same lines.
- [x] The `package.json` and lock diffs were checked against `main`'s by
  throwaway scripts, each first shown failing on a bad input.
- [x] `npm ci` with the pinned Node 22.23.4 / npm 10.9.9 leaves the lock
  byte-identical.
- [x] The scoped override writes a lock byte-identical to the nested
  `"svgo": { ".": "^4.1.0", "css-select": "^7.0.0" }` form it replaced,
  and `npm ls --all` prints the same lines for both.
- [x] The scoped override lapses: with its key pointed at an `svgo`
  version that is not installed, npm resolves `css-select@6.0.0` and
  `domutils@3.2.2` beneath `svgo`, and `npm audit` reports both
  `domutils` highs.
- [x] `mise run docs:check` and `mise run check` exit 0.
- [x] The bare `mise run`, after deleting `docs-site/dist`, exited 0 end
  to end on the first attempt in 678 s, with no flaky test re-run, on the
  nested-override revision. After the override was scoped,
  `mise run docs:audit:check`, `mise run check` and the built-site
  comparison were re-run.

**Failures that do not count against this PR**: none.

## Context

- Work item:
  [`meta/work/PP-1060-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit.md`](https://github.com/atomicinnovation/accelerator/blob/main/meta/work/PP-1060-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit.md)
- Plan:
  [`meta/plans/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md`](https://github.com/atomicinnovation/accelerator/blob/main/meta/plans/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md)
- Research:
  [`meta/research/codebase/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md`](https://github.com/atomicinnovation/accelerator/blob/main/meta/research/codebase/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md)
- Validation:
  [`meta/validations/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories-validation.md`](https://github.com/atomicinnovation/accelerator/blob/main/meta/validations/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories-validation.md)

### Follow-ups

- [PP-1061](https://github.com/atomicinnovation/accelerator/blob/main/meta/work/PP-1061-remove-the-svgo-css-select-override-once-svgo-moves-to-css.md):
  remove or revisit the `svgo@4.1.0` `css-select` override once a
  released `svgo` declares a `css-select` range other than `^6`, or once
  the locked `svgo` moves and the override lapses.
- [PP-1055](https://github.com/atomicinnovation/accelerator/blob/main/meta/work/PP-1055-align-the-npm-that-writes-the-docs-lock-with-the-pinned.md):
  align the npm that writes `docs-site/package-lock.json` with the pinned
  toolchain, so the lock no longer has to be written with npm 11.21.3 by
  hand.

## Notes for Reviewers

- The product change is the 4-line `package.json` diff and the lock
  entries above. The rest of the diff is the work item, research, plan,
  reviews, validation, the PP-1061 follow-up and the Linear sync state.
- **Before merging**: re-run `mise run docs:audit:check` and
  `npm --prefix docs-site audit --json`. The advisory feed is live and
  added GHSA-67qx-9g9r-35qr after the work item was written.
- **After merging**:
  - Comment `@dependabot recreate` on any open `docs-site` lock PR, so it
    is rebuilt on the new lock; each must still resolve
    `domutils >=4.1.0` and `es-toolkit >=1.53.1`. Close any Dependabot
    `es-toolkit` security PR in favour of this change. None was open when
    this PR was raised.
  - Rebase the pull requests the failing audit blocked (PP-1027's among
    them) onto `main`, so their docs lane goes green.
