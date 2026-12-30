---
type: "pr-description"
id: "402"
title: "[PP-1137] Move js-yaml to patched releases to clear the docs audit"
date: "2026-12-30T23:36:58+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1137"
parent: "work-item:PP-1137"
relates_to: ["work-item:PP-1053", "work-item:PP-1060"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/402"
pr_number: 402
tags: ["docs", "dependencies", "security", "advisories", "ci"]
revision: "a63b4fc9a309706834ccd2f1f84c968dc2390744"
repository: "accelerator"
last_updated: "2026-12-30T23:36:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1137] Move js-yaml to patched releases to clear the docs audit

## Summary

`mise run docs:audit:check`, and with it the CI job "Check documentation
site", fails on every branch: npm audit reports
[GHSA-2xrw-5p2q-h55j](https://github.com/advisories/GHSA-2xrw-5p2q-h55j)
(high, uncontrolled resource consumption), published on 2026-12-30 at 21:02
UTC, against both `js-yaml` copies in the `docs-site` lock. This PR moves
both to their patched releases with a lock-only update. No advisory is
ignored.

## Changes

`docs-site/package-lock.json`, the only product change:

| Entry | Change | Affected | Published |
| --- | --- | --- | --- |
| `node_modules/js-yaml` | 4.3.2 → 4.3.3 | `>=4.0.0 <4.3.3` | 2026-12-06 |
| `node_modules/gray-matter/node_modules/js-yaml` | 3.15.2 → 3.15.3 | `>=3.0.0 <3.15.3` | 2026-12-06 |

- Only `version`, `resolved` and `integrity` change in each entry. Both
  still resolve from `registry.npmjs.org`.
- Both versions lie inside the ranges `docs-site/package.json` already
  declares, so it is unchanged, as is `docs-site/audit-ignores.toml`.
- No other lock file in the repository holds `js-yaml`.

The lock was written as in #328, inside `docs-site/`, with
`npx -y npm@11.21.3 update --package-lock-only js-yaml`.
`mise run docs:audit:fix` was tried first and discarded: it changed 1,818
lines of the lock, moving `@astrojs/mdx` and the Astro compiler among
others, stripped `libc` fields, and exited 1 on the moderate advisories
that remain.

## Testing

- [x] `mise run docs:audit:check` fails before the change, naming only
  GHSA-2xrw-5p2q-h55j, and exits 0 after it.
- [x] `npm ls js-yaml` shows only 4.3.3 and 3.15.3.
- [x] `mise run docs:check` exits 0 (120 pages built).
- [x] `mise run fix`, `mise run check` and the bare `mise run` exit 0.

## Notes for Reviewers

- The rest of the diff is the work item, its Linear sync record and this
  description.
- After merging, open pull requests need `main` in their branch for their
  documentation job to pass.

## Context

- Work item:
  `meta/work/PP-1137-the-js-yaml-advisory-fails-the-docs-audit.md`
- Earlier cases: PP-1053 (#323) and PP-1060 (#328)
