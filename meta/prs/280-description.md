---
type: "pr-description"
id: "280"
title: "Clear the docs audit: drop a withdrawn ignore and patch DOMPurify"
date: "2026-12-05T16:03:16+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/280"
pr_number: 280
tags: ["docs-site", "security", "npm-audit", "dependencies"]
revision: "d0dbc42ba78b605c5f3bc59fe166985c738a61f6"
repository: "accelerator"
last_updated: "2026-12-05T16:03:16+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Clear the docs audit: drop a withdrawn ignore and patch DOMPurify

## Summary

`mise run docs:audit:check` fails on `main` for two separate reasons. This
PR fixes both. The ignore for the picomatch advisory passed its review-by
date, and GitHub has since withdrawn that advisory, so the ignore is
removed rather than re-dated. Removing it exposed a new high DOMPurify
advisory, which a lockfile-only bump to 3.5.1 fixes.

## Changes

- **Drop the picomatch ignore.** GHSA-fc5q-39xc-vjpf (picomatch ReDoS) was
  withdrawn on 2026-11-18, and `npm audit` no longer reports it. Its ignore
  in `docs-site/audit-ignores.toml` had a review-by date of 2026-12-01,
  which has passed, and that alone failed the check. The list is now
  `ignore = []`, and the header comment is kept.
- **Patch DOMPurify.** GHSA-hrxw-jjj6-2g2j (high) affects dompurify
  `<3.5.0`: with `SAFE_FOR_TEMPLATES` set, a nested `<form>` lets a
  template expression reassemble when sanitised output is reparsed. The
  docs site gets dompurify through rehype-mermaid → mermaid-isomorphic →
  mermaid. Mermaid asks for `^3.3.3`, which allows the patched version, so
  only `docs-site/package-lock.json` changes: dompurify moves from 3.4.17
  to 3.5.1.

## Context

No work item. This is CI upkeep on `main`.

## Testing

- [x] `mise run docs:audit:check` fails on `main`, first on the lapsed
      ignore and then, with the ignore removed, on GHSA-hrxw-jjj6-2g2j.
      With both commits it passes.
- [x] `npm --prefix docs-site ci` installs the edited lockfile, and
      `npm ls dompurify` resolves 3.5.1 under mermaid 11.17.2.
- [x] `mise run docs:check` passes, including the docs build, which
      renders mermaid diagrams through the patched dompurify.
- [x] `mise run check` passes.

## Notes for Reviewers

- I edited the three DOMPurify lockfile lines by hand. `mise run
  docs:audit:fix` would produce the same bump, but the pinned npm (10.9.9)
  also deletes every `libc` field from the lockfile. That is unrelated
  churn, so I left it out.
- `npm audit` still reports a low KaTeX advisory (GHSA-238p-pmpm-9mq7),
  reached through mermaid. The check blocks only on high and critical
  advisories, so it does not fail CI.

https://claude.ai/code/session_01HEhrwTattup35z74DCxH8L
