---
type: "pr-description"
id: "287"
title: "Move serde_json past the RawValue advisories"
date: "2026-12-07T21:08:14+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/287"
pr_number: 287
tags: ["dependencies", "security", "cargo-deny"]
revision: "7b57cd51b200078ec902d729b91fd9c684c87bce"
repository: "accelerator"
last_updated: "2026-12-07T21:08:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Move serde_json past the RawValue advisories

## Summary

`mise run deny:check` fails on `main`. `serde_json` 1.0.151 is affected by
two advisories, and both are fixed in 1.0.157. This PR moves the `cli/`
workspace to 1.0.157 so cargo-deny passes again.

The advisories:

- **RUSTSEC-2026-0649**: a `RawValue` deserialized from a `Map` skips JSON
  validation.
- **RUSTSEC-2026-0650**: parsing a `Value` from untrusted input can
  overflow the stack.

## Changes

- **`cli/Cargo.lock`**: `serde_json` 1.0.151 → 1.0.157, made with
  `cargo update -p serde_json`. No other package moved.
- **`licenses/accelerator-third-party-notices.txt`**: regenerated with
  `mise run notices:update`. Only the `serde_json` version line changes.

No manifest changes. The `Cargo.toml` requirements already allow 1.0.157.

## Context

This PR will become the base of the existing stack, #275 and above. It
replaces #280 in that position. `main` already carries #280's fixes.

## Testing

- [x] `mise run deny:check` passes: `advisories ok, bans ok, licenses ok,
  sources ok`.
- [ ] Full `mise run`. The first run passed every lane except
  `test:integration:design-automation`. That lane timed out after 900s
  while downloading its release driver archive from GitHub. Run on its
  own, it passed (exit 0).
- [ ] A second full run failed in `test:integration:dev` with
  SIGKILL-escalation timing errors. The machine's load average was about
  629 at the time because of an unrelated build. The same lane had passed
  in the first run.

The two unchecked items failed because of the network and machine load,
not because of this change. Every lane has passed at least once on this
commit, but no single full `mise run` has finished green. CI is the clean
confirmation.

## Notes for Reviewers

- The change is limited to the lockfile and notices. No source code
  changes.
- #275 and the PRs above it will be restacked onto this branch in place
  of #280.
