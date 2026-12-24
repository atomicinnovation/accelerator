---
type: "plan-validation"
id: "2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories-validation"
title: "Validation Report: Resolving the domutils and es-toolkit Advisories Implementation Plan"
date: "2026-12-22T22:17:38+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories"
tags: ["docs", "dependencies", "security", "advisories", "ci", "domutils", "es-toolkit", "css-select"]
last_updated: "2026-12-22T22:17:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Resolving the domutils and es-toolkit Advisories Implementation Plan

### Implementation Status

✓ Phase 1: Move es-toolkit to a patched release - Fully implemented
✓ Phase 2: Move css-select under svgo to the domutils 4 release - Fully
  implemented
✓ Phase 3: Full verification and follow-up - Fully implemented (the
  PR-description box is owned by the PR step, and the pre-merge audit
  re-check by the merge step)

`jj git fetch` during validation changed nothing: `main@origin` is still
the baseline revision `ab1bde243c2010f0df032aa54b1d49dd4195cee2`, and the
fix descends from it. Since the Phase 2 commit only `meta/` and the Linear
sync state changed, so the recorded bare `mise run`, `docs:check`,
`diff -rq` site comparison and svgo check still describe this tree.

### Automated Verification Results

Re-run during validation:

✓ Scope: `jj diff --from <baseline revision> --to @ --stat` lists only
  `docs-site/package.json`, `docs-site/package-lock.json`, `meta/` and
  `.accelerator/state/integrations/linear/last-sync.json` (D6)
✓ `compare_locks.py` against `main@origin`'s lock (identical to the
  recorded `base-lock.json`): exit 0; `es-toolkit` 1.49.0 -> 1.54.0,
  `css-select` 6.0.0 -> 7.0.0, `domutils` 3.2.2 -> 4.1.2,
  `dom-serializer` 2.0.0 -> 3.2.0, `domhandler` 5.0.3 -> 6.0.1,
  `domelementtype` 2.3.0 -> 3.0.0, nested `boolbase@2.0.0`,
  `css-what@8.1.0`, `nth-check@3.0.1` added,
  `dom-serializer/node_modules/entities@4.5.0` removed, `svgo` unchanged
  at 4.1.0; no other entry, top-level key or `libc` field differs
✓ `compare_manifests.py` against `main@origin`'s `package.json`: only
  `overrides.svgo` changed, to `{".": "^4.1.0", "css-select": "^7.0.0"}`
✓ `docs-site/audit-ignores.toml` diff against `main@origin` is empty
  (`ignore = []`)
✓ `mise exec -- npm --prefix docs-site ci` (Node 22.23.4, npm 10.9.9)
  exits 0 and leaves the lock's `shasum`
  `00653f0c05987b9d27a440ce6680601169a888e4` unchanged
✓ `npm ls domutils es-toolkit` exits 0: only `domutils@4.1.2` beneath
  `svgo@4.1.0 overridden -> css-select@7.0.0 overridden`, only
  `es-toolkit@1.54.0` beneath `mermaid@11.17.2`; nothing `invalid` or
  `missing`
✓ `mise run docs:audit:check` exits 0 and names none of
  GHSA-42h4-gpjh-8xhf, GHSA-67qx-9g9r-35qr and GHSA-mc5p-3gj7-h877
✓ `npm audit --json`: 0 critical, 0 high, 8 moderate, 3 low; no
  `domutils`, `css-select` or `es-toolkit` entry
✓ `mise run check` exits 0

Taken from the recorded evidence (nothing outside `meta/` changed since):

✓ Bare `mise run` exited 0 end-to-end in 678 s, with `docs:build`,
  `docs:generate:check` and `docs:audit:check` passing within it
✓ `diff -rq <main build> docs-site/dist` printed nothing after Phase 1
  and Phase 2; the control (two `main` builds) also printed nothing
✓ svgo check: `main`'s and the fix's outputs byte-identical (sha1
  `c363d59c8953bab0fe2175012103123195318f07`), control met
✓ Instrumented `optimize()` count: 1 for the positive control, 0 during
  a 120-page `docs:build`

### Code Review Findings

#### Matches Plan:

- The two changes landed as two commits in plan order (es-toolkit, then
  the nested `svgo` override), each a verified tree
- Lock change is exactly the research's predicted set; no override other
  than the rewritten `svgo` entry, and no `audit-ignores.toml` entry
- Follow-up PP-1061 captured for removing the override once `svgo` moves
- The baseline workspace was forgotten and its directory deleted
- Every acceptance criterion of PP-1060 is met by the evidence above

#### Deviations from Plan:

- The scope check also passes the Linear sync state file, recorded as D6;
  it comes from the work-item commits, not from any phase

#### Potential Issues:

- The audit feed is live; the gate could go red again before merge for an
  advisory unrelated to this change, which is why the pre-merge re-check
  stays with the merge step

### Manual Testing Required:

1. Pull request step:
  - [ ] Write the description from the plan's phase records and the
    recorded notes (baseline revision, control, `diff -rq`, svgo check,
    `optimize()` count, D1, the `engines.node >=20.19.0` floor, publish
    dates and publishers)

2. Merge step:
  - [ ] Re-run `mise run docs:audit:check` and
    `npm --prefix docs-site audit --json` just before merging

### Recommendations:

- Merge before any other change to the `docs-site` manifest or lock
  (PP-1055 excepted), then ask Dependabot to recreate any open
  `docs-site` lock pull request
