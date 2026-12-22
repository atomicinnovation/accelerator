---
type: "plan"
id: "2026-12-22-PP-1053-resolving-the-parse5-advisory"
title: "Resolving the parse5 Advisory Implementation Plan"
date: "2026-12-22T00:49:07+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1053"
parent: "work-item:PP-1053"
derived_from: ["codebase-research:2026-12-22-PP-1053-resolving-the-parse5-advisory"]
relates_to: ["work-item:PP-699", "work-item:PP-755"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "parse5"]
revision: "1a18332b3d6581a8160f359d8a51eb49db1ad91c"
repository: "accelerator"
last_updated: "2026-12-22T00:49:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Resolving the parse5 Advisory Implementation Plan

## Overview

`mise run docs:audit:check` fails on every branch because the `docs-site`
lock pins `parse5@7.3.0`, which GHSA-wp8c-jm64-5g84 (high) affects. The fix
moves `hast-util-from-html` and `hast-util-raw` to their parse5-8 releases
inside the ranges their dependents already declare. That move exposes two
leftover empty fenced code blocks in
`skills/github/respond-to-pr/SKILL.md`, which `rehype-expressive-code`
cannot render once `hast-util-raw` 9.2.x drops their empty text node, so
the empty fences go first. The now-unused picomatch ignore, which would
lapse and fail the gate on 2027-01-03, is removed too.

## Current State Analysis

- `docs-site/package-lock.json` locks `hast-util-from-html@2.0.3`,
  `hast-util-raw@9.1.0`, `parse5@7.3.0` and `entities@6.0.1`. The lock was
  last written by npm 11 (Dependabot) and carries `libc` fields on 20 Linux
  native-binding entries; the pinned Node 22.23.4 bundles npm 10.9.9, whose
  `npm update` strips them.
- `docs:audit:check` (`tasks/docs.py:42-79`) runs `npm audit --json` after
  `npm ci` and blocks on high/critical advisories not suppressed by a live
  entry in `docs-site/audit-ignores.toml`; a lapsed entry fails the gate
  even with no matching advisory.
- `docs-site/audit-ignores.toml` holds one entry, GHSA-fc5q-39xc-vjpf
  (picomatch), `review-by: 2027-01-03`. Run on 2026-12-22 against `main`'s
  tree with no ignores at all, the gate's own `parse_report` and
  `blocking_advisories` report only `GHSA-wp8c-jm64-5g84 parse5`; npm audit
  no longer lists picomatch (installed 4.0.7 and 2.3.2).
- `skills/github/respond-to-pr/SKILL.md:319-320` and `:358-359` are two
  `` ``` `` / `` ``` `` pairs with nothing between them, left by the
  2026-06-27 edit that moved the `AskUserQuestion` prose out of a fenced
  block. On `main` they render as two empty Expressive Code frames.
- `starlight-image-zoom` runs `rehype-raw` before `rehype-expressive-code`;
  `rehype-expressive-code` reads `code.children[0].type` unguarded (0.44.1
  locked, 0.44.4 latest).
- The generated reference pages under
  `docs-site/src/content/docs/reference/skills/` are gitignored and rebuilt
  by `docs:generate` on every `docs:build`, so no generated file is
  committed.

## Desired End State

- `skills/github/respond-to-pr/SKILL.md` has no empty fenced blocks and is
  otherwise unchanged.
- The lock moves exactly `hast-util-from-html` 2.0.3 → 2.1.0,
  `hast-util-raw` 9.1.0 → 9.2.2, `parse5` 7.3.0 → 8.1.1 and `entities`
  6.0.1 → 9.0.0, keeps every `libc` field, and `package.json` is
  unchanged.
- `docs-site/audit-ignores.toml` has an empty `ignore` list and its header
  comment.
- `mise run docs:check` and the bare `mise run` exit 0, and the built site
  matches `main`'s except for the two empty code frames and table
  whitespace.

### Key Discoveries:

- The unguarded read: `docs-site/node_modules/rehype-expressive-code/dist/index.js:12-20`.
- `rehype-raw` ahead of Expressive Code: `docs-site/node_modules/starlight-image-zoom/libs/processor.ts:15`.
- Gate logic: `tasks/shared/npm_audit.py:38-96`; an empty `ignore = []` is
  already exercised by `tests/unit/tasks/test_docs_audit_check.py`
  (`ignores()` with no entries).
- `docs:generate:check` (`tasks/docs.py:96-133`) compares page file sets
  only; removing fences cannot affect it.
- `lastUpdated: true` (`docs-site/astro.config.mjs:38`) reads VCS
  timestamps, so both comparison builds come from jj workspaces.

## What We're NOT Doing

- No `npm audit fix` and no whole-tree `npm update`.
- No `overrides` entry and no change to `docs-site/package.json`.
- No entry added to `docs-site/audit-ignores.toml`.
- No upgrade of `rehype-expressive-code`, `astro-expressive-code` or any
  other package outside the four.
- No guard against empty fences (a lint or a `sanitise_body` rule in
  `tasks/shared/skill_pages.py`); listed as a possible follow-up.
- No upstream patch to `rehype-expressive-code` or `hast-util-raw`.
- No pinning of npm in `mise.toml`.

## Implementation Approach

Three small changes, each independently mergeable, in an order where every
intermediate state still builds: first the content fix (which `main`
already builds with), then the lock move (which needs it), then the ignore
removal (independent of both). Each change is driven by a check that fails
or would fail before it: the crashing build, the failing audit, and the
gate's lapse rule. No Python changes are needed, so no new unit test is
written; the existing gate tests already cover an empty ignore list.

The build comparison uses the Python standard-library script from the
research document (section "Comparing two builds with tools the repo
already has"), saved to the session scratchpad as `compare_sites.py`, never
committed. `main`'s build comes from a temporary jj workspace:

```bash
jj workspace add --name parse5-baseline -r main <scratch>/baseline
cd <scratch>/baseline && mise trust && mise run docs:build
```

Build the fix's tree with `mise run docs:build` in this workspace, then
`python3 <scratch>/compare_sites.py <scratch>/baseline/docs-site/dist docs-site/dist`.
When finished, `jj workspace forget parse5-baseline` and delete the
directory.

## Phase 1: Remove the leftover empty fences

### Overview

Delete the two empty fence pairs so the site has no empty fenced blocks.
On its own this changes only `respond-to-pr`'s page, which loses its two
empty code frames.

### Changes Required:

#### 1. respond-to-pr skill

**File**: `skills/github/respond-to-pr/SKILL.md`
**Changes**: delete lines 319-320 and 358-359, the two adjacent
`` ``` `` lines after each "Use the `AskUserQuestion` tool with two
options" list, together with the blank line that separates each pair from
the following prose, so a single blank line remains. Nothing else in the
file changes.

### Success Criteria:

#### Automated Verification:

- [ ] `jj diff skills/github/respond-to-pr/SKILL.md` shows only the removed
  fence lines and their surplus blank lines.
- [ ] After `mise run docs:generate`, a scan of every `*.md`/`*.mdx` under
  `docs-site/src/content/docs/` finds no fenced block with nothing between
  its fences (for example
  `rg -U --pcre2 '^```[^\n]*\n```$' docs-site/src/content/docs` returns
  nothing).
- [ ] `mise run docs:generate:check` exits 0.
- [ ] `mise run docs:build` exits 0 (still on the parse5-7 lock).
- [ ] `mise run check` exits 0.

#### Manual Verification:

- [ ] `compare_sites.py` against the `main` baseline reports equal file
  sets, no `TEXT` differences, and one `BLOCKS` line:
  `reference/skills/github/respond-to-pr/index.html 22 20`.
- [ ] The two blocks missing from that page are the empty ones (the other
  20 blocks' texts match `main`'s in order).
- [ ] The rendered respond-to-pr page reads correctly around both edits
  (`mise run docs:preview`).

---

## Phase 2: Move parse5 to 8.1.1

### Overview

Rewrite the lock with the targeted update, written by npm 11 so the diff
carries only the four moved entries.

### Changes Required:

#### 1. docs-site lock

**File**: `docs-site/package-lock.json`
**Changes**: inside `docs-site/`, run

```bash
npx -y npm@11 update hast-util-from-html hast-util-raw
```

then `mise run deps:install:docs` to reinstall from the new lock with the
pinned npm. Expected diff: about 32 lines, covering each of the four
entries' `version`, `resolved` and `integrity`, the `parse5` ranges in
`hast-util-from-html` and `hast-util-raw`, the `entities` range in
`parse5`, and the `engines` of `entities`.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run docs:audit:check` exits 0 and its output names neither
  GHSA-wp8c-jm64-5g84 nor `parse5`, `hast-util-from-html` or
  `hast-util-raw`.
- [ ] Inside `docs-site/`, `npm ls parse5` lists only `parse5@8.1.1`, and
  `npm ls entities` shows `dom-serializer/node_modules/entities@4.5.0`
  unchanged.
- [ ] `jj diff docs-site/package.json` is empty.
- [ ] Every package entry whose version changes in
  `jj diff docs-site/package-lock.json` is one of the four
  `node_modules/` entries; no entry is added or removed; no `libc` line
  changes.
- [ ] With the pinned toolchain, `npm --prefix docs-site ci` succeeds and
  `jj diff docs-site/package-lock.json` is unchanged by it (lock
  byte-identical before and after).
- [ ] `mise run docs:check` exits 0.
- [ ] `mise run check` exits 0.

#### Manual Verification:

- [ ] `compare_sites.py` against the `main` baseline reports equal file
  sets, no `TEXT` differences, and only the
  `reference/skills/github/respond-to-pr/index.html 22 20` `BLOCKS` line.
- [ ] After normalising content-hashed asset names and collapsing
  `>\s+<` to `><`, the only remaining difference is respond-to-pr's two
  empty blocks; the raw table-whitespace differences (newlines between
  table tags on the 33 pages holding Markdown tables) are recorded for the
  pull request description.

---

## Phase 3: Remove the unused picomatch ignore

### Overview

The gate no longer needs GHSA-fc5q-39xc-vjpf, and the entry would lapse on
2027-01-03 and fail the gate. Removing an ignore only strengthens the
check.

### Changes Required:

#### 1. Audit ignore list

**File**: `docs-site/audit-ignores.toml`
**Changes**: remove the picomatch entry, leaving the header comment and
`ignore = []`.

### Success Criteria:

#### Automated Verification:

- [ ] `jj diff docs-site/audit-ignores.toml` removes only the
  GHSA-fc5q-39xc-vjpf entry and adds nothing.
- [ ] `mise run docs:audit:check` exits 0 and reports no lapsed ignore.
- [ ] `mise run test:unit:tasks --filter audit` passes (the gate's
  tests, which already cover an empty list).
- [ ] `mise run check` exits 0.

#### Manual Verification:

- [ ] The audit gate run with `--today 2027-01-04` (past the old
  review-by) still passes:
  `mise exec -- invoke docs.audit-check --today 2027-01-04` (the task's own
  `today` parameter).

---

## Phase 4: Full verification

### Overview

Confirm the whole change meets the definition of done and gather what the
pull request description must list.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run docs:check` exits 0 (audit, build, generate check).
- [ ] The bare `mise run` exits 0 end-to-end.

#### Manual Verification:

- [ ] A final `compare_sites.py` run against the `main` baseline gives
  the Phase 2 result.
- [ ] `mise run docs:audit:check` is re-run just before merging, since the
  advisory feed is live.
- [ ] The pull request description lists the table-whitespace markup
  differences, the two removed empty blocks, and any failure that the work
  item says does not count against it (an unrelated advisory, or a lane
  outside `docs-site/` that also fails on `main`).
- [ ] The temporary `parse5-baseline` jj workspace is forgotten and its
  directory deleted.

---

## Testing Strategy

### Unit Tests:

- None new: the change is content, lock data and configuration. The gate's
  behaviour with an empty ignore list is already pinned by
  `tests/unit/tasks/test_docs_audit_check.py`.

### Integration Tests:

- `docs:build` is the regression test for the crash: it fails on the
  parse5-8 lock while the empty fences remain, and passes once they are
  gone.
- `docs:audit:check` is the test for the advisory and for the ignore list.

### Manual Testing Steps:

1. Build `main` in the baseline workspace and the fix here.
2. Run `compare_sites.py` and check the single expected `BLOCKS` line.
3. Preview the respond-to-pr page and read both edited spots.

## Performance Considerations

None.

## Migration Notes

Blocked pull requests rebase onto this change to go green. Merge it before
any other change to `docs-site/package.json` or
`docs-site/package-lock.json` so the lock diff stays minimal.

## Decision Log

Kept by implement-plan as this plan is implemented. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Fix the content defect rather than work around it

- **Decided in**: plan (the coordinator's decision, recorded in PP-1053's
  re-scope)
- **Status**: active
- **Alternatives**: fill each fence with a space (keeps the block count,
  but is a content hack); have `sanitise_body` drop empty fences (same
  output, more code); wait for an upstream guard in
  `rehype-expressive-code` or `hast-util-raw` (none exists at the latest
  releases); an `overrides` entry (still parse5 8, still crashes)
- **Why**: the empty fences are leftovers of a 2026-06-27 edit and render
  as meaningless empty frames on `main`; removing them is a fix in its own
  right and is the only empty-fence content on the site.
- **Cost**: respond-to-pr has exactly two fewer Expressive Code blocks than
  `main` (both empty); the work item's comparison criterion was amended to
  match, and its wrong Assumption (that unrelated packages caused the
  crash) corrected.
- **Enforced at**: `skills/github/respond-to-pr/SKILL.md`
- **Pinned by**: `docs:build`; the build comparison

### D2: Write the lock with npm 11

- **Decided in**: plan (the coordinator's decision)
- **Status**: active
- **Alternatives**: run the update with the pinned npm 10.9.9 and revert
  the 20 stripped `libc` fields by hand; pin npm 11 in `mise.toml` (out of
  scope)
- **Why**: Dependabot's npm 11 wrote the committed lock, so writing with
  npm 11 keeps the diff to the four moved entries.
- **Cost**: an unpinned tool (`npx -y npm@11`) writes the lock; guarded by
  the criterion that the pinned npm's `npm ci` installs from it without
  rewriting it.
- **Enforced at**: `docs-site/package-lock.json`
- **Pinned by**: Phase 2's lock-diff and `npm ci` criteria

### D3: Compare visible text with each tag replaced by a space

- **Decided in**: plan (the coordinator's decision, recorded in PP-1053's
  amended criterion)
- **Status**: active
- **Alternatives**: strip tags without a separator (reports 33 pages as
  different, purely from table-cell concatenation); ignore whitespace
  entirely (hides real word-joining changes)
- **Why**: parse5 7 foster-parents inter-cell newlines out of tables, so
  adjacent cell texts concatenate on `main`; treating tags as word
  separators compares what a reader sees.
- **Cost**: none beyond the reworded criterion.
- **Enforced at**: `compare_sites.py` (scratchpad, from the research
  document)
- **Pinned by**: the build comparison

### D4: Remove the unused picomatch ignore

- **Decided in**: plan (the coordinator's decision, conditional on the
  gate confirming the entry unused)
- **Status**: active
- **Alternatives**: re-date the entry (keeps a suppression nothing needs);
  leave it to lapse on 2027-01-03 (fails the gate on every branch)
- **Why**: on 2026-12-22 the gate's own `parse_report` and
  `blocking_advisories`, run over `main`'s `npm audit --json` with no
  ignores, blocked only on `GHSA-wp8c-jm64-5g84 parse5`; npm audit no
  longer reports GHSA-fc5q-39xc-vjpf. Removing an ignore only strengthens
  the check.
- **Cost**: if the advisory is re-published against the installed
  picomatch, the gate fails until it is re-assessed.
- **Enforced at**: `docs-site/audit-ignores.toml`
- **Pinned by**: `docs:audit:check`

### D5: No new guardrail against empty fences

- **Decided in**: plan (the coordinator's decision)
- **Status**: active
- **Alternatives**: a lint over `SKILL.md` files, or a `sanitise_body`
  rule in `tasks/shared/skill_pages.py`
- **Why**: keeps this item to the advisory and the defect that blocks it;
  `docs:build` already fails loudly on a new empty fence under parse5 8.
- **Cost**: the failure surfaces as an Expressive Code stack trace rather
  than a named rule; a guard is a possible follow-up.
- **Enforced at**: n/a
- **Pinned by**: n/a

## References

- Original work item: `meta/work/PP-1053-the-parse5-advisory-fails-the-docs-audit.md`
- Related codebase research: `meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
- Audit gate: `tasks/docs.py:42-79`, `tasks/shared/npm_audit.py`
- Task wiring: `mise.toml:106-172`, `mise.toml:905-911`
- Advisory: https://github.com/advisories/GHSA-wp8c-jm64-5g84
