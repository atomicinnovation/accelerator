---
type: "plan-review"
id: "2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories-review-1"
title: "Plan Review: Resolving the domutils and es-toolkit Advisories Implementation Plan"
date: "2026-12-22T21:48:56+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-22-PP-1060-resolving-the-domutils-and-es-toolkit-advisories"
relates_to: ["plan-review:2026-12-22-PP-1053-resolving-the-parse5-advisory-review-1"]
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "compatibility", "security", "safety"]
review_number: 1
review_pass: 2
tags: ["docs", "dependencies", "security", "advisories", "domutils", "es-toolkit", "css-select"]
last_updated: "2026-12-22T21:54:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Resolving the domutils and es-toolkit Advisories Implementation Plan

**Verdict:** COMMENT

The change itself is sound. The nested `svgo` override moves exactly the
edge that pins `domutils@3`, the `es-toolkit` move stays inside mermaid's
range, and the plan fixes all three advisories without an ignore entry or a
blanket fix. The lock is guarded by `compare_locks.py`, a registry-origin
rule and a pinned `npm ci` that must leave the lock byte-identical. The
weaknesses are in the verification procedure. mise's up-to-date check
would skip the control rebuild and the instrumented build, so both pass
without testing anything. Scratch files placed in `docs-site/` would be
snapshotted by jj. The return from the attribution detour is not written
out. Several red inputs and one `npm ls` wording would not test what they
claim to. Plan is acceptable but could be improved — see the major finding
below.

### Cross-Cutting Themes

- **Scratch state leaking into the fix** (flagged by: correctness,
  safety) — `svgo_check.mjs` copied into `docs-site/` is snapshotted by jj
  and can reach the Phase 2 commit; the attribution detour leaves `@` on
  the baseline and `node_modules` holding the scratch install.
- **Checks that cannot fail** (flagged by: correctness, test-coverage) —
  the cached second `main` build and the cached instrumented build, the
  `optimize()` count with no positive control, and red inputs that leave
  rules of `compare_locks.py` and `compare_manifests.py` unexercised.
- **`npm ls domutils` wording** (flagged by: correctness, compatibility) —
  npm marks `svgo` and `css-select` overridden, not `domutils`.

### Findings

#### Major

- 🟡 **Correctness**: mise's up-to-date check skips the control rebuild
  and the instrumented build
  **Location**: Implementation Approach: The comparison baseline; Phase 2
  Manual Verification
  `docs:build` declares `sources` and `outputs` (`mise.toml:131-147`), so
  the second baseline build and the instrumented build are skipped when
  nothing in `sources` changed, and the control and the `optimize()` count
  pass vacuously.

#### Minor

- 🔵 **Correctness / Safety**: Scratch files copied into `docs-site/` are
  snapshotted by jj and can be committed
  **Location**: Scratchpad checks (svgo_check.mjs)
  Nothing removes `svgo_check.mjs` from either tree, and the tree-scope
  check is not re-run just before `jj commit`.
- 🔵 **Correctness / Safety**: The attribution round-trip leaves `@` on
  the baseline and `node_modules` stale
  **Location**: Phase 2, Changes Required §2
  `jj abandon` on `@` moves to the baseline, not the fix; `npm ls`, the
  direct audit and the svgo check would then read the scratch install.
- 🔵 **Correctness / Compatibility**: `npm ls domutils` criterion expects
  `domutils` itself to be marked `overridden`
  **Location**: Phase 2 Success Criteria
  The override targets `css-select`; npm marks `svgo` and `css-select`
  overridden, and `domutils@4.1.2` is in `css-select@7`'s own range.
- 🔵 **Test Coverage**: `compare_locks.py` red input skips three of its
  rules
  **Location**: Scratchpad checks (compare_locks.py)
  Top-level key equality, the registry-origin rule and removal of an
  unrelated entry are never exercised.
- 🔵 **Test Coverage**: `compare_manifests.py` red cases don't test the
  exact value or key order
  **Location**: Scratchpad checks (compare_manifests.py)
  A script accepting any nested `svgo` object would pass both red cases.
- 🔵 **Test Coverage**: The zero `optimize()` count has no positive
  control
  **Location**: Phase 2 Manual Verification
  Nothing shows the log line can fire; a misplaced line also reads 0.
- 🔵 **Security**: Allowed lock entries are not checked for install
  scripts or integrity form
  **Location**: Scratchpad checks (compare_locks.py)
  An allowed entry could carry `hasInstallScript` or a non-`sha512-`
  integrity and still pass.
- 🔵 **Compatibility**: The `>=20.19.0` Node engines floor of the moved
  packages is not recorded
  **Location**: Desired End State / Phase 2
  The pinned 22.23.4 meets it, but the plan never says so.
- 🔵 **Safety**: Baseline workspace cleanup happens only on the success
  path, through a relative path
  **Location**: Phase 3 Manual Verification; stop-and-report exits
  A stop-and-report exit leaves the baseline workspace behind.

#### Suggestions

- 🔵 **Correctness**: Phase 1 `npm ls es-toolkit` criterion hard-codes
  1.54.0
  **Location**: Phase 1 Success Criteria
  It should accept the recorded newer version the plan allows.
- 🔵 **Security**: Carry the provenance evidence into the PR record
  **Location**: Phase 3 Manual Verification
  Publish dates and publishers of every moved version belong in the PR
  description.
- 🔵 **Compatibility**: Follow-up trigger covers only svgo adopting
  `css-select ^7`, not moving past it
  **Location**: Phase 3 follow-up; D5
  Trigger on any `css-select` range other than `^6`.
- 🔵 **Compatibility**: svgo's CommonJS entry relies on `require(esm)`,
  which the svgo check does not exercise
  **Location**: Scratchpad checks: svgo_check.mjs
  Nothing in the build loads svgo; record the research's finding only.

### Strengths

- ✅ The nested override moves only the `svgo → css-select` edge, keeps
  `svgo` at 4.1.0 and every package inside its declared ranges, and leaves
  the top-level `boolbase`/`css-what`/`nth-check` for their other
  dependents.
- ✅ The advisories are fixed at the root; `audit-ignores.toml` stays
  empty under its own criterion, and no blanket fix or whole-tree update
  is allowed.
- ✅ The gate is driven red → less red → green by exact GHSA IDs, with any
  unexpected advisory a stop condition.
- ✅ `compare_locks.py` deep-equals every unrelated entry (covering
  `libc`), and the pinned `npm ci` leaving the lock byte-identical tests
  CI's npm directly.
- ✅ Every throwaway script is shown red first, and the svgo check has a
  control proving its input reaches `css-select` matching.
- ✅ The two changes are attributed separately, matching the work item's
  re-scope triggers, and the plan is honest that Phase 1 cannot merge
  alone.
- ✅ The baseline workspace is a sibling under `workspaces/`, built from
  `main@origin`, and forgotten before deletion.

### Recommended Changes

1. **Delete `docs-site/dist` before every build that must run** (addresses:
   mise's up-to-date check skips the control rebuild and the instrumented
   build)
2. **Keep scratch files out of the trees and re-check scope before each
   commit** (addresses: scratch files snapshotted by jj)
3. **Spell out the return from the attribution detour** (addresses:
   attribution round-trip)
4. **Reword the `npm ls domutils` and `npm ls es-toolkit` criteria**
   (addresses: `overridden` wording; hard-coded 1.54.0)
5. **Widen the red inputs and add the install-script/integrity rule**
   (addresses: `compare_locks.py` red input; `compare_manifests.py` red
   cases; install scripts and integrity)
6. **Add a positive control to the `optimize()` count** (addresses: zero
   count has no positive control)
7. **Record the engines floor, the provenance and the CJS finding; widen
   the follow-up trigger** (addresses: engines floor; provenance;
   follow-up trigger; CommonJS entry)
8. **Remove the baseline on any exit, by absolute path** (addresses:
   baseline cleanup only on the success path)

## Per-Lens Results

### Correctness

**Summary**: The dependency logic is sound; the main gap is that mise's
`sources`/`outputs` caching makes the control rebuild and the instrumented
build no-ops, plus smaller wording and state-handling slips.

**Strengths**: the override shape; `compare_locks.py`'s tight rules shown
red first; the exact red → green progression; two-directional
reachability; a pinned, re-checked baseline.

**Findings**:

- 🟡 major, high — *mise's up-to-date check skips the control rebuild and
  the instrumented build* (The comparison baseline; Phase 2 Manual
  Verification). `docs:build` declares `sources` and
  `outputs = ["docs-site/dist/**/*"]`, so the second baseline build is
  skipped and the control compares a build with itself; the instrumented
  build edits only `node_modules`, not a source, so it is skipped too and
  counts 0 regardless. Delete `docs-site/dist` before each build that must
  run; do not use `--force`, which would re-run `npm ci` and wipe the
  instrumentation.
- 🔵 minor, high — *svgo_check.mjs copied into docs-site/ is snapshotted
  by jj and committed* (Scratchpad checks). Delete it after running, keep
  inputs and outputs in the scratchpad.
- 🔵 minor, high — *Criterion expects domutils itself to be marked
  `overridden`* (Phase 2 Success Criteria). npm marks `svgo` and
  `css-select` only.
- 🔵 minor, medium — *Attribution round-trip leaves the working copy on
  the baseline and node_modules stale* (Phase 2 Changes Required). Record
  the fix's change id, `jj edit` it, then `npm ci`.
- 🔵 suggestion, high — *Phase 1 `npm ls` criterion hard-codes 1.54.0*
  (Phase 1 Success Criteria).

### Test Coverage

**Summary**: Coverage is proportionate to a data-only change; the gaps are
red inputs that leave rules unexercised and a zero count with no positive
control.

**Strengths**: exact red starting states; red-first scripts with all
planted violations named; a real build control; the svgo control;
separate attribution; no needless Python tests.

**Findings**:

- 🔵 minor, high — *compare_locks.py red input skips three of its rules*
  (Scratchpad checks). Plant a top-level key change, an unrelated
  removal and a non-registry `resolved`.
- 🔵 minor, medium — *compare_manifests.py red cases don't test exact
  value or key order* (Scratchpad checks). Add a `^6.0.0` copy and a
  swapped-keys copy.
- 🔵 minor, medium — *The zero optimize() count has no positive control*
  (Phase 2 Manual Verification). Run `svgo_check.mjs` against the
  instrumented module first and see exactly one line.

### Compatibility

**Summary**: The tree is coherent and CI's npm acceptance is tested; gaps
are one `npm ls` wording, the unrecorded engines floor and a narrow
follow-up trigger.

**Strengths**: moving `css-select` avoids a mismatched pairing; the
pinned `npm ci` test; the top-level packages stay for their consumers;
the svgo check exercises the API boundary; Dependabot floors.

**Findings**:

- 🔵 minor, medium — *npm ls criterion expects domutils itself to be
  marked overridden* (Phase 2 Success Criteria).
- 🔵 minor, high — *New Node engines floor (>=20.19.0) from the moved
  packages is not recorded* (Desired End State / Phase 2).
- 🔵 suggestion, medium — *Follow-up trigger covers only svgo adopting
  css-select ^7, not svgo moving past it* (Phase 3; D5).
- 🔵 suggestion, low — *svgo's CommonJS entry relies on require(esm),
  which the svgo check does not exercise* (Scratchpad checks).

### Security

**Summary**: Sound: advisories fixed by patched releases, no
suppression, narrow override, live-feed re-check; small gaps in what an
allowed entry may carry and in carrying provenance into the PR.

**Strengths**: root-cause fix; scoped override; registry-origin rule,
freshness rule and `npm ci` integrity; reachability; the inlined
`es-toolkit` named and justified; pre-merge re-audit.

**Findings**:

- 🔵 minor, medium — *Allowed lock entries are not checked for install
  scripts or integrity form* (Scratchpad checks).
- 🔵 suggestion, medium — *Carry the provenance evidence into the PR
  record* (Phase 3 Manual Verification).

### Safety

**Summary**: Low risk in a jj workspace; the baseline workspace is placed
and removed correctly on success; gaps are scratch files in tracked
directories, the unwritten return from the attribution detour and
cleanup only on the success path.

**Strengths**: baseline under `workspaces/`, built from `main@origin`,
forgotten before deletion; instrumentation undone by `npm ci` with a
shasum check; scratch change abandoned; lock guarded twice; commits only
on verified trees.

**Findings**:

- 🔵 minor, high — *Scratch files copied into docs-site/ will be
  snapshotted by jj and can end up in the fix commit* (Scratchpad
  checks).
- 🔵 minor, high — *The return from the attribution scratch change does
  not restore node_modules or dist, or say how to reach the uncommitted
  fix* (Phase 2 Changes Required).
- 🔵 minor, medium — *Baseline workspace cleanup happens only on the
  success path, through a relative path* (Phase 3; stop-and-report
  exits).

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-22T21:54:54+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Correctness**: mise's up-to-date check skips the control rebuild
  and the instrumented build — Resolved (every build that must run starts
  by deleting `docs-site/dist`; `--force` is ruled out)
- 🔵 **Correctness / Safety**: Scratch files copied into `docs-site/` —
  Resolved (`svgo_check.mjs` deleted straight after each run, artefacts
  in `<scratch>`, scope check before every `jj commit`)
- 🔵 **Correctness / Safety**: Attribution round-trip — Resolved (fix
  change id recorded; `jj abandon`, `jj edit`, scope check, `npm ci`,
  delete `dist`)
- 🔵 **Correctness / Compatibility**: `npm ls domutils` `overridden`
  wording — Resolved
- 🔵 **Test Coverage**: `compare_locks.py` red input — Resolved
- 🔵 **Test Coverage**: `compare_manifests.py` red cases — Resolved
- 🔵 **Test Coverage**: `optimize()` count positive control — Resolved
- 🔵 **Security**: install scripts and integrity form — Resolved
- 🔵 **Compatibility**: engines floor not recorded — Resolved
- 🔵 **Safety**: baseline cleanup only on success — Resolved (every
  stop-and-report exit removes it; Phase 3 deletes it by absolute path
  after confirming its `@` is empty and forgetting it)
- 🔵 **Correctness**: hard-coded `es-toolkit@1.54.0` — Resolved
- 🔵 **Security**: provenance in the PR record — Resolved
- 🔵 **Compatibility**: follow-up trigger — Resolved (any `css-select`
  range other than `^6`)
- 🔵 **Compatibility**: CommonJS `require(esm)` — Resolved (research
  finding recorded for the PR description)

### New Issues Introduced

- 🔵 **Correctness** (minor): `npm ls --all` cannot exit 0 if any
  `extraneous` line appears, yet the criterion allowed such lines.
  Fixed after this pass: the fix tree must give the baseline tree's exit
  code and no flagged line the baseline lacks.
- 🔵 **Security** (minor): `compare_locks.py` ran only after `npm ci` had
  installed the new packages. Fixed after this pass: each phase runs it
  straight after the `--package-lock-only` write, before any install.
- 🔵 **Security / Test Coverage** (suggestion): the red inputs did not
  exercise the `sha512-`, no-`hasInstallScript` and non-`overrides`
  equality rules. Fixed after this pass: the lock red input now plants
  eight violations, and a manifest copy with a bumped `dependencies`
  version must fail.

### Assessment

Every pass-1 finding is resolved; compatibility and safety report no
findings. The remaining minor and suggestion findings were mechanical and
have been applied to the plan. No major or critical finding remains; the
plan is ready for implementation.
