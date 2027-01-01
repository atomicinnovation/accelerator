---
type: "work-item"
id: "PP-1146"
external_id: "PP-1146"
aliases: ["draft-q6rfw0"]
title: "Move gix past the advisory on untrusted path protection"
date: "2027-01-01T16:04:30+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "high"
tags: ["dependencies", "security", "rust", "vcs"]
last_updated: "2027-01-01T16:04:30+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1146: Move gix past the advisory on untrusted path protection

**Kind**: Task
**Status**: Draft
**Priority**: High
**Author**: Toby Clemson

## Summary

Move `gix` from 0.85.0 to 0.90.0 or later, together with `jj-lib`, the Rust
toolchain and the `jj` command line tool, to clear GHSA-q54r-jf2p-rfr2. This
is the one open security alert in a package we ship. Our programs do not do
what the attack needs, so the priority is high but the work is not urgent.

## Context

**The attack.** `gix` reads `core.protectHFS`, `core.protectNTFS` and
`gitoxide.core.protectWindows` from a repository's own `.git/config` even
when it does not trust that repository. The attacker is another user who owns
a repository on a file system the victim also uses: a shared host, a network
mount, or a CI workspace that several jobs reuse. They switch the protection
off in `.git/config` and commit tree entries whose names are disguised forms
of `.git`, such as `GIT~1`. If the victim then lets a `gix` program write
that tree to a file system that ignores case, the entries land in the real
`.git` folder and can replace hooks or configuration. The next Git command
may then run the attacker's code. The advisory scores 7.3 (local, needs the
victim to act).

**We have the flawed code.** The advisory names `>= 0.63.0, <= 0.89.0`, and
the unfiltered reads are in the source of the locked 0.85.0. Its prose says
they came with 0.88.0, which is wrong.

**Our programs do not complete the attack.** All use of `gix` and `jj-lib`
in shipped code is in `cli/vcs-adapters`. It finds and opens repositories,
and reads their configuration, head, index, status and history. Two paths
come near:

- The git status builds an index from the head tree, which consults the
  flawed setting. That index stays in memory.
- The jj status snapshots the working copy, which writes blob and tree
  objects to the object store. It takes its names from files already on disk
  and never finishes the operation.

Neither writes a file, an index or a reference from a repository's tree, and
the attack needs such a write.

**What would change this judgement.** Any path where one of our programs
writes files from a repository through `gix` or `jj-lib`: a clone, a
checkout, a worktree, an index, an archive unpacked to disk, a merge written
to the working copy, or a jj operation that updates the working copy. If one
exists or is proposed, this item becomes urgent and comes first.

**The alert stays open until the fix.** We do not dismiss it, because the
package is shipped and the flawed code is in it. If the RustSec database
takes the advisory up, `deny:check` fails on every branch, and
`tasks/README.md` allows no ignore for a vulnerability. The work is then
urgent for that reason.

## Requirements

- Move these together, since they are one coupled set:
  - `jj-lib` from 0.43.0 to 0.47.1, the smallest known step that requires
    `gix` 0.90.0;
  - `gix` to `~0.90.0`;
  - Rust from 1.90.0 to 1.97.1, which `jj-lib` 0.47.1 requires;
  - the `jj` pin in `mise.toml` to the matching release;
  - `pollster` to 1.x, and any other package we pin to match `jj-lib`.
- Replace the matching on typed `gix` errors in
  `cli/vcs-adapters/src/library.rs`. `gix` 0.90.0 no longer has
  `discover::Error`, `open::Error` and the head errors as enums. A missing
  repository, a branch without a commit and a real failure must stay three
  different answers.
- Keep one version of `gix` and `jj-lib` in the lock, and settle each new
  duplicate the `deny.toml` rule reports. Remove the exceptions that no
  longer apply.
- Check by hand what `cli/Cargo.toml` says a `jj-lib` bump means: how jj
  finds its configuration, as `library/jj_config.rs` mirrors it.
- Add `accelerator-shortcut` to the list in `cli/deny.toml` of programs that
  link `gix`, measured as the others are. The list omits it, though
  `shortcut-cli` depends on `vcs-adapters`. Correct the sentence, in both
  `tasks/README.md` and `cli/deny.toml`, that says the closure reaches
  `accelerator-visualiser`, which the same list contradicts.

## Acceptance Criteria

- [ ] Given the new lock, when it is searched for `gix`, then it holds one
  version, 0.90.0 or later, and Dependabot closes the alert after the merge
  without a dismissal.
- [ ] Given a folder outside any repository, a repository without a commit,
  and a repository that cannot be read, when each is queried, then the
  answers are the same three as before, and a test pins each.
- [ ] Given repositories written by the new `jj` release, when the VCS
  adapter tests run, then they pass.
- [ ] Given the new graph, when `mise run deny:check` and the VCS library
  graph tests run, then they pass with no advisory ignore, and every
  remaining duplicate exception is used.
- [ ] Given `cli/deny.toml`, when its list is compared with the programs
  that depend on `vcs-adapters`, then every such program is listed with
  measured counts.
- [ ] Given the new notices, when `mise run notices:check` runs, then it
  passes.

## Open Questions

- Does a repository made by an older `jj` still read correctly, and does one
  written by the new `jj` stay usable for people on the older release?

## Dependencies

- Blocked by: nothing.
- Blocks: nothing.

## Assumptions

- No program of ours writes files from a repository through `gix` or
  `jj-lib`. Check this again at the start of the work.

## Technical Notes

- `gix` cannot move alone: `jj-lib` 0.43.0 requires 0.85, so a lone bump
  would leave the affected version in the lock beside the new one.
- A trial lock update succeeded for `jj-lib` 0.47.1 and 0.48.0. Nothing was
  compiled. Beside the `pollster` copy that the new pin removes, 0.47.1 adds
  one duplicate (`defmt`). 0.48.0 adds five more (the `jiff` family), which
  is why 0.47.1 is proposed. Both make the `digest`, `crypto-common`,
  `block-buffer` and `cpufeatures` exceptions unnecessary.
- `jj-lib` 0.47 is split into several crates (`jj-core`, `jj-git-backend`
  and others), so the snapshots of the dependency graph change too.
- "Library-backed VCS dependency pins" in `tasks/README.md` lists the pins
  and the tests that hold them together.

## Drafting Notes

- High and not urgent: a high advisory in a shipped package deserves a
  planned fix, but the bump touches the toolchain and every VCS answer, so
  haste would add more risk than it removes.

## References

- Advisory: https://github.com/advisories/GHSA-q54r-jf2p-rfr2
