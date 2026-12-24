---
type: "plan-validation"
id: "2026-12-22-PP-1053-resolving-the-parse5-advisory-validation"
title: "Validation Report: Resolving the parse5 Advisory Implementation Plan"
date: "2026-12-22T01:45:59+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-22-PP-1053-resolving-the-parse5-advisory"
tags: ["docs", "dependencies", "security", "advisories", "ci", "parse5"]
last_updated: "2026-12-22T01:45:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Resolving the parse5 Advisory Implementation Plan

### Implementation Status

✓ Phase 1: Remove the leftover empty fences - Fully implemented
✓ Phase 2: Move parse5 to 8.1.1 - Fully implemented (the PR-description
  box is owned by the PR step)
✓ Phase 3: Remove the unused picomatch ignore - Fully implemented
✓ Phase 4: Full verification - Fully implemented (the PR-description and
  pre-merge audit boxes are owned by the PR and merge steps)

`main@origin` has not moved since the baseline revision
`7b7fb0f6ceeea5bf3e7c03f73d09eea0eabe330c` (re-fetched during validation),
and the fix descends from it, so the Phase 4 build comparison still holds.

### Automated Verification Results

Re-run during validation:

✓ `jj diff` of `skills/github/respond-to-pr/SKILL.md` against the baseline
  removes only the two empty fence pairs and their surplus blank lines
✓ `compare_locks.py` (baseline lock vs fix lock): only `entities`,
  `hast-util-from-html`, `hast-util-raw` and `parse5` move, to 9.0.0,
  2.1.0, 9.2.2 and 8.1.1
✓ `docs-site/package.json` unchanged
✓ `mise exec -- npm --prefix docs-site ci` exits 0 and leaves the lock's
  `shasum` unchanged
✓ `npm ls parse5 entities`: only `parse5@8.1.1`;
  `dom-serializer`'s `entities@4.5.0` unchanged
✓ `find_empty_fences.py docs-site/src/content/docs/` exits 0
✓ `docs-site/audit-ignores.toml` diff removes only the GHSA-fc5q-39xc-vjpf
  entry, leaving `ignore = []`
✓ `mise run docs:audit:check` exits 0 with no advisory or lapsed ignore
✓ `mise exec -- invoke docs.audit-check --today 2027-01-04` exits 0
✓ `mise run check` exits 0

Taken from the implementation's recorded evidence (tree unchanged since,
apart from `meta/` and sync state):

✓ `mise run docs:check` exits 0
✓ Bare `mise run` exits 0 (after one re-run for the known-flaky
  `a_killed_calls_request_still_spaces_the_next`)
✓ `compare_sites.py`: file sets equal, no `TEXT` differences, one
  `BLOCKS reference/skills/github/respond-to-pr/index.html 22 20` line and
  `BLOCKS-ORDER ok`
✓ Markup comparison: 33 pages differ raw, all holding tables; after
  hash normalisation and collapsing `>\s+<`, only respond-to-pr differs

### Code Review Findings

#### Matches Plan:

- The content fix, lock move and ignore removal are three commits in the
  planned order, each ending at a verified tree.
- The lock was written with `npx -y npm@11.21.3 update --package-lock-only`
  and keeps every `libc` field.
- No `overrides`, no `audit-ignores.toml` entry, no other package moved.
- Follow-ups PP-1054 (empty-fence guard) and PP-1055 (aligning the npm
  that writes the lock) are captured.

#### Deviations from Plan:

- Two extra `meta/`-only commits (follow-up capture, Phase 4 record).
  Syncing the follow-ups to Linear also changed
  `.accelerator/state/integrations/linear/last-sync.json`, outside the
  files the baseline-diff rule names; it is sync state, not part of the
  fix. Recorded in the plan's Deviations section.
- The follow-up box combined capture (done) and linking from the PR
  description (PR-owned); it was split so each box is earned separately.

#### Potential Issues:

- The advisory feed is live: a new high/critical advisory can fail the
  gate independently of this change before merge.
- `docs:audit:fix` under the pinned npm 10.9.9 would still strip the
  `libc` fields (tracked by PP-1055).

### Manual Testing Required:

1. PR step:
  - [ ] Quote the patched range (`parse5 >=8.1.1`) beside the installed
    version in the PR description
  - [ ] Link PP-1054 and PP-1055 from the PR description
  - [ ] List the table-whitespace markup differences and the two removed
    empty blocks; note the flaky-test re-run
2. Merge step:
  - [ ] Re-run `mise run docs:audit:check` just before merging
  - [ ] After merge, `@dependabot recreate` any open `docs-site` lock PR

### Recommendations:

- Use the collected notes for the PR description; they already carry the
  advisory range, versions, comparison results and follow-ups.
- Merge before any other change to `docs-site/package.json` or its lock.
