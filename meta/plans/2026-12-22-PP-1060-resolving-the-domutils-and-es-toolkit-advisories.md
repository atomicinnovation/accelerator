---
type: "plan"
id: "2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories"
title: "Resolving the domutils and es-toolkit Advisories Implementation Plan"
date: "2026-12-22T21:45:29+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1060"
parent: "work-item:PP-1060"
derived_from: ["codebase-research:2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories"]
relates_to: ["work-item:PP-1053", "work-item:PP-1055", "work-item:PP-1027"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "domutils", "es-toolkit", "css-select"]
revision: "d4b6d8d109b7a5e17af9a1340673e8466438246c"
repository: "accelerator"
last_updated: "2026-12-22T22:45:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Resolving the domutils and es-toolkit Advisories Implementation Plan

## Overview

`mise run docs:audit:check` fails on every branch because the `docs-site`
lock pins `domutils@3.2.2` (GHSA-42h4-gpjh-8xhf and GHSA-67qx-9g9r-35qr,
both high) and `es-toolkit@1.49.0` (GHSA-mc5p-3gj7-h877, high). The fix is
two dependency changes and no code: a lock-only update of `es-toolkit`
inside the range `mermaid` declares, and a nested `overrides` entry that
moves the `css-select` under `svgo` to `^7.0.0`, the release built for
`domutils` 4. The built site stays byte-identical to `main`'s, because the
docs build loads none of the moved packages.

## Current State Analysis

- `docs-site/package.json:21-33` holds the `overrides`; the flat
  `"svgo": "^4.1.0"` entry is at line 27.
- `docs-site/package-lock.json` locks `css-select@6.0.0` (line 3327),
  `dom-serializer@2.0.0` (4041), `domelementtype@2.3.0` (4067),
  `domhandler@5.0.3` (4079), `domutils@3.2.2` (4103), `es-toolkit@1.49.0`
  (4156) and `svgo@4.1.0` (7859). The lock was last written by npm 11 and
  carries `libc` fields that the pinned Node 22.23.4's bundled npm 10.9.9
  would strip.
- `docs-site/audit-ignores.toml` has `ignore = []`, so every high or
  critical advisory blocks.
- `docs:audit:check` (`mise.toml:154-157`, `tasks/docs.py:42-79`,
  `tasks/shared/npm_audit.py:38-96`) depends on `deps:install:docs`
  (`mise.toml:106`), so it runs `npm ci` against the committed lock and
  then `npm audit --json`. `docs:check` (`mise.toml:170-172`) is
  `docs:build`, `docs:generate:check` and `docs:audit:check`.
- `main@origin` is `ab1bde243c2010f0df032aa54b1d49dd4195cee2`. The
  research ran the gate's own functions over its `npm audit --json` and
  found exactly three blocking advisories, the three above.
- `docs-site/astro.config.mjs` configures no `svgOptimizer`, and renders
  Mermaid with `rehype-mermaid` `strategy: 'img-svg'` (line 22), which
  loads `mermaid/dist/mermaid.js`, a self-contained bundle with its own
  inlined `es-toolkit`, into Chromium.

## Desired End State

- `docs-site/package.json` differs from `main` only in the `svgo`
  override, rewritten to `{ ".": "^4.1.0", "css-select": "^7.0.0" }`.
- `docs-site/package-lock.json` differs from `main` only in
  `node_modules/es-toolkit` (1.49.0 → 1.54.0), the `css-select` entry
  `svgo` resolves to (6.0.0 → 7.0.0), and packages reached only through
  that `css-select`. The research's run gives `domutils` 3.2.2 → 4.1.2,
  `dom-serializer` 2.0.0 → 3.2.0, `domhandler` 5.0.3 → 6.0.1 and
  `domelementtype` 2.3.0 → 3.0.0 at the top level; nested
  `css-select/node_modules/{boolbase@2.0.0,css-what@8.1.0,nth-check@3.0.1}`
  added; `dom-serializer/node_modules/entities@4.5.0` removed. `svgo`
  stays 4.1.0 and every `libc` field and top-level key is unchanged.
  Every moved or added package declares `engines.node >=20.19.0` and is
  ESM-only; the pinned Node 22.23.4 meets that floor.
- `docs-site/audit-ignores.toml` is unchanged.
- `mise run docs:audit:check`, `mise run docs:check` and the bare
  `mise run` exit 0, and the fix's `docs-site/dist/` is byte-identical to
  `main`'s build.

### Key Discoveries:

- A standalone `"domutils": "^4.1.0"` override cannot give the minimal
  lock the item first predicted: `dom-serializer@2.0.0`'s only dependent
  is `domutils@3.2.2`, so npm prunes it and moves the top-level
  `dom-serializer` to 3.2.0 (research, "domutils: the preferred
  override"). See D1.
- svgo always passes its own adapter to `css-select`
  (`docs-site/node_modules/svgo/lib/xast.js:9-14`), and Astro calls svgo
  only with a configured `svgOptimizer`
  (`docs-site/node_modules/astro/dist/assets/svg/utils.js:27-35`). An
  instrumented build made 0 `optimize()` calls.
- The site has no `*.svg` files; its Mermaid diagrams are
  `data:image/svg+xml` URIs in `<img>`/`<source>` attributes on five
  pages, so only a whole-file comparison covers them. See D3.
- The gate's behaviour with an empty ignore list is already pinned by
  `tests/unit/tasks/test_docs_audit_check.py` and
  `tests/unit/tasks/test_npm_audit.py`; no Python changes, so no new unit
  test.
- `lastUpdated: true` in `docs-site/astro.config.mjs` reads VCS
  timestamps, so both builds come from jj workspaces, as in PP-1053.

## What We're NOT Doing

- No `"domutils"` override (see D1) and no other `overrides` entry.
- No entry in `docs-site/audit-ignores.toml`.
- No `npm audit fix`, `mise run docs:audit:fix` or whole-tree
  `npm update`.
- No move of any direct dependency, `svgo`, `mermaid` or
  `mermaid-isomorphic`.
- Nothing for the moderate `css-what` and `domutils` advisories or the
  low `katex` one, which do not block the gate.
- Nothing for the `es-toolkit@1.45.1` inlined in `mermaid/dist/mermaid.js`,
  which npm audit cannot see and which lacks the affected
  `compat/template`.
- No `svgOptimizer` and no pinning of npm in `mise.toml` (PP-1055).

## Implementation Approach

Two dependency changes, committed in order as two commits of one pull
request, then a verification phase:

1. the `es-toolkit` lock-only update;
2. the `css-select` override and the lock it produces.

Each change is driven by the gate going from red to less red to green:
before Phase 1 it names three advisories, after Phase 1 the two
`domutils` ones, after Phase 2 none.

The phases are not independently mergeable through CI, and the plan does
not pretend otherwise: the required `check-docs` job runs
`docs:audit:check`, which stays red until both changes are in. Phase 1
passes everything else and could merge alone only with the `domutils`
failure accepted; the work item says not to land it alone, since it
unblocks nothing. Phase 2 does not depend on Phase 1's content, but its
audit criterion holds only with Phase 1 in.

Lock writes use `npx -y npm@11.21.3` (D2), unless PP-1055 has landed on
`main@origin` when the phase starts, in which case use the npm (and Node)
it pins, and record that in the Decision Log.

### The comparison baseline

`main`'s build comes from a temporary jj workspace, a sibling of this one,
built from `main@origin` (never a local `main`). From this workspace:

```bash
jj git fetch
jj rebase -b @ -d main@origin
jj workspace add ../docs-advisories-baseline --name docs-advisories-baseline -r main@origin
cd ../docs-advisories-baseline && mise trust && mise run docs:build
cp -R docs-site/dist <scratch>/main-build-1
rm -rf docs-site/dist
mise run docs:build
```

`docs:build` is cached on the `sources` and `outputs` it declares in
`mise.toml`, so it is skipped when nothing in `sources` changed. Every
build that must run, here and in the instrumented build of Phase 2,
starts by deleting `docs-site/dist`; never `mise run --force`, which also
re-runs `npm ci`. Its log must show the pages being built.

Record the `main@origin` commit id the baseline was built from (the
*baseline revision*) in Phase 1. `<scratch>/main-build-1` is the first
`main` build; the baseline workspace's `docs-site/dist` after the second
`docs:build` is the control. The control holds when
`diff -rq <scratch>/main-build-1 ../docs-advisories-baseline/docs-site/dist`
prints nothing (the research found it does); otherwise record the
differences it prints, which are the only ones the fix may also show.

Before each comparison, confirm that the fix still descends from the
baseline revision (`jj log -r '<baseline revision> & ::@'` non-empty) and
that `jj diff --from <baseline revision> --to @ --stat` touches only
`docs-site/package.json`, `docs-site/package-lock.json` and `meta/`. If
`main@origin` has moved and the fix is rebased onto it, run
`jj new main@origin` in the baseline workspace, redo both builds and the
control, re-write the lock against the new base (Phase 1 and 2 commands),
and record the new baseline revision.

Any stop-and-report exit removes the baseline workspace as Phase 3 does,
unless the re-scope needs it, in which case the report says it was kept.

Write the base files once:

```bash
jj file show -r <baseline revision> docs-site/package-lock.json > <scratch>/base-lock.json
jj file show -r <baseline revision> docs-site/package.json > <scratch>/base-package.json
```

### Scratchpad checks

Three throwaway scripts live in the session scratchpad, never committed.
Each is shown red on a bad input before it is relied on.

- `compare_locks.py <base-lock> <fix-lock> <allowed-entry>...` loads both
  locks as JSON and fails, printing every violation, unless:
  - every top-level key other than `packages` is equal;
  - every `packages` entry not named as allowed is present in both and
    deep-equal (which covers every `libc` field);
  - every allowed entry present in the fix lock has `resolved` starting
    with `https://registry.npmjs.org/`, `integrity` starting with
    `sha512-`, and no `hasInstallScript`.

  On success it prints each allowed entry as `ADDED`, `REMOVED` or
  `CHANGED old -> new`, for the record. Red first: run it with
  `node_modules/es-toolkit` allowed against a scratch copy of the fix lock
  with one `libc` field deleted, one unrelated entry's `version` bumped,
  one unrelated entry added, one unrelated entry removed, the top-level
  `name` changed, and `node_modules/es-toolkit` given an off-registry
  `resolved`, a `sha1-` `integrity` and `"hasInstallScript": true`; it
  must exit non-zero naming all eight.
- `compare_manifests.py <base-package> <fix-package>` fails unless the two
  `package.json` files are equal as JSON except that
  `overrides.svgo` is `"^4.1.0"` in the base and exactly
  `{".": "^4.1.0", "css-select": "^7.0.0"}` in the fix, with the key order
  of `overrides` unchanged. Red first: scratch copies of the fix's
  `package.json` with an added `"domutils": "^4.1.0"` override, with
  `"css-select": "^6.0.0"`, with two `overrides` keys swapped, and with
  one `dependencies` version bumped must each fail, and so must the base file compared with itself.
- `svgo_check.mjs <input> <output>` is the research's four-line runner
  (`import { optimize } from "svgo"`, writing `optimize(input).data`),
  copied into each tree's `docs-site/`, run from there with the pinned
  Node and deleted straight after, with its input and outputs kept in
  `<scratch>`, on the research's `input.svg` (a `<style>` element with class,
  id, attribute and descendant selectors, each matching one element).
  Its control is `main`'s output: each of the four targeted elements
  carries its declarations as a `style` or presentation attribute and no
  `<style>` element keeps any of the four selectors. If that control fails
  in `main`'s tree, fix the SVG and re-run rather than count it against
  the fix.

Each phase ends, once its success criteria pass and the
`jj diff --from <baseline revision> --to @ --stat` scope check above
passes again, with `jj commit -m "<phase summary>"`, so every commit
boundary is a verified tree.

## Phase 1: Move es-toolkit to a patched release

### Overview

Update the lock's one `es-toolkit` entry within mermaid's `^1.45.1`, so
the gate no longer names GHSA-mc5p-3gj7-h877.

### Changes Required:

#### 1. docs-site lock

**File**: `docs-site/package-lock.json`
**Changes**: first confirm the red: `mise run docs:audit:check` fails
naming exactly GHSA-42h4-gpjh-8xhf, GHSA-67qx-9g9r-35qr and
GHSA-mc5p-3gj7-h877 (if it names anything else, stop and report). Then,
inside `docs-site/`:

```bash
mise exec -- npx -y npm@11.21.3 update --package-lock-only es-toolkit
```

then run the `compare_locks.py` criterion below before anything installs
the new lock, and, from the workspace root, install with the pinned
toolchain:

```bash
mise exec -- npm --prefix docs-site ci
```

Expected: `es-toolkit` 1.49.0 → 1.54.0, its entry also gaining
es-toolkit's published `workspaces` metadata (+6 −4 lines). If npm
resolves a release newer than 1.54.0, keep it, record its publish date and
publishers (`npm view es-toolkit@<version> time maintainers`), and stop
and report if it is less than a week old.

### Success Criteria:

#### Automated Verification:

- [x] `compare_locks.py` has been shown red on its bad input, and passes
  for `<scratch>/base-lock.json` against `docs-site/package-lock.json`
  with only `node_modules/es-toolkit` allowed, printing
  `CHANGED 1.49.0 -> 1.54.0` (or the recorded newer version).
- [x] `jj diff docs-site/package.json docs-site/audit-ignores.toml` is
  empty.
- [x] `shasum docs-site/package-lock.json` is the same before and after
  `mise exec -- npm --prefix docs-site ci`, which exits 0.
- [x] Inside `docs-site/`, `npm ls es-toolkit` exits 0, marks nothing
  `invalid` or `missing`, and lists only `es-toolkit@1.54.0` (or the
  recorded newer version) under `mermaid@11.17.2`.
- [x] `mise run docs:audit:check` still fails, now naming exactly
  GHSA-42h4-gpjh-8xhf and GHSA-67qx-9g9r-35qr, and not
  GHSA-mc5p-3gj7-h877.
- [x] `mise run docs:build` exits 0, and
  `diff -rq <scratch>/main-build-1 docs-site/dist` prints nothing beyond
  the control's differences.
- [x] `mise run check` exits 0.

#### Manual Verification:

- [x] The baseline revision and the control result are recorded in this
  plan for the pull request description.

#### Phase 1 record

- Baseline revision: `ab1bde243c2010f0df032aa54b1d49dd4195cee2`
  (`main@origin`, unchanged by `jj git fetch`).
- Control: both `main` builds made 120 pages and
  `diff -rq <scratch>/main-build-1 ../docs-advisories-baseline/docs-site/dist`
  printed nothing, so the fix's build may show no difference at all.
- `es-toolkit` 1.49.0 -> 1.54.0, the in-range `latest`, published
  2026-12-11T06:26:14Z (11 days before the update) by the
  `toss-build-bot`, `raon0211` and `toss-public` maintainers; no newer
  in-range release exists.
- Phase 1's `diff -rq <scratch>/main-build-1 docs-site/dist` printed
  nothing.

---

## Phase 2: Move css-select under svgo to the domutils 4 release

### Overview

Rewrite the `svgo` override into its nested form so the `css-select` svgo
uses moves to `^7.0.0`, which brings `domutils` 4.1.x and its
`dom-serializer`/`domhandler`/`domelementtype` majors with it. This clears
both `domutils` advisories and turns the gate green.

### Changes Required:

#### 1. docs-site manifest

**File**: `docs-site/package.json`
**Changes**: replace line 27's `"svgo": "^4.1.0",` with

```json
    "svgo": {
      ".": "^4.1.0",
      "css-select": "^7.0.0"
    },
```

leaving every other line, and the order of `overrides`, unchanged.

#### 2. docs-site lock

**File**: `docs-site/package-lock.json`
**Changes**: inside `docs-site/`:

```bash
mise exec -- npx -y npm@11.21.3 install --package-lock-only
```

then run the `compare_locks.py` criterion below before anything installs
the new lock, and, from the workspace root,
`mise exec -- npm --prefix docs-site ci`.

The allowed entries for `compare_locks.py` are `node_modules/es-toolkit`
plus the research's set: `node_modules/css-select`,
`node_modules/css-select/node_modules/{boolbase,css-what,nth-check}`,
`node_modules/domutils`, `node_modules/dom-serializer`,
`node_modules/dom-serializer/node_modules/entities`,
`node_modules/domhandler` and `node_modules/domelementtype`. If npm
changes an entry outside that set, it is allowed only if the
reachability check below shows it is reached only through the `css-select`
`svgo` resolves to; record it. An entry that something outside that chain
also uses is a re-scope trigger: stop and report. Newer releases than the
research's are kept under the same publish-date rule as Phase 1.

If any criterion below fails, attribute it as the work item requires:
record the fix's change id, then re-run the failing check on a scratch
`jj new <baseline revision>` with only the manifest restored from the fix
(`jj restore --from <fix change id> docs-site/package.json`, then the same
`npm install --package-lock-only` and `npm ci`, so the lock carries the
override's moves but not `es-toolkit`'s), and record the result. Return
with `jj abandon <scratch change id>` and `jj edit <fix change id>`, pass
the scope check again, run `mise exec -- npm --prefix docs-site ci` and
delete `docs-site/dist` before resuming the criteria. A failure of the
override on its own, or one that appears only with both changes, is a
re-scope trigger: stop and report.

### Success Criteria:

#### Automated Verification:

- [x] `compare_manifests.py` has been shown red on every bad input, and
  passes for `<scratch>/base-package.json` against
  `docs-site/package.json`.
- [x] `compare_locks.py` passes for `<scratch>/base-lock.json` against
  `docs-site/package-lock.json` with the allowed entries above, and its
  record shows `node_modules/svgo` absent from the changes and
  `node_modules/es-toolkit` still at Phase 1's version.
- [x] Reachability: in this tree, `npm ls <name> --all` for every added or
  changed package other than `es-toolkit` shows each changed or added
  version only beneath `svgo@4.1.0 → css-select@7.0.0`; in the baseline
  workspace's tree, `npm ls entities --all` shows `entities@4.5.0` only
  beneath `css-select@6.0.0 → domutils@3.2.2 → dom-serializer@2.0.0`.
  The top-level `boolbase@1.0.0`, `css-what@7.0.0` and `nth-check@2.1.1`
  are unchanged.
- [x] `jj diff docs-site/audit-ignores.toml` against the baseline
  revision is empty.
- [x] `shasum docs-site/package-lock.json` is the same before and after
  `mise exec -- npm --prefix docs-site ci`, which exits 0.
- [x] Inside `docs-site/`, `npm ls domutils` exits 0, marks nothing
  `invalid` or `missing`, and lists only `domutils@4.1.2` (or the recorded
  newer 4.1.x+), unmarked, beneath `svgo@4.1.0 overridden →
  css-select@7.0.0 overridden`;
  `npm ls es-toolkit` is as in Phase 1; `npm ls --all` gives the same
  exit code as in the baseline workspace's tree, with no `extraneous`,
  `UNMET OPTIONAL`, `invalid` or `missing` line the baseline does not
  also show.
- [x] `mise run docs:audit:check` exits 0 and its output names none of
  GHSA-42h4-gpjh-8xhf, GHSA-67qx-9g9r-35qr and GHSA-mc5p-3gj7-h877.
- [x] `npm --prefix docs-site audit --json` has no `high` or `critical`
  `vulnerabilities` entry for `domutils`, `css-select` or `es-toolkit`.
- [x] `svgo_check.mjs` output in the baseline tree meets its control, and
  the fix tree's output is byte-identical to it (`cmp`).
- [x] `mise run docs:check` exits 0.
- [x] `diff -rq <scratch>/main-build-1 docs-site/dist` prints nothing
  beyond the control's differences.
- [x] `mise run check` exits 0.

#### Manual Verification:

- [x] Whether the docs build passes any SVG through svgo is re-measured:
  add a temporary line appending `OPTIMIZE-CALL` to
  `<scratch>/optimize-calls.log` at the top of `optimize()` in this tree's
  installed `docs-site/node_modules/svgo/lib/svgo-node.js`. Run
  `svgo_check.mjs` once (copied in and deleted as above) and confirm the
  log holds exactly one line, then
  empty the log, delete `docs-site/dist`, run `mise run docs:build` and
  count the lines (the research found 0). Restore the module with
  `mise exec -- npm --prefix docs-site ci` and confirm the lock's
  `shasum` is unchanged.
- [x] The SVG input, both svgo outputs, the `optimize()` count and the
  research's finding that the build loads none of `svgo`, `css-select`,
  `domutils` or `es-toolkit` (Mermaid bundles its own `es-toolkit`) are
  recorded for the pull request description, as the reason the site is
  byte-identical, together with the research's finding that svgo's
  CommonJS entry loads the ESM-only chain under Node 22.23.4.

#### Phase 2 record

- npm 11.21.3 resolved exactly the research's versions, each the
  package's `latest`: `css-select` 6.0.0 -> 7.0.0 (published
  2026-03-22), `domutils` 3.2.2 -> 4.1.2 (2026-12-04), `dom-serializer`
  2.0.0 -> 3.2.0 (2026-12-03), `domhandler` 5.0.3 -> 6.0.1 (2026-03-17),
  `domelementtype` 2.3.0 -> 3.0.0 (2026-03-17); added
  `css-select/node_modules/{boolbase@2.0.0,css-what@8.1.0,nth-check@3.0.1}`
  (2026-03-17, 2026-12-02, 2026-03-17); removed
  `dom-serializer/node_modules/entities@4.5.0`. No entry outside the
  allowed set changed; `svgo` stays 4.1.0 and `es-toolkit` 1.54.0.
- `npm ls --all` exits 0 in both trees, with the same 134 `extraneous`/
  `UNMET OPTIONAL` lines and no `invalid` or `missing` line.
- `npm audit --json`: 0 high, 0 critical (3 low, 8 moderate); no
  `domutils`, `css-select` or `es-toolkit` entry at all.
- svgo check: `input.svg` is the research's; `main`'s output and the
  fix's are byte-identical (sha1
  `c363d59c8953bab0fe2175012103123195318f07`, the research's), and in
  `main`'s the four declarations are inlined as `style` with no `<style>`
  element left.
- `optimize()` count: the instrumented `svgo_check.mjs` run logged 1 call
  (positive control); the instrumented `docs:build` (120 pages) logged 0.
  The module was restored by `npm ci`, leaving the lock's `shasum`
  (`00653f0c05987b9d27a440ce6680601169a888e4`) unchanged.
- Why the site is byte-identical (from the research): the build loads
  none of `svgo`, `css-select`, `domutils` or `es-toolkit`, since Astro
  calls svgo only with an `svgOptimizer` and Mermaid renders from a
  bundle carrying its own `es-toolkit`; and svgo's CommonJS entry loads
  the ESM-only `css-select@7` chain through Node 22.23.4's
  `require(esm)`.
- `docs:check` built 120 pages and
  `diff -rq <scratch>/main-build-1 docs-site/dist` printed nothing.

---

## Phase 3: Full verification and follow-up

### Overview

Confirm the change meets the definition of done, capture the follow-up
that removes the override, and gather what the pull request description
must list.

### Success Criteria:

#### Automated Verification:

- [x] The fix still descends from the baseline revision; if not, it is
  rebased, the baseline rebuilt and the control re-run, the lock
  re-written per Phases 1 and 2, and every Phase 1 and 2 criterion re-run.
- [x] `mise run docs:check` exits 0.
- [x] The bare `mise run` exits 0 end-to-end. A failure in a lane outside
  `docs-site/` that also fails on `main`, or one caused only by an
  advisory not involving `domutils` or `es-toolkit`, is recorded for the
  pull request description and does not count against this item.

#### Manual Verification:

- [x] A follow-up work item is captured with
  `/accelerator:create-work-item`: remove the `css-select` override
  (restoring the flat `"svgo": "^4.1.0"`), or revisit it, once a released
  `svgo` declares any `css-select` range other than `^6`, triggered by a
  periodic
  `npm view svgo dependencies` check. Its ID is recorded for the pull
  request description.
- [x] The pull request description records the baseline revision, the
  control result, the `diff -rq` result, the svgo check, the `optimize()`
  count, D1's justification for the nested override, the
  `engines.node >=20.19.0` floor of the moved packages, the publish date
  and publishers of every added or changed version (from the research, or
  `npm view` for a newer one), and any excused failure. Owned by the PR
  step.
- [ ] `mise run docs:audit:check` is re-run, and the advisory list
  re-checked with `npm --prefix docs-site audit --json`, just before
  merging, since the feed is live and has already added one advisory
  since the item was written. Owned by the merge step.
- [x] The temporary `docs-advisories-baseline` jj workspace is removed:
  from this workspace, confirm its `@` is empty
  (`jj log -r docs-advisories-baseline@`), run
  `jj workspace forget docs-advisories-baseline`, then delete
  `/Users/tobyclemson/Code/organisations/atomic/company/accelerator/workspaces/docs-advisories-baseline`.

#### Phase 3 record

- `jj git fetch` left `main@origin` at the baseline revision
  `ab1bde243c2010f0df032aa54b1d49dd4195cee2`; the fix descends from it,
  and the scope check lists only `docs-site/package.json`,
  `docs-site/package-lock.json`, `meta/` and the Linear sync state (D6).
- The bare `mise run`, after deleting `docs-site/dist`, exited 0
  end-to-end in 678 s with no re-run: `docs:build` built 120 pages,
  `docs:generate:check` and `docs:audit:check` passed, so `docs:check`
  passed within it. No failure needed excusing.
- Follow-up: PP-1061, "Remove the svgo css-select override once svgo
  moves to css-select 7".
- Advisory re-check (`npm --prefix docs-site audit --json`, 2026-12-22):
  0 critical, 0 high, 8 moderate, 3 low, as after Phase 2; no `domutils`,
  `css-select` or `es-toolkit` entry. The pre-merge re-check stays with
  the merge step.
- Publishers: every `css-select`-chain version was published by GitHub
  Actions under the `fb55` maintainer; `es-toolkit@1.54.0` by GitHub
  Actions under `toss-build-bot`, `raon0211` and `toss-public`.
- The `docs-advisories-baseline` workspace, whose `@` was empty, was
  forgotten and its directory deleted.

---

## Testing Strategy

### Unit Tests:

- None new: the change is lock and manifest data. The gate's behaviour is
  already pinned by `tests/unit/tasks/test_docs_audit_check.py` and
  `tests/unit/tasks/test_npm_audit.py`, which run in `mise run`.

### Integration Tests:

- `docs:audit:check` is the test for the advisories: red on three before
  Phase 1, on two after it, green after Phase 2.
- `npm ci` with the pinned toolchain leaving the lock byte-identical is
  the test that the npm 11-written lock is acceptable to CI's npm.
- `docs:build` (with link validation) and the `diff -rq` comparison are
  the regression tests for the site.
- `compare_locks.py`, `compare_manifests.py` and `svgo_check.mjs` are
  throwaway checks, each shown red on a bad input (or its control shown
  to hold) before it is relied on.

### Manual Testing Steps:

1. Build `main@origin` twice in the baseline workspace and confirm the
   control.
2. Build the fix after each phase and compare with `diff -rq`.
3. Count `optimize()` calls during one instrumented build.

## Performance Considerations

None; the build loads none of the moved packages.

## Migration Notes

Blocked pull requests (PP-1027's among them) rebase onto this change to go
green. Merge it before any other change to `docs-site/package.json` or
`docs-site/package-lock.json`, except PP-1055, which may land first (the
lock is then re-written with the npm it pins and every criterion re-run
against the rebased `main`). After it merges, ask Dependabot to recreate
any open `docs-site` lock pull request; each must still resolve `domutils`
>=4.1.0 and `es-toolkit` >=1.53.1. If Dependabot opens an `es-toolkit`
security pull request meanwhile, close it in favour of this change.

## References

- Original work item:
  `meta/work/PP-1060-the-domutils-and-es-toolkit-advisories-fail-the-docs-audit.md`
- Related codebase research:
  `meta/research/codebase/2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories.md`
- Prior plan: `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
- Audit gate: `tasks/docs.py:42-79`, `tasks/shared/npm_audit.py:38-96`
- Task wiring: `mise.toml:106-110`, `mise.toml:154-157`, `mise.toml:170-172`
- Advisories: https://github.com/advisories/GHSA-42h4-gpjh-8xhf,
  https://github.com/advisories/GHSA-67qx-9g9r-35qr,
  https://github.com/advisories/GHSA-mc5p-3gj7-h877

## Decision Log

Kept by implement-plan as this plan is implemented. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Move css-select under svgo rather than override domutils alone

- **Decided in**: plan (the coordinator's decision, recorded in PP-1060's
  amended Requirements and Drafting Notes)
- **Status**: active
- **Alternatives**: a standalone `"domutils": "^4.1.0"` override (the
  item's first preference); amending that path's lock criterion to
  "packages reached only through `domutils`"
- **Why**: the standalone override cannot meet its lock-diff criterion,
  because npm prunes the orphaned `dom-serializer@2.0.0` and moves the
  top-level `dom-serializer` to 3.2.0, so the item's own rule sent the fix
  to the `css-select` route, which passes every check. It also keeps the
  tree coherent: `css-select@7` declares `domutils ^4.0.2`, whereas the
  standalone override forces `domutils@4` under a `css-select@6` that
  declares `^3.2.2`. And it is the tree a future 4.x `svgo` declaring
  `css-select ^7` resolves, so removing the override then is a pure
  deletion; a new `svgo` major makes it an `svgo` upgrade (PP-1061).
- **Cost**: a larger lock change (`css-select`, `domutils`,
  `dom-serializer`, `domhandler` and `domelementtype` each move a major,
  with three nested additions) and a restructured `svgo` override.
- **Enforced at**: `docs-site/package.json` — `"css-select": "^7.0.0"`
- **Pinned by**: `compare_manifests.py`, `compare_locks.py`, the
  reachability check and `docs:audit:check`

### D2: Write the lock with npm 11.21.3

- **Decided in**: plan (carried from PP-1053's D2)
- **Status**: active
- **Alternatives**: the pinned npm 10.9.9 (strips the lock's `libc`
  fields); pinning npm in `mise.toml` (PP-1055)
- **Why**: npm 11 wrote the committed lock, so writing with it keeps the
  diff to the moved entries.
- **Cost**: a tool outside the pinned toolchain writes the lock, guarded
  by `compare_locks.py` and by the pinned `npm ci` leaving the lock
  byte-identical. Superseded by PP-1055's pinned npm if that lands first.
- **Enforced at**: `docs-site/package-lock.json`
- **Pinned by**: the `compare_locks.py` and `npm ci` criteria

### D3: Use a whole-file byte comparison as the page evidence

- **Decided in**: plan (the coordinator's decision, recorded in PP-1060's
  amended page-comparison criterion)
- **Status**: active
- **Alternatives**: PP-1053's `compare_sites.py` text, code-block and
  inline-`<svg>` comparison; extending it to decode
  `data:image/svg+xml` URIs
- **Why**: the site has no `*.svg` files and its Mermaid diagrams are
  `data:` URIs in attributes, which an inline-`<svg>` check does not see;
  `diff -rq` against `main`'s build, with a second `main` build as
  control, covers every byte. The research found the docs build loads
  none of `svgo`, `css-select`, `domutils` or `es-toolkit` (0
  `optimize()` calls; Mermaid renders from a bundle carrying its own
  `es-toolkit`), so byte identity is the expected result, not luck.
- **Cost**: any difference the control does not share needs the
  research's `compare_sites.py` to judge it.
- **Enforced at**: n/a (verification only)
- **Pinned by**: the `diff -rq` criteria in Phases 1 and 2

### D4: Fix GHSA-67qx-9g9r-35qr in the same change

- **Decided in**: plan (the coordinator's decision)
- **Status**: active
- **Alternatives**: a separate item
- **Why**: it was published against the same `domutils@3.2.2` after the
  item was written, blocks the same gate, and the same `domutils` move
  fixes it.
- **Cost**: none; the item's wording names three advisories.
- **Enforced at**: `docs-site/package-lock.json`
- **Pinned by**: `docs:audit:check`

### D5: Capture the override's removal as a follow-up

- **Decided in**: plan (the coordinator's decision)
- **Status**: active
- **Alternatives**: wait for an `svgo` release declaring `css-select ^7`
  (none exists)
- **Why**: the gate blocks every pull request now; the override is a
  workaround to remove or revisit once a released `svgo` declares a
  `css-select` range other than `^6` (PP-1061).
- **Cost**: an override to remember; Dependabot will not prompt for a
  transitive `svgo`, so the follow-up names a periodic
  `npm view svgo dependencies` check.
- **Enforced at**:
  `meta/work/PP-1061-remove-the-svgo-css-select-override-once-svgo-moves-to-css.md`
  — `# PP-1061: Remove the svgo css-select override`
- **Pinned by**: n/a

### D6: Let the scope check pass the branch's Linear sync state

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: stop and report the scope check as failed; drop the
  sync-state change from the branch
- **Why**: `jj diff --from <baseline revision> --to @ --stat` also lists
  `.accelerator/state/integrations/linear/last-sync.json`, changed by the
  branch's earlier work-item commits ("Promote the docs advisories work
  item to PP-1060", "Record the PP-1060 push to Linear"), not by any
  phase. It is work-item bookkeeping like `meta/`, and nothing under
  `docs-site/` reads it, so the check's purpose (no change outside the
  two dependency files and the documents) still holds.
- **Cost**: the scope check carries one more allowed path than the plan
  names.
- **Enforced at**: n/a (verification only)
- **Pinned by**: the scope check before each phase commit
