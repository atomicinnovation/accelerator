---
type: "pr-description"
id: "323"
title: "[PP-1053] Move parse5 to 8.1.1 to clear the docs audit"
date: "2026-12-22T01:48:44+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1053"
parent: "work-item:PP-1053"
relates_to: ["work-item:PP-1054", "work-item:PP-1055", "work-item:PP-1056"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/323"
pr_number: 323
tags: []
revision: "8fde31dcdcffa86c8017622376ebd18229525808"
repository: "accelerator"
last_updated: "2026-12-22T01:56:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1053] Move parse5 to 8.1.1 to clear the docs audit

## Summary

`mise run docs:audit:check` fails on `main` because the docs site locks
`parse5@7.3.0`, which a high-severity advisory now covers. This PR moves
the lock to `parse5@8.1.1` by updating the two hast utilities that pull it
in, removes two empty fenced blocks in the `respond-to-pr` skill that crash
the site build under the new `hast-util-raw`, and drops the picomatch audit
ignore the gate no longer needs.

## The advisory

- **GHSA-wp8c-jm64-5g84** (high), "parse5: denial of service through
  incorrect low-surrogate pairing" —
  https://github.com/advisories/GHSA-wp8c-jm64-5g84
- Affected: `parse5 >=7.0.0 <8.1.1`. Patched range: **`parse5 >=8.1.1`**.
- Installed after this PR: **`parse5@8.1.1`**, the only copy in the tree
  (`npm ls parse5`).

## Changes

### Lock (`docs-site/package-lock.json`)

Four entries move, and nothing else in the lock changes:

| Package | `main` | This PR |
| --- | --- | --- |
| `hast-util-from-html` | 2.0.3 | 2.1.0 |
| `hast-util-raw` | 9.1.0 | 9.2.2 |
| `parse5` | 7.3.0 | 8.1.1 |
| `entities` | 6.0.1 | 9.0.0 |

**`docs-site/package.json` is unchanged**: no new dependency and no
`overrides` entry. The locked `@astrojs/markdown-remark@7.3.1` already
admits `hast-util-from-html@2.1.0`. The nested
`dom-serializer/node_modules/entities@4.5.0` keeps its version.

The lock was written with npm 11 (`npx -y npm@11.21.3 update
--package-lock-only hast-util-from-html hast-util-raw`), the npm Dependabot
writes it with, so all 20 `libc` fields are kept. The pinned npm 10.9.9's
`npm ci` accepts the lock and leaves it byte-identical. The diff is 32
lines, covering the four entries only.

### Content fix (`skills/github/respond-to-pr/SKILL.md`)

Two empty fenced code blocks (a fence opened and closed on the next line)
are removed. A 2026-06-27 edit
left them behind when it moved the AskUserQuestion prose out of a fence.
Under `hast-util-raw` 9.2.x they crash `rehype-expressive-code` with
"Cannot read properties of undefined (reading 'type')". The crash
reproduces on the new lock with the fences restored.

### Audit ignores (`docs-site/audit-ignores.toml`)

The picomatch ignore (GHSA-fc5q-39xc-vjpf, review-by 2027-01-03) is
removed, leaving `ignore = []`. `npm audit` no longer reports it, and the
entry would have lapsed and failed the gate in January. No ignore was
added; the header comment now shows an entry's shape instead.

## Built-site comparison against `main`

The site was built from `main@origin` (`7b7fb0f6`) and from this PR, and the
two `dist/` trees compared:

- **Pages**: 120 HTML pages in each, with the same file set.
- **Visible text**: no page differs.
- **Expressive Code blocks**: only `reference/skills/github/respond-to-pr/`
  differs, **22 → 20 blocks**. The two blocks that go are the empty ones
  from the removed fences. The other 20 match `main`'s, in order.
- **Table whitespace markup**: the raw HTML of **33 pages** differs, and
  all 33 hold Markdown tables. The difference is the whitespace between
  table tags. parse5 7 foster-parented the newlines between cells out of
  the table, so adjacent cell texts ran together on `main`. parse5 8 keeps
  them inside the table. After normalising content-hashed asset names and
  collapsing `>\s+<` to `><`, only `respond-to-pr` still differs, by its
  two removed empty blocks.

## Testing

- [x] `mise run docs:audit:check` exits 0. Re-run just before raising this
  PR against the live advisory feed: it passed with 0 high and 0 critical.
- [x] `npm audit` leaves 9 moderate and 3 low findings (the
  astro/starlight/svgo/css-what chain, and katex/mermaid). They are below
  the gate's high/critical threshold, predate this change and are not
  touched.
- [x] `mise run docs:check` exits 0 (audit, build, generated-docs check).
- [x] `mise exec -- invoke docs.audit-check --today 2027-01-04` failed on
  the lapsed picomatch ignore before its removal and passes after.
- [x] `mise run test:unit:tasks --filter audit` passes.
- [x] The bare `mise run` exits 0 end to end (cli 8848/8848, tasks 8931
  passed).

**Failures that do not count against this PR**: none from an unrelated
advisory or a lane that also fails on `main`. The only test failure was the
known-flaky `accelerator-research::arxiv_pacing
a_killed_calls_request_still_spaces_the_next` on the first bare
`mise run`. Nextest stopped after it, and the re-run was green end to end.

## Context

- Work item: `meta/work/PP-1053-the-parse5-advisory-fails-the-docs-audit.md`
- Plan: `meta/plans/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
- Research:
  `meta/research/codebase/2026-12-22-PP-1053-resolving-the-parse5-advisory.md`
- Validation:
  `meta/validations/2026-12-22-PP-1053-resolving-the-parse5-advisory-validation.md`

### Follow-ups

- [PP-1054](https://github.com/atomicinnovation/accelerator/blob/main/meta/work/PP-1054-guard-against-empty-fenced-code-blocks-in-skill-md-files.md):
  guard against empty fenced code blocks in `SKILL.md` files, so the crash
  this PR fixes by hand cannot come back.
- [PP-1055](https://github.com/atomicinnovation/accelerator/blob/main/meta/work/PP-1055-align-the-npm-that-writes-the-docs-lock-with-the-pinned.md):
  align the npm that writes `docs-site/package-lock.json` with the pinned
  toolchain. `mise run docs:audit:fix` under npm 10.9.9 would strip the
  `libc` fields again.
- [PP-1056](https://github.com/atomicinnovation/accelerator/blob/main/meta/work/PP-1056-disagreement-prompt-in-respond-to-pr-keeps-its.md):
  move the Disagreement prompt's `AskUserQuestion` instruction in
  `skills/github/respond-to-pr/SKILL.md` out of its fence, as the other two
  prompts already are. Left out here because it changes the rendered page
  and this PR's build comparison.

## Notes for Reviewers

- The product change is small: the 32-line lock diff, the two removed
  fences and the emptied ignore list. The rest of the diff is the work
  item, research, plan, reviews, validation and the three follow-up work
  items, plus the Linear sync state that capturing the follow-ups updated.
- **Before merging**, re-run `mise run docs:audit:check`, since the
  advisory feed is live.
- **After merging**, comment `@dependabot recreate` on any open
  `docs-site` lock PR, so Dependabot rebuilds it on top of the new lock.
