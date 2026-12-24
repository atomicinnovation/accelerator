---
type: "pr-description"
id: "339"
title: "[PP-1033] Merge finalise's version bump into a main that moved"
date: "2026-12-24T17:31:57+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1033"
parent: "work-item:PP-1033"
relates_to: ["work-item:PP-1014", "work-item:PP-1036", "work-item:PP-1070"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/339"
pr_number: 339
tags: ["build-system", "ci", "release", "prerelease", "git", "ci-timing"]
revision: "89049de8a58079f5a7d0738b5d18affef56d67bc"
repository: "accelerator"
last_updated: "2026-12-24T18:29:42+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1033] Merge finalise's version bump into a main that moved

## Summary

`prerelease:finalise` and `release:finalise` commit the version bump (the
*built commit*), tag it, and push `main` and the tag in one atomic push. If
anyone merges to `main` during the hour-and-a-half compile, that push is
rejected and the prerelease is lost. With this PR, finalise reads the result
of its push for each ref. When `main` has moved, it merges the built commit
into the new tip and pushes that merge instead. It never rewrites anything.
When it cannot do this safely, it stops without publishing anything.

## What the change does

This is the design the maintainer approved:

- **Uncontended path unchanged.** When `main` has not moved, finalise makes
  one atomic push, today's command with `--porcelain` added. It does no fetch
  and no merge.
- **Merge into a moved `main`, off the working tree.** When the push is
  rejected because `main` moved, finalise:
  - fetches only `refs/heads/main`, anonymously, without deepening the depth-1
    clone;
  - checks that the new tip moved on from the push's base and still descends
    from it;
  - prints `main moved; merging into <tip>`;
  - builds a merge commit with `git merge-tree`/`commit-tree`, whose first
    parent is the new tip and whose second parent is the built commit, with
    message `Merge v<version> into main [skip ci]`;
  - pushes `main` to that merge together with the unchanged tag.

  This includes the in-flight case, where `main` moves after git has read the
  remote's refs but before receive-pack locks them.
- **The tag stays on the built commit.** The tag object is never recreated or
  moved.
- **The release comes from the built tree.** The GitHub release is created,
  uploaded and verified while the checkout is still at the built commit. Only
  after that, and only on the merge path, do the local `main` and working tree
  fast-forward to the pushed merge.
- **No force-push, rebase, amend or re-tag**, and no `--force-with-lease` or
  `+` refspec. Finalise makes at most **4 pushes** in all.
- **Fail closed.** In each of these cases finalise exits non-zero, says that
  nothing was pushed, and creates no release:
  - the merge conflicts (the message names the conflicted paths);
  - a stable release finds that `CHANGELOG.md` changed on `main` since
    `release:prepare` filed `[Unreleased]`;
  - `main` no longer contains the push's base, meaning its history was
    rewritten;
  - `main` moved before each of the 4 pushes (`main kept moving`);
  - git fails on the merge path;
  - any other refusal, such as an existing tag or a hook rejection.
- **Unknown outcomes are reported as unknown.** If a push ends without a
  definite status for every ref, or updates one ref while rejecting another,
  finalise says the outcome is unknown. It names the `main` commit it tried
  to push and the read-only `git ls-remote` that settles it. It does not
  claim that nothing was pushed.
- **The release is created only against the pushed tag.** `gh release
  create` runs with `--verify-tag`, so a tag GitHub cannot see fails the
  release instead of being created from `main`'s head, which may now be the
  merge.
- **A failure after publication says what is published.** If creating,
  uploading or verifying the release fails once `main` and the tag are out,
  finalise names `main`'s commit and the tag, says not to re-run, and points
  at a new recovery section in `tasks/README.md`, "Recovering a release
  finalise left unfinished".
- **CI timing tool.** It names each failure finalise can end with by the
  exception's qualified class name, in all three finalise steps (prerelease,
  stable and post-stable). `rejected-push` keeps its original pattern for
  logs from before `--porcelain`. The historical `race-rejected-pushes`
  figure stays 7.

## What does not change

- `.github/workflows/main.yml` is untouched.
- The prepare, sign and attest tasks are untouched. In `tasks/release.py`,
  only `_publish`, the two finalise tasks' calls and the two release kinds
  change.

## Changes

- `tasks/shared/push_report.py` (new, pure): parses
  `git push --porcelain` output into a `PushReport` and its `PushVerdict`.
- `tasks/shared/main_publication.py` (new): the bounded loop
  `publish_onto_main` over a `MainCheckout` protocol. It also holds the value
  types and the failures. Every failure under `MainPublicationError` says
  exactly what reached the remote.
- `tasks/git.py`: `ReleaseCheckout` replaces the `push` task and is the only
  code that runs git. It:
  - quotes the `RELEASER_TOKEN` URL;
  - bounds a dead push connection, and a stalled fetch, through the
    environment;
  - fetches anonymously whatever the checkout persisted: credential
    helpers, the unscoped `http.extraheader` and the one scoped to the
    origin URL are all reset, since a URL-scoped header survives an unscoped
    reset;
  - validates every object id it reads;
  - turns any git failure into `CheckoutCommandError`, carrying git's exit
    code and stderr, so an old git is told apart from a missing object.
- `tasks/release.py`: `_publish(context, kind)` composes publishing, the
  release from the built tree, and settling the checkout. `PRERELEASE` and
  `STABLE` (which freezes `CHANGELOG.md`) are defined beside prepare.
- `tasks/github.py`: `create_release` passes `--verify-tag`.
- `tasks/README.md`: the git 2.38 prerequisite and the recovery section.
- `tasks/shared/ci_timing/failure_signatures.toml`: one signature per
  finalise failure, matched on the exception's class name and scoped to the
  two finalise tasks, placed before `rejected-push`. The three layout-v1
  golden records carry the new signature file digest.
- `.accelerator/state/integrations/linear/last-sync.json` records Linear
  syncs of this PR's work items (PP-1033's refinement and PP-1070). It is
  state, not code.
- Tests: an in-memory unit suite for the loop and the report, recording-context
  unit tests for `ReleaseCheckout`, and the real-git acceptance suite
  `tests/integration/tasks/test_finalise_onto_a_moving_main.py` with its
  harness `moving_main.py`.

## Context

- Work item: `meta/work/PP-1033-make-prerelease-finalise-survive-main-moving.md`
- Plan: `meta/plans/2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving.md`
- Research: `meta/research/codebase/2026-12-24-PP-1033-prerelease-finalise-survive-main-moving.md`
- Validation: `meta/validations/2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving-validation.md`

## Testing

Verification is by real-git tests only. **No release job was run, approved or
cancelled.**

- [x] The acceptance suite runs every case for both finalise tasks against a
      real bare remote that refuses non-fast-forwards and a depth-1 `file://`
      clone. The CHANGELOG cases are the exception: each task runs its own.
      GitHub release calls are recorded in order with the remote's refs. The
      suite covers:
  - `main` not moved;
  - `main` moved by 1 commit;
  - `main` moved by a pull-request merge plus 20 commits, without
    deepening;
  - `fetch first` and `non-fast-forward` rejections;
  - a move while the push is in flight, using a waiting `pre-receive` hook
    and an outside mover;
  - success on the 4th push, and kept-moving after 4;
  - a clean change to a file the bump owns;
  - a conflict, and a clean merge followed by a conflict;
  - an existing tag, with and without a moved `main`;
  - hook rejections;
  - a dropped connection;
  - a rewritten `main`;
  - the stable and prerelease CHANGELOG cases.
- [x] Each phase's tests failed first for the stated reason, then passed.
- [x] `mise run check` and the bare `mise run` exit 0 on the stack rebased
      onto current `main`.
- [ ] Criterion 8, the field observation, is **observed after merge**. The
      maintainer counts real prerelease runs from the job logs and the CI
      timing tool's signatures, as the work item describes. The work item
      stays `in-progress` until then.

## Review response

Review 1 (`meta/reviews/prs/339-review-1.md`) was worked through in full:
the `--verify-tag` gap, git's lost stderr, the mixed updated-and-rejected
verdict, the CI timing signatures, the fail-closed acceptance helper (which
now also checks the tag object is unchanged and that every push only moved
`main` forward), the anonymous fetch, recovery guidance, a real-shell
expansion test of the token URL, and the `pop` on a property. The remaining
structural findings are deferred to PP-1070 (low priority): translating a
push failure on a retry, the unreachable `AssertionError`, an explicit
`<commit>:refs/heads/main` refspec on every push, consistent next steps
across fail-closed messages, `url.*.insteadOf` on the fetch, and an
acceptance push through the CI push environment.

Two things to confirm outside the code:

- **The releaser app's ruleset bypass must allow merge commits on `main`.**
  If `main` requires linear history, every release whose compile overlapped
  a merge fails closed as `PushRefusedError`. That publishes nothing and the
  message is accurate, but the merge path would never succeed.
- **A failed `release:finalise` skips the post-stable prerelease** in the
  same job, including when only `settle()` failed after publication. The
  "do not re-run" messages now say so, and that the next push to `main` cuts
  the prerelease.

## Notes for Reviewers

- The domain/adapter split is the thing to review. `main_publication.py`
  decides what every outcome means. `ReleaseCheckout` only reports what git
  did.
- The wording of the in-flight rejection was observed against git 2.56
  locally. GitHub's receive-pack may word it differently. The first real
  merge-path and in-flight logs will confirm it, and any reason missing from
  the lists will be corrected from them.
- The bot that pushes finalise bypasses the `main` ruleset's non-fast-forward
  rule, so the tests do not rely on the remote's refusal. They also check that
  every value `main` held is an ancestor of the next. The unit tests forbid
  `+` refspecs and `--force`.
