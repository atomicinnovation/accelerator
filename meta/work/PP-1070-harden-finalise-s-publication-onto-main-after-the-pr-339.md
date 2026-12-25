---
type: "work-item"
id: "PP-1070"
external_id: "PP-1070"
aliases: ["draft-0k47h9"]
title: "Harden Finalise's Publication onto Main After the PR #339 Review"
date: "2026-12-24T18:27:56+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "draft"
kind: "task"
priority: "low"
relates_to: ["work-item:PP-1033"]
tags: ["release", "prerelease-finalise"]
last_updated: "2026-12-24T18:27:56+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1070: Harden Finalise's Publication onto Main After the PR #339 Review

**Kind**: Task
**Status**: Draft
**Priority**: Low
**Author**: Toby Clemson

## Summary

The review of PR #339 (finalise merging its version bump into a moved
`main`) left a handful of structural findings that were not worth holding
that PR for. Each one is either a gap in what a failure says, a branch that
cannot be reached, or a guarantee that is enforced outside the code that
claims it. This task closes them.

## Context

PR #339 made `prerelease:finalise` and `release:finalise` merge the built
commit into a `main` that moved while the release compiled, through
`publish_onto_main` (`tasks/shared/main_publication.py`) over the
`ReleaseCheckout` adapter (`tasks/git.py`). The review's critical and
cheaper findings were fixed in that PR; these were deferred because each
changes a command, a message contract or the acceptance harness.

## Requirements

- A git failure raised by `push` itself on a retry (such as reading the
  origin URL) is translated into a `MainPublicationError` that says what
  reached the remote, instead of escaping untranslated.
- The trailing `raise AssertionError` after the push loop goes: exhausting
  the pushes falls out of the loop as `MainKeptMovingError`.
- Every push names its destination explicitly as
  `<commit>:refs/heads/main`, so `MainUpdate.merges` no longer chooses the
  refspec.
- The fail-closed messages agree on the next step: a rewritten `main` or an
  existing tag says to investigate, not to re-run; a frozen-file change
  keeps "re-run the release".
- The anonymous fetch after a rejection cannot pick up a token-bearing
  `url.<base>.insteadOf` rewrite from the checkout's config.
- The acceptance suite pushes at least once through the CI push
  environment (the token remote URL and the `GIT_CONFIG_COUNT` credential
  reset), not only the token-less `file://` push.
- The "post-stable prerelease was skipped" note appears only when the
  failing release is a stable one.

## Acceptance Criteria

- [ ] Given the second push's adapter raises `CheckoutCommandError`, when
      finalise runs, then it raises a `MainPublicationError` subclass whose
      message says nothing was pushed on that attempt.
- [ ] Given `publish_onto_main`, when its source is read, then no
      `AssertionError` is raised anywhere in it, and the four-push
      exhaustion test still passes.
- [ ] Given an uncontended release, when it pushes, then the command is
      `git push --porcelain --atomic <remote> <built-sha>:refs/heads/main
      'refs/tags/<tag>'`.
- [ ] Given each fail-closed error, when its message is read, then it ends
      with the next step a maintainer should take, and the rewritten-main
      and existing-tag messages never say "re-run".
- [ ] Given a checkout configured with
      `url.http://token@host/.insteadOf http://host/`, when `fetch_main`
      runs against a recording HTTP origin, then no request carries the
      token.
- [ ] Given `RELEASER_TOKEN` is set and the origin is a local HTTP remote,
      when the acceptance suite finalises, then the push authenticates
      through the token URL and no credential helper is consulted.
- [ ] Given a prerelease fails after publication, when its message is
      read, then it does not mention a post-stable prerelease.

## Open Questions

- Can `url.*.insteadOf` be neutralised per command, or must the fetch
  build a URL no configured base matches?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- The releaser app's ruleset bypass allows merge commits on `main`; if it
  does not, the merge path fails closed as `PushRefusedError` regardless of
  this task.

## Technical Notes

- `tasks/shared/main_publication.py` — `publish_onto_main`, the error
  classes and `reporting_an_unfinished_release`.
- `tasks/git.py` — `ReleaseCheckout.push`, `fetch_main`, `_anonymous_to`.
- `tests/integration/tasks/moving_main.py` — the real-git harness.
- Changing exception classes means changing their signatures in
  `tasks/shared/ci_timing/failure_signatures.toml`.

## Drafting Notes

- Grouped every deferred review finding into one low-priority task rather
  than one item each, since each is small and they touch the same files.
- Treated the explicit refspec as a refactor with a command-shape change,
  not a behaviour change: the remote outcome is the same.

## References

- Review: `meta/reviews/prs/339-review-1.md`
- Plan: `meta/plans/2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving.md`
- Related: PP-1033
