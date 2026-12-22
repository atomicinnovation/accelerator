---
type: "plan"
id: "2026-12-22-PP-1053-resolving-the-parse5-advisory"
title: "Resolving the parse5 Advisory Implementation Plan"
date: "2026-12-22T00:49:07+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1053"
parent: "work-item:PP-1053"
derived_from: ["codebase-research:2026-12-22-PP-1053-resolving-the-parse5-advisory"]
relates_to: ["work-item:PP-699", "work-item:PP-755"]
tags: ["docs", "dependencies", "security", "advisories", "ci", "parse5"]
revision: "1a18332b3d6581a8160f359d8a51eb49db1ad91c"
repository: "accelerator"
last_updated: "2026-12-22T01:45:59+00:00"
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
- The lock moves only four entries: `hast-util-from-html` 2.0.3 → 2.1.0,
  `hast-util-raw` 9.1.0 → 9.2.2, `parse5` 7.3.0 → 8.1.1 and `entities`
  6.0.1 → 9.0.0, the versions the research resolved; newer in-range
  releases are acceptable and recorded. It keeps every `libc` field, and
  `package.json` is unchanged.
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

Three small changes, committed in this order as three commits of one pull
request, so that every commit still builds: first the content fix (which
`main` already builds with), then the lock move (which needs it), then the
ignore removal. Each change is driven by a check that fails or would fail
before it: the crashing build, the failing audit, and the gate's lapse
rule. No Python changes are needed, so no new unit test is written; the
existing gate tests already cover an empty ignore list.

The phases are not independently mergeable through CI, and the plan does
not pretend otherwise. `docs:audit:check` fails on every branch until the
lock moves, and the required `check-docs` CI job runs it, so:

- Phase 1 builds and passes everything except the audit, which still
  fails on parse5 alone (the pre-existing failure). It could merge alone
  only with that failure accepted.
- Phase 2 requires Phase 1: on the parse5-8 lock the empty fences crash
  `docs:build`.
- Phase 3 does not depend on the others for its content, but its audit
  criterion holds only once Phase 2 is in.

### The comparison baseline

The build comparison uses the Python standard-library script from the
research document (section "Comparing two builds with tools the repo
already has"), saved to the session scratchpad as `compare_sites.py`, never
committed. It is extended (still in the scratchpad) to print, for every
page whose block lists differ, `BLOCKS-ORDER ok` when the blocks missing
from the fix are all empty strings and
`[b for b in main_blocks if b] == fix_blocks`, and `BLOCKS-ORDER FAIL`
otherwise.

`main`'s build comes from a temporary jj workspace, a sibling of this one
under `workspaces/`, built from `main@origin` (never a local `main`,
which may lag or carry unpushed changes). From this workspace:

```bash
jj git fetch
jj rebase -b @ -d main@origin
jj workspace add ../parse5-baseline --name parse5-baseline -r main@origin
cd ../parse5-baseline && mise trust && mise run docs:build
```

Record the `main@origin` commit id the baseline was built from (the
*baseline revision*). Recorded in Phase 1:
`7b7fb0f6ceeea5bf3e7c03f73d09eea0eabe330c`. Every comparison in this
plan is against that baseline, so the expected result is the same
whichever phase it follows.
Before each comparison, confirm that the fix still descends from the
baseline revision, with `jj log -r '<baseline revision> & ::@'`
non-empty, and that `jj diff --from <baseline revision> --to @ --stat`
touches only the files this plan changes (and `meta/`). If `main@origin`
has moved and the fix is rebased onto it, run `jj new main@origin` in the
baseline workspace, rebuild it, and record the new baseline revision.

Build the fix's tree with `mise run docs:build` in this workspace, then
`python3 <scratch>/compare_sites.py ../parse5-baseline/docs-site/dist docs-site/dist`.
When finished, run `jj workspace forget parse5-baseline` from this
workspace and delete `../parse5-baseline`.

### Scratchpad checks

Two more throwaway scripts sit next to `compare_sites.py`, also never
committed:

- `find_empty_fences.py <dir>` walks every `*.md`/`*.mdx` file under the
  directory line by line and follows CommonMark fences. An opening fence
  is up to three spaces of indent, then three or more backticks or
  tildes. The block closes at a fence of the same character, at least as
  long, with nothing after it but whitespace. The script prints
  `path:line` for every block whose body is empty or whitespace only, and
  exits non-zero if it finds any. Before relying on it, run it on the
  baseline workspace's generated `docs-site/src/content/docs/` and
  confirm it reports exactly the two respond-to-pr fences.
- `compare_locks.py <base-lock> <fix-lock>` loads both locks as JSON. It
  fails unless all of the following hold:
  - every top-level key other than `packages` is equal;
  - the `packages` key sets are identical;
  - every entry other than `node_modules/hast-util-from-html`,
    `node_modules/hast-util-raw`, `node_modules/parse5` and
    `node_modules/entities` is deep-equal in both locks;
  - those four differ only in `version`, `resolved`, `integrity`,
    `dependencies` and `engines`;
  - each of the four's `resolved` starts with
    `https://registry.npmjs.org/`.

  Read the base lock with
  `jj file show -r <baseline revision> docs-site/package-lock.json`.
  Before relying on it, confirm it fails on a scratch copy of the fix
  lock with one `libc` field deleted and one unrelated `version` bumped.
- The `BLOCKS-ORDER` extension is likewise first shown to print
  `BLOCKS-ORDER FAIL`, on a scratch copy of the fix's respond-to-pr page
  with two non-empty blocks swapped.

Each phase ends, once its success criteria pass, with
`jj commit -m "<phase summary>"`, so every commit boundary is a verified
tree.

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

- [x] `jj diff skills/github/respond-to-pr/SKILL.md` shows only the removed
  fence lines and their surplus blank lines.
- [x] `find_empty_fences.py` reports the two respond-to-pr fences on the
  baseline's generated pages. After `mise run docs:generate` here, it
  exits 0 on `docs-site/src/content/docs/`.
- [x] `mise run docs:generate:check` exits 0.
- [x] `mise run docs:build` exits 0 (still on the parse5-7 lock).
- [x] `mise run docs:audit:check` fails naming only
  `GHSA-wp8c-jm64-5g84 parse5`, the pre-existing failure Phase 2 removes.
- [x] `mise run check` exits 0.
- [x] `compare_sites.py` against the baseline reports equal file sets, no
  `TEXT` differences, one `BLOCKS` line
  (`reference/skills/github/respond-to-pr/index.html 22 20`) and
  `BLOCKS-ORDER ok` for it. That shows the two missing blocks are the
  empty ones and the other 20 match `main`'s in order.

#### Manual Verification:

- [x] The rendered respond-to-pr page reads correctly around both edits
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
mise exec -- npx -y npm@11.21.3 update --package-lock-only hast-util-from-html hast-util-raw
```

npm 11.21.3 is the release the research validated. `--package-lock-only`
limits the unpinned writer to the lock, so it neither reifies
`node_modules` nor runs install scripts. Then, from the workspace root,
install with the pinned toolchain:

```bash
mise exec -- npm --prefix docs-site ci
```

The explicit `npm ci` is used instead of `mise run deps:install:docs` so
that the pinned npm visibly installs from the new lock in this step,
rather than depending on mise's freshness check. The research ran the
update without `--package-lock-only`; `compare_locks.py` is what shows
that the lock-only run produces the same four-entry result. Expected diff: about 32 lines, covering each of the four entries'
`version`, `resolved` and `integrity`, the `parse5` ranges in
`hast-util-from-html` and `hast-util-raw`, the `entities` range in
`parse5`, and the `engines` of `entities`.

If `npm update` picks newer versions than those in Desired End State,
still within `hast-util-from-html` 2.1.0+ and `hast-util-raw` 9.2.2+,
keep them. Record the actual versions and judge them by the same
criteria; do not force the listed ones. For each newer version, record
its publish date and publishers
(`npm view <package>@<version> time maintainers`) in the pull request
description. If any is less than a week old, stop and report it rather
than take it.

### Success Criteria:

#### Automated Verification:

- [x] `compare_locks.py` against the baseline revision's lock passes:
  every other entry and top-level field is unchanged, and the four moved
  entries differ only in the allowed fields, with `resolved` on
  `registry.npmjs.org`.
- [x] `jj diff docs-site/package.json` is empty.
- [x] With the pinned toolchain,
  `mise exec -- npm --prefix docs-site ci` exits 0, and
  `shasum docs-site/package-lock.json` is the same before and after it.
  This runs before the checks below, so they test a tree the pinned npm
  installed.
- [x] Inside `docs-site/`, `npm ls parse5` lists only `parse5@8.1.1` (or
  the recorded newer version), and `npm ls entities` shows
  `dom-serializer/node_modules/entities@4.5.0` unchanged.
- [x] `mise run docs:audit:check` exits 0 and its output names neither
  GHSA-wp8c-jm64-5g84 nor `parse5`, `hast-util-from-html` or
  `hast-util-raw`.
- [x] `npm --prefix docs-site audit --json` has no `vulnerabilities`
  entry for `parse5`, `hast-util-from-html` or `hast-util-raw` at any
  severity.
- [x] `mise run docs:check` exits 0.
- [x] `mise run check` exits 0.
- [x] `compare_sites.py` against the baseline reports equal file sets, no
  `TEXT` differences, only the
  `reference/skills/github/respond-to-pr/index.html 22 20` `BLOCKS` line,
  and `BLOCKS-ORDER ok` for it.

#### Manual Verification:

- [x] The crash this phase avoids is reproduced on the committed lock.
  Run `jj new` and then
  `jj restore --from <baseline revision> skills/github/respond-to-pr/SKILL.md`.
  `mise run docs:build` should fail with `rehype-expressive-code`'s
  "Cannot read properties of undefined (reading 'type')". Then run
  `jj abandon @`, and confirm that
  `jj diff --from <baseline revision> --to @ --stat` again lists
  `skills/github/respond-to-pr/SKILL.md` and
  `docs-site/package-lock.json`. The generated pages are gitignored and
  still hold the restored fences, so run `mise run docs:build` again: it
  regenerates them and restores `dist`. Then confirm that
  `find_empty_fences.py` passes.
- [x] The pull request description quotes the advisory's patched range
  (`parse5 >=8.1.1`) beside the installed version. Owned by the PR step.
- [x] After normalising content-hashed asset names and collapsing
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

- [x] `jj diff docs-site/audit-ignores.toml` removes only the
  GHSA-fc5q-39xc-vjpf entry and adds nothing.
- [x] Before the edit,
  `mise exec -- invoke docs.audit-check --today 2027-01-04` (past the old
  review-by) fails naming `GHSA-fc5q-39xc-vjpf (2027-01-03)` as lapsed.
  After the edit the same command exits 0. This shows that the `today`
  parameter reaches the lapse rule, and that the rule no longer has
  anything to fail on.
- [x] `mise run docs:audit:check` exits 0 and reports no lapsed ignore
  (with Phase 2 in).
- [x] `mise run test:unit:tasks --filter audit` passes. These are the
  gate's tests: they cover an empty list, and
  `test_the_repository_ignore_list_parses` reads the edited file.
- [x] `mise run check` exits 0.

---

## Phase 4: Full verification

### Overview

Confirm the whole change meets the definition of done and gather what the
pull request description must list.

### Success Criteria:

#### Automated Verification:

- [x] `mise run docs:check` exits 0 (audit, build, generate check).
- [x] The bare `mise run` exits 0 end-to-end.
- [x] The fix still descends from the baseline revision. If not, it is
  rebased and the baseline rebuilt. A final `compare_sites.py` run then
  gives the Phase 2 result, including `BLOCKS-ORDER ok`.

#### Manual Verification:

- [ ] `mise run docs:audit:check` is re-run just before merging, since the
  advisory feed is live. Owned by the merge step.
- [x] Two follow-up work items are captured with
  `/accelerator:create-work-item`. One is a named guard against empty
  fenced blocks in `SKILL.md` files (PP-1054). The other is aligning the
  npm that writes `docs-site/package-lock.json` with the pinned toolchain
  (PP-1055), since `mise run docs:audit:fix` under npm 10.9.9 would strip
  the `libc` fields again.
- [x] Both follow-ups are linked from the pull request description. Owned
  by the PR step.
- [x] The pull request description lists the table-whitespace markup
  differences, the two removed empty blocks, and any failure that the work
  item says does not count against it (an unrelated advisory, or a lane
  outside `docs-site/` that also fails on `main`). Owned by the PR step.
- [x] The temporary `parse5-baseline` jj workspace is forgotten and its
  directory deleted.

---

## Deviations from the Plan

- Beyond the three change commits, two `meta/`-only commits were added:
  one capturing the follow-ups PP-1054 and PP-1055, one recording
  Phase 4. Capturing the follow-ups synced them to Linear, which also
  changed `.accelerator/state/integrations/linear/last-sync.json`, a file
  outside `meta/` that the baseline-diff rule did not anticipate. It is
  sync state, not part of the fix.
- The first bare `mise run` failed only on the known-flaky
  `a_killed_calls_request_still_spaces_the_next` test in
  `accelerator-research`; the re-run exited 0 end to end.
- No newer in-range release than the listed versions was resolved, so no
  publish-date or maintainer check was needed.

## Testing Strategy

### Unit Tests:

- None new: the change is content, lock data and configuration. The gate's
  behaviour with an empty ignore list is already pinned by
  `tests/unit/tasks/test_docs_audit_check.py`.

### Integration Tests:

- `docs:build` is the regression test for the crash. It fails on the
  parse5-8 lock while the empty fences remain (reproduced once in
  Phase 2) and passes once they are gone.
- `docs:audit:check` is the test for the advisory and for the ignore list.
  `--today 2027-01-04` is shown failing and then passing.
- `find_empty_fences.py`, `compare_locks.py` and `compare_sites.py` are
  throwaway scratchpad checks. Each is first shown to detect the known
  case on the baseline.

### Manual Testing Steps:

1. Build `main@origin` in the baseline workspace and the fix here.
2. Run `compare_sites.py` and check the single expected `BLOCKS` line and
   `BLOCKS-ORDER ok`.
3. Preview the respond-to-pr page and read both edited spots.

## Performance Considerations

None.

## Migration Notes

Blocked pull requests rebase onto this change to go green. Merge it before
any other change to `docs-site/package.json` or
`docs-site/package-lock.json` so the lock diff stays minimal. After it
merges, ask Dependabot to recreate any open `docs-site` lock pull request
(`@dependabot recreate`). Each recreated pull request's own `docs:check`
must then pass, and its diff must leave `parse5` at 8.1.1 or later.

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
- **Cost**: a tool outside the pinned toolchain
  (`npx -y npm@11.21.3 update --package-lock-only`) writes the lock. It is
  guarded by `compare_locks.py` and by the criterion that the pinned npm's
  `npm ci` accepts the lock and installs from it.
- **Enforced at**: `docs-site/package-lock.json`
- **Pinned by**: Phase 2's `compare_locks.py` and `npm ci` criteria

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
