---
type: "plan-review"
id: "2026-12-22-PP-1053-resolving-the-parse5-advisory-review-1"
title: "Plan Review: Resolving the parse5 Advisory Implementation Plan"
date: "2026-12-22T00:55:21+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-22-PP-1053-resolving-the-parse5-advisory"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "correctness", "test-coverage", "compatibility", "security"]
review_number: 1
review_pass: 2
tags: ["docs", "dependencies", "security", "advisories", "parse5"]
last_updated: "2026-12-22T01:01:13+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Resolving the parse5 Advisory Implementation Plan

**Verdict:** COMMENT

The plan is tightly scoped and causally sound. It moves four lock entries
inside ranges the dependents already declare, it removes two genuinely
defective empty fences, and it strengthens the audit gate. The weaknesses
lie in the verification scaffolding, not in the change. The plan claims
the phases are independently mergeable when they are not. The comparison
baseline can drift from the fix's base. Several "automated" checks are
really read by eye or cannot fail. The empty-fence scan covers less than
the criterion it stands for. Plan is acceptable but could be improved — see
major findings below.

### Cross-Cutting Themes

- **Phase independence overstated** (flagged by: architecture,
  correctness): Phase 2 needs Phase 1, and Phases 1 and 3 cannot pass the
  CI `docs:check` lane until Phase 2 lands.
- **Baseline drift** (flagged by: correctness, test-coverage,
  architecture): `main@origin` moves, and nothing ties the fix's base or
  the expected `22 20` result to the baseline revision.
- **Pinned-npm reinstall is a no-op** (flagged by: correctness,
  architecture, compatibility): `mise run deps:install:docs` is likely
  skipped as fresh after npm 11 reifies, and the "lock byte-identical
  after `npm ci`" check cannot fail as written.
- **Empty-fence scan too narrow** (flagged by: correctness,
  test-coverage, compatibility): the `rg` pattern misses indented, tilde,
  longer and blank-bodied fences, and can match a close-then-open pair.
- **Unpinned npm 11 writer** (flagged by: security, compatibility):
  `npx -y npm@11` floats and also reifies `node_modules`. Nothing checks
  where the moved entries resolve from.

### Tradeoff Analysis

- **Rigour vs plan size**: the test-coverage lens asks for scratchpad
  scripts in place of reading diffs by eye. These scripts are throwaway
  and never committed, so the extra rigour costs little. Recommended.

### Findings

#### Major

- 🟡 **Architecture + Correctness**: Phases 1 and 3 cannot go green in CI
  on their own
  **Location**: Implementation Approach; Phase 1 and Phase 3 Success
  Criteria
  `docs:audit:check` fails on every branch until the lock moves, and
  Phase 2 crashes `docs:build` without Phase 1. The "each independently
  mergeable" claim is wrong.
- 🟡 **Correctness + Test Coverage + Architecture**: The baseline uses
  `main@origin`, but the fix is never shown to share that base
  **Location**: Implementation Approach (baseline workspace); Phase 1/2/4
  Manual Verification
  If `main@origin` moves, unrelated upstream changes show up as TEXT or
  BLOCKS differences, or hide a real regression.

#### Minor

- 🔵 **Correctness + Architecture**: `deps:install:docs` is probably
  skipped, so the pinned npm never reinstalls
  **Location**: Phase 2, Changes Required
  The mise task's sources and outputs are both rewritten by npm 11.
- 🔵 **Compatibility + Test Coverage**: The `npm ci` "lock unchanged"
  guard cannot fail as written, and the lock-diff check is done by eye
  **Location**: Phase 2 Automated Verification
  `npm ci` never writes the lock, and comparing against `jj diff` by eye
  is not a real check.
- 🔵 **Correctness + Test Coverage + Compatibility**: The empty-fence
  regex misses fence forms and can report a false hit
  **Location**: Phase 1 Automated Verification
- 🔵 **Test Coverage + Correctness**: Nothing runs the "other 20 blocks
  match in order" check
  **Location**: Phase 1/2 Manual Verification
- 🔵 **Security + Compatibility**: The lock writer is a floating,
  auto-confirmed npm that also reifies `node_modules`
  **Location**: Phase 2 Changes Required
- 🔵 **Security**: The lock-diff criteria do not check where the moved
  entries resolve from
  **Location**: Phase 2 Automated Verification
- 🔵 **Compatibility**: npm and the registry can move, so the
  exact-version criteria may not reproduce
  **Location**: Phase 2; Desired End State
- 🔵 **Test Coverage**: The audit check cannot see advisories below high
  severity
  **Location**: Phase 2 Automated Verification
- 🔵 **Architecture**: Known structural fragilities are deferred but not
  captured as work items
  **Location**: What We're NOT Doing; D2, D5
- 🔵 **Architecture**: The build baseline assumes all phases land together
  **Location**: Phase 2 and Phase 4 Manual Verification

#### Suggestions

- 🔵 **Test Coverage**: Show the lapse check failing first, and make it
  automated (Phase 3)
- 🔵 **Test Coverage**: The crash this fix prevents is never reproduced
  on the real lock (Testing Strategy)
- 🔵 **Security**: Quote the advisory's patched range in the pull request
  description (Phase 2)
- 🔵 **Compatibility**: Recreate open Dependabot lock pull requests after
  merging (Migration Notes)

### Strengths

- ✅ The lock move stays inside declared semver ranges. There are no
  `overrides`, no `audit fix` and no `package.json` change, so the trust
  and compatibility surface is four entries.
- ✅ The root cause is traced through component coupling: `rehype-raw`
  runs ahead of an unguarded Expressive Code read, and hast-util-raw 9.2.x
  drops an empty text node.
- ✅ The SKILL.md line numbers, the fence pairing and the blank-line
  arithmetic are all correct.
- ✅ The gate's empty-list behaviour is already tested, including
  `test_the_repository_ignore_list_parses` against the real file.
- ✅ The comparison tool is standard-library only and independent of the
  packages under change. Both builds come from jj workspaces, so
  `lastUpdated` matches.
- ✅ The Decision Log states every tradeoff with its cost.
- ✅ Checking `entities` 9's engines floor and keeping the nested
  `entities@4.5.0` covers the major bump's reach.

### Recommended Changes

1. **Make phase dependencies explicit** (addresses: Phases 1 and 3 cannot
   go green; baseline assumes all phases land together). Ship the three
   phases as ordered commits in one pull request. State what `docs:check`
   is expected to do at each phase.
2. **Pin the base** (addresses: baseline drift). Record the `main@origin`
   commit, confirm the fix descends from it, and rebuild if it moves.
3. **Reinstall with the pinned npm explicitly, and write only the lock
   with npm 11** (addresses: deps:install skip, floating writer). Use
   `npx -y npm@11.21.3 update --package-lock-only`, then
   `mise exec -- npm --prefix docs-site ci`.
4. **Replace eyeballed checks with scratchpad scripts** (addresses: lock
   diff by eye, block-order check, empty-fence regex, registry origin).
5. **Add a check for audit findings at every severity, the lapse check
   failing first, a throwaway crash reproduction, follow-up work items,
   the advisory range, and a Dependabot note** (addresses: the remaining
   minors and suggestions).

## Per-Lens Results

### Architecture

**Summary**: The plan is tightly scoped and records its tradeoffs
explicitly. Its main weakness is the "independently mergeable" claim,
because every branch shares the same failing audit lane. The
docs-pipeline fragility is left in place under D5 and is not recorded
anywhere durable.

**Strengths**: in-range move with no change to the dependency graph;
root cause traced through component coupling; the gate design is reused
unchanged; the Decision Log records the debt; the measuring tool is
independent of the change.

**Findings**:
- 🟡 major / high, Implementation Approach; Phase 1/3 criteria: Phases 1
  and 3 cannot go green in CI alone. `check-docs` is a required job, and
  `mise run check` leaves out `docs:check`.
- 🔵 minor / high, baseline: the baseline assumes all phases land
  together, so the `22 20` expectation breaks if they merge separately.
- 🔵 minor / medium, NOT doing; D2/D5: the empty-fence guard and the npm
  alignment are not captured as follow-up work items.
- 🔵 suggestion / low, Phase 2: `deps:install:docs` may skip the
  pinned-npm reinstall.

### Correctness

**Summary**: The causal story holds. The risks are in the verification
setup: the baseline's base, a no-op reinstall, and a weak fence regex.

**Strengths**: the SKILL.md edit is described correctly; the empty-list
gate reasoning is sound; the phase order keeps every tree buildable; the
Phase 1 comparison expectation is correct.

**Findings**:
- 🟡 major / medium, baseline: the fix is never shown to descend from the
  `main@origin` baseline.
- 🔵 minor / medium, Phase 2: `deps:install:docs` is probably skipped as
  fresh.
- 🔵 minor / medium, Phase 1: the empty-fence regex can give a false
  positive and misses some forms.
- 🔵 minor / high, Approach: "independently mergeable" contradicts the
  stated dependencies.
- 🔵 suggestion / medium, Phase 1/2: the block-order check is manual.

### Test Coverage

**Summary**: The checks fit a content, lock and config change. The gaps
are in how sharply some checks discriminate.

**Strengths**: no new unit tests is the right call; the comparator is
standard-library only; the `npm ci` check targets D2's risk; the
`--today` probe exists.

**Findings**:
- 🔵 minor / high: nothing runs the "20 blocks match in order" check.
- 🔵 minor / medium: the `rg` pattern covers less than the acceptance
  criterion.
- 🔵 minor / high: the lock-diff and byte-identical checks are done by
  eye.
- 🔵 minor / medium: the audit check cannot see lower severities.
- 🔵 minor / medium: the baseline can move away from the fix's base.
- 🔵 suggestion / medium: show the lapse check failing first, and
  automate it.
- 🔵 suggestion / low: the crash is never reproduced on the real lock.

### Compatibility

**Summary**: The move fits the declared ranges. `entities` 9's engines
floor is met by Node 22.23.4, and the nested `entities@4.5.0` is
unaffected. The risks are the npm 10/11 interplay, drift, and the narrow
fence scan.

**Strengths**: no peer or range conflicts; `dom-serializer` is isolated;
the engines floor is checked; the full-site comparison; the `libc` fields
are kept.

**Findings**:
- 🔵 minor / high: the `npm ci` "lock unchanged" guard cannot fail.
- 🔵 minor / medium: npm@11 and the registry float.
- 🔵 minor / medium: the empty-fence scan misses forms.
- 🔵 suggestion / medium: open Dependabot lock pull requests will
  conflict.

### Security

**Summary**: The plan is sound. The minimal in-range move strengthens
the gate, and the audit is re-run before merge. What remains is
supply-chain exposure in the lock-writing step.

**Strengths**: a small, reviewable diff; ignore removal makes the gate
stricter; `npm ci` integrity checking; the live re-audit; the
`main@origin` baseline.

**Findings**:
- 🔵 minor / medium: the floating, auto-confirmed npm also reifies
  `node_modules`.
- 🔵 minor / medium: nothing checks the `resolved` origin of the moved
  entries.
- 🔵 suggestion / low: quote the advisory's patched range.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-22T01:01:13+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Architecture + Correctness**: Phases 1 and 3 cannot go green in CI
  on their own — Resolved. The plan now uses three ordered commits in one
  pull request and states each phase's audit behaviour.
- 🟡 **Correctness + Test Coverage + Architecture**: Baseline drift from
  `main@origin` — Resolved. The baseline revision is recorded, the fix
  is checked to descend from it, and the baseline is rebuilt if `main`
  moves.
- 🔵 **Correctness + Architecture**: `deps:install:docs` skip — Resolved
  by an explicit `mise exec -- npm --prefix docs-site ci`.
- 🔵 **Compatibility + Test Coverage**: Lock diff checked by eye, and an
  `npm ci` guard that cannot fail — Resolved by `compare_locks.py`. The
  `npm ci` exit status is now the stated guard.
- 🔵 **Correctness + Test Coverage + Compatibility**: Narrow empty-fence
  regex — Resolved by the CommonMark-aware `find_empty_fences.py`,
  checked against the baseline first.
- 🔵 **Test Coverage + Correctness**: Manual block-order check — Resolved
  by `BLOCKS-ORDER`.
- 🔵 **Security + Compatibility**: Floating npm that reifies
  `node_modules` — Resolved by `npm@11.21.3 --package-lock-only`.
- 🔵 **Security**: `resolved` origin unchecked — Resolved.
- 🔵 **Compatibility**: Exact versions may not reproduce — Resolved.
  Newer in-range versions are accepted and recorded.
- 🔵 **Test Coverage**: Lower-severity audit findings invisible —
  Resolved.
- 🔵 **Architecture**: Follow-ups not captured — Resolved. Phase 4
  creates the work items.
- 🔵 **Architecture**: Baseline assumes phases land together — Resolved.
- 🔵 Suggestions (lapse check red-first, crash reproduction, advisory
  range, Dependabot) — Resolved.

### New Issues Introduced

All of these were addressed in the plan after this pass:

- 🔵 **Security + Test Coverage + Compatibility**: `compare_locks.py`
  checked only `version`, `libc` and `resolved`. It now requires every
  other entry and top-level field to be deep-equal, and the four moved
  entries to differ only in `version`, `resolved`, `integrity`,
  `dependencies` and `engines`. This covers the untested
  `--package-lock-only` path.
- 🔵 **Test Coverage**: The failure paths of `compare_locks.py` and
  `BLOCKS-ORDER` were never run. Each now has a red run on a scratch
  copy.
- 🔵 **Architecture**: No step created the three commits. Each phase now
  ends with `jj commit`.
- 🔵 **Correctness**: `find_empty_fences.py` would read stale generated
  pages after `jj abandon @`. `docs:build` now runs again first.
- 🔵 **Correctness**: The stated reason for bypassing `deps:install:docs`
  was wrong. It has been reworded.
- 🔵 **Compatibility**: npm 11 ran outside the pinned Node. It now runs
  via `mise exec --`.
- 🔵 **Security**: Newer in-range releases were taken without a
  provenance check. Their publish date and publishers are now recorded,
  and the work stops if any is less than a week old.
- 🔵 **Compatibility**: The `shasum` comparison around `npm ci` cannot
  fail. It is kept, so that no check is lowered, and D2's Cost now cites
  the `npm ci` exit status instead of claiming the lock is checked for
  being unchanged.

### Assessment

Pass 2 found only minor issues and suggestions, and all of them have been
fixed. The plan is ready to implement.
