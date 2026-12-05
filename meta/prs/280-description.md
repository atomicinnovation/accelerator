---
type: "pr-description"
id: "280"
title: "Clear the docs audit and cargo-deny: drop a withdrawn ignore, patch DOMPurify, leave a yanked crate"
date: "2026-12-05T16:03:16+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/280"
pr_number: 280
tags: ["docs-site", "cli", "security", "npm-audit", "cargo-deny", "dependencies"]
revision: "61627fd2107bd13c022d419ee6c3a50196c4c4e5"
repository: "accelerator"
last_updated: "2026-12-05T18:19:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Clear the docs audit and cargo-deny: drop a withdrawn ignore, patch DOMPurify, leave a yanked crate

## Summary

Two dependency checks fail on `main` for reasons unrelated to any code
change. This PR clears both. `docs:audit:check` fails on a lapsed ignore
for an advisory GitHub has since withdrawn. Removing it exposes a new high
DOMPurify advisory. Separately, `deny:check` fails because the locked
`pin-project-lite` has been yanked from crates.io. Each fix is a lockfile
or config change.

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
- **Move off the yanked pin-project-lite.** 0.2.17 was yanked from
  crates.io, which fails cargo-deny's advisories check (`error[yanked]`).
  0.2.18 is yanked too, so `cli/Cargo.lock` moves to 0.2.19, the only
  0.2.x release after 0.2.6 that is not yanked. Its MSRV is 1.37, well
  under the pinned Rust 1.90. `licenses/accelerator-third-party-notices.txt`
  names the version, so it is regenerated with `mise run notices:update`.
  The only change is that one line.

## Context

No work item. This is CI upkeep on `main`. Other open PRs fail
`deny:check` for the same yanked crate, and they can rebase onto this one.

## Testing

- [x] `mise run docs:audit:check` fails on `main`, first on the lapsed
      ignore and then, with the ignore removed, on GHSA-hrxw-jjj6-2g2j.
      With the fixes it passes.
- [x] `npm --prefix docs-site ci` installs the edited lockfile, and
      `npm ls dompurify` resolves 3.5.1 under mermaid 11.17.2.
- [x] `mise run docs:check` passes, including the docs build, which
      renders mermaid diagrams through the patched dompurify.
- [x] `mise run deny:check` fails on `main` with `error[yanked]` for
      pin-project-lite 0.2.17, and passes with 0.2.19.
- [x] `mise run check` passes, including `deny:check` and
      `notices:check`.

## Notes for Reviewers

- I edited the three DOMPurify lockfile lines by hand. `mise run
  docs:audit:fix` would produce the same bump, but the pinned npm (10.9.9)
  also deletes every `libc` field from the lockfile. That is unrelated
  churn, so I left it out.
- `npm audit` still reports a low KaTeX advisory (GHSA-238p-pmpm-9mq7),
  reached through mermaid. The check blocks only on high and critical
  advisories, so it does not fail CI.
- The pin-project-lite bump was made with `cargo update -p
  pin-project-lite --precise 0.2.19`, and no other crate in the lockfile
  moved.

https://claude.ai/code/session_01HEhrwTattup35z74DCxH8L
