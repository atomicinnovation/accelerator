---
type: "work-item"
id: "PP-1033"
external_id: "PP-1033"
aliases: ["draft-m1ft5p"]
title: "Make prerelease finalise survive `main` moving"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "done"
kind: "bug"
priority: "high"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1036"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1050", "work-item:PP-1029", "work-item:PP-1019", "work-item:PP-1026", "work-item:PP-1023", "work-item:PP-1042"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "prerelease", "release", "urgent"]
last_updated: "2027-01-01T09:42:58+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1033: Make prerelease finalise survive `main` moving

**Kind**: Bug
**Status**: Done
**Priority**: High
**Author**: Toby Clemson

## Summary

When a merge lands on `main` while a prerelease is compiling, the
`Finalise prerelease` step's push is rejected and the prerelease is lost
after about 90 minutes. Make finalise merge its version-bump commit into
the advanced `main` and push again, while the release tag stays on that
version-bump commit, whose tree is exactly what was built, signed and
attested. Urgent: the epic exempts this fix from the CI timing tool's
before-and-after judgement, so it merges on its own tests and failure
evidence.

## Context

Each push to `main` runs the `prerelease` job (`Create prerelease`), which
holds the `accelerator-release` lock for its whole run. Its
`Prepare prerelease` step pulls `main`, bumps the version and
cross-compiles for 39–111 minutes (median about 90). `Sign prerelease` and
`Attest binary provenance` follow. `Finalise prerelease`
(`mise run prerelease:finalise`) then commits the version bump, tags it
`v<version>`, and pushes the branch and the tag in one atomic push before
creating and uploading the GitHub release.

Finalise never fetches. If anyone merges to `main` after `Prepare
prerelease` pulled, the push is rejected as non-fast-forward, the run goes
red, and the 90 minutes of compiling are wasted. From 17 November to
16 December 2026, 7 of 29 prereleases failed this way. The failure recurred
on 22 December 2026 in run 51073007561. To avoid it, the maintainer holds
merges whenever a `main` run is in progress, which costs hours of merge
latency each day.

The stable `release` job has the same exposure: `release:prepare` also
pulls and then compiles for hours, and `release:finalise` publishes
through the same code as `prerelease:finalise`.

This is candidate [2] in the research's ranked candidates table. The epic
PP-1014 judges every change with the CI timing tool (PP-1020, now built),
except [1] (the cargo cache fix) and [2], which may merge judged against
the research instead: the research's "Prerelease race" appendix for the
failures and its "Reference runs" appendix for timing. The uncontended
path changes no timing (Requirement 2), so this item is judged on the
failures. The Reproduction section lists the appendix's 7 failed runs
plus the 22 December run, so this item does not depend on the November
logs surviving. The epic's "Trustworthy results" target says no prerelease is
lost to a race with `main`.

## Reproduction

1. `Prepare prerelease` pulls `main` at commit P and bumps the version.
2. While the job is compiling, after that pull, another merge lands on
   `main` (commit C).
3. `Finalise prerelease` creates the version-bump commit B on top of P,
   tags it, then pushes.
4. Actual: the push fails with `! [rejected] HEAD -> main (fetch first)`,
   neither the branch nor the tag is pushed, no GitHub release is created,
   and the job and the run end red. Failed runs: 44266399827, 44268972172,
   44280774763, 44494655048, 45032281846, 45080367948, 45086967982 and
   51073007561.
5. Expected: the prerelease is published from B, `main` keeps commit C and
   gains the version bump, and the run ends green.

The race window starts when `Prepare prerelease` pulls `main` and ends at
finalise's push.

## Requirements

Here "finalise" means both `prerelease:finalise` and `release:finalise`.
"The built commit" means the version-bump commit that finalise creates on
the tree its prepare task (`prerelease:prepare` or `release:prepare`)
built from (B above). "Bump-owned files" means the files that commit
changes, such as `plugin.json`, the `cli/` workspace manifest and
lockfile, and the prerelease marketplace entry. "A moved-`main` rejection"
means a push in which the branch ref is rejected because the remote
`main` is ahead, and no ref is rejected for any other reason. It is read
from the per-ref status lines of `git push --porcelain`, not from git's
prose. The branch ref's status reads `[rejected] (fetch first)` or
`[rejected] (non-fast-forward)`; or, when `main` moved while the push
itself was in flight, `[remote rejected]` with a failed ref update
(`atomic transaction failed`, `failed to update ref` or `cannot lock
ref …`), which counts only once a fetch shows that remote `main` is no
longer the commit the push was based on. A ref reported as rejected only
because the atomic push failed (`atomic push failed`, or the branch's own
failed-ref-update reason) is a consequence of the branch's rejection, not
another reason.

1. **The release stays on the built commit.** The `v<version>` tag always
   points at the built commit's SHA, recorded when finalise creates it.
   Finalise never rebases, amends or re-tags it, and never force-pushes.
   Nothing about how the release is built, signed or attested changes.
2. **The uncontended path is unchanged.** When `main` has not moved,
   finalise makes one atomic push of the branch and the tag, with no fetch
   or merge. The push is today's command with `--porcelain` added, so its
   per-ref result can be read.
3. **A moved `main` gets the built commit merged into it.** On a
   moved-`main` rejection, finalise fetches `main` and creates a merge
   commit whose first parent is the fetched `main` tip and whose second
   parent is the built commit, with a message containing `[skip ci]`. It
   then pushes, in one atomic push, `main` to the merge commit and the
   unchanged tag to the built commit. For each merge it prints one line
   beginning `main moved; merging into <sha>`, naming the fetched `main`
   tip, so the path taken can be read from the job log.
   - It fetches only `refs/heads/main`, without tags, anonymously from the
     repository's public URL, and never persists a credential. It works
     from the job's depth-1 checkout without deepening it: the merge base
     is the built commit's parent, which the checkout already holds.
   - It builds the merge commit without touching the index or the working
     tree (`git merge-tree --write-tree` and `git commit-tree`), so the
     GitHub release is created, uploaded and verified from the built
     commit's tree, including the tracked verify shim and public key.
   - Only after the release is published, and before finalise exits, it
     fast-forwards the local branch and the working tree, together, to the
     pushed merge commit. The working tree is then clean, so a later step
     in the same job, such as the stable `release` job's post-stable
     `prerelease:prepare` with its `git:check-clean`, starts from it.
4. **Retries are bounded.** If that push gets another moved-`main`
   rejection, finalise discards the unpushed merge commit and repeats
   Requirement 3 against the newly fetched `main` tip. It makes at most 4
   pushes in all: the first and 3 retries. If the 4th is also rejected, it
   exits non-zero with a message saying `main` kept moving, having pushed
   nothing.
5. **A conflict fails closed.** If git cannot merge the built commit into
   the fetched `main` without a conflict (for example the advanced `main`
   changed the same version line), finalise abandons the merge and exits
   non-zero with a message naming the conflicting paths. It pushes nothing
   and creates no release. A change to a bump-owned file that merges
   cleanly is merged like any other.
6. **Other rejections are not retried.** If any push, first or retry, has
   a ref rejected for any other reason, such as authentication, a remote
   hook or an existing tag, finalise fails at once as it does today, with
   no further fetch, merge or release, even if `main` has also moved.
7. **The release follows the push.** The GitHub release is created and its
   assets uploaded only after the branch and tag push succeeds, against the
   tag, as today.
8. **Stable releases get the same behaviour.** `release:finalise` behaves
   as Requirements 1–7 describe, with the one exception in Requirement 10. It is verified by automated tests only.
   No release job is run to verify this item.
9. **The judged jobs keep their shape.** The CI timing tool is measuring
   these jobs now, and judges a run of the `Main` workflow on `main` by
   the `prerelease` job and the jobs it needs (PP-1050). The fix changes only what finalise does inside
   its step. `.github/workflows/main.yml` and the prepare, sign and attest
   tasks are not changed, so the `prerelease` job keeps its key, name,
   `needs` list, lock and steps.
10. **A stable release refuses a `main` whose CHANGELOG moved.**
    `release:prepare` files every `[Unreleased]` entry under the stable
    version's heading, so a CHANGELOG entry merged during the compile would
    merge cleanly under a version that does not contain it. If
    `CHANGELOG.md` differs between the built commit's parent and a fetched
    `main` tip, `release:finalise` exits non-zero with a message naming
    `CHANGELOG.md` and that tip, pushes nothing and creates no release.
    `prerelease:finalise` does not rewrite the CHANGELOG and merges such a
    `main` as Requirement 3 describes.
11. **The CI timing tool names the new failures.** Its failure signatures
    gain `main-kept-moving` and `built-commit-conflicts-with-main` for the
    `Finalise prerelease` step, ahead of `rejected-push`, and
    `rejected-push` also recognises the `non-fast-forward` wording. The
    historical runs it counts are unchanged.

## Acceptance Criteria

Merging the fix depends only on the automated criteria. Closing the item
also needs the observation criterion.

The automated criteria run against a local test remote that rejects
non-fast-forward updates, as the `main` ruleset does, from a depth-1
clone, as the job's checkout is. The built commit's SHA is recorded
before finalise pushes. Unless a criterion says otherwise, the test moves
remote `main` before finalise's push reads the remote's refs. GitHub
release creation and uploads go to a recording stand-in that notes each
call in order with the remote's ref updates and the checkout's commit.
Criteria 1 to 6 each run for both `prerelease:finalise` and
`release:finalise`; criterion 9 runs each task for its own case.

- [x] 1. Given a remote whose `main` has not moved, when finalise runs,
      then it makes exactly one push (today's command with `--porcelain`)
      and no fetch, remote `main` is the built commit, the tag points at the recorded SHA, and no merge
      commit exists.
- [x] 2. Given a remote whose `main` advances after the pull and before
      the push, when finalise runs, then it exits zero, remote `main` is a
      merge commit whose first parent is the advanced `main` tip and whose
      second parent is the recorded SHA, its message contains `[skip ci]`,
      the log has one `main moved; merging into <sha>` line naming the
      advanced tip, the release is created and uploaded only after the
      push and while the checkout is still at the recorded SHA, and when
      finalise exits the local branch and working tree are at the pushed
      merge commit with a clean working tree. This holds when `main`
      advances by one commit, and when it advances by at least 20 commits
      including a pull request merge commit whose branch has several
      commits of its own. It holds when the rejection reads `fetch first`
      (the clone lacks the remote tip), when it reads `non-fast-forward`
      (the clone has already fetched a tip that the remote has since moved
      past), and when `main` moves while the push is in flight (a
      `pre-receive` hook holds the push while the test advances `main`
      from outside the hook, so git's own ref-lock check rejects it).
- [x] 3. Given a remote whose `main` moves again after each of finalise's
      first 2 merges and then stays still, when finalise runs, then it
      succeeds on its 4th push, every check in criterion 2 holds against
      the newest `main` tip, the log names each of the 3 fetched tips, and
      remote `main` contains exactly one merge commit made by finalise.
- [x] 4. Given a remote whose `main` moves before each of finalise's 4
      pushes, when finalise runs, then it makes exactly 4 pushes and exits
      non-zero saying `main` kept moving, the remote's `main` and tags are
      untouched by it, and no release is created.
- [x] 5. Given a remote whose `main` gains a commit that conflicts with
      the version bump, when finalise runs, then it exits non-zero naming
      the conflicting paths, pushes nothing and creates no release. Given
      instead a commit that changes a bump-owned file without conflicting,
      finalise publishes as in criterion 2. Given a first advance that
      merges cleanly and a second advance that conflicts, finalise exits
      non-zero naming the paths after exactly 2 pushes, having pushed
      nothing.
- [x] 6. Given a remote that already has tag `v<version>` on another
      commit, when finalise runs, then it exits non-zero after one push,
      with no fetch, no merge and no release created. The same holds when
      `main` has also moved, and when instead a remote hook rejects the
      push with an unrelated message. Given a remote whose `main` moves
      before the first push and whose hook then rejects the second push
      with an unrelated message, finalise exits non-zero after exactly 2
      pushes, with no further fetch or merge and no release.
- [x] 7. The change touches neither `.github/workflows/main.yml` nor the
      prepare, sign and attest tasks, and `mise run` exits 0.
- [x] 8. Observation, judged by the maintainer from the job logs. The
      maintainer, using the CI timing tool's failure signatures
      (Requirement 11) and the logs, records in Verification Runs the date the fix reached
      `main` with merges no longer held, and the first prerelease run after
      it. Every prerelease run from then counts, whatever its outcome. The
      criterion is met at the first counted run after which at least 8
      have run, at least one log has a `main moved; merging into` line,
      and none has failed because `main` moved. If 30 days after the
      recorded date at least 8 have run, none has failed and none has
      taken the merge path, the maintainer records that and the criterion
      is met then; with fewer than 8, counting continues until the 8th.
      Runs after the criterion is met are not counted here. A run fails
      because `main` moved when its `Finalise prerelease` step fails with
      a moved-`main` rejection, or with the kept-moving or conflict
      message. The conflict exit is the designed behaviour, but it still
      loses the prerelease, so it counts. If such a failure happens, the
      item stays open and a follow-up item is raised for that case;
      counting, and the 30 days, restart from a new recorded date after
      the follow-up lands. Merges are not made or timed to force a race.
      *Evidence (2027-01-01):* met at `v1.24.0-pre.149`, the tenth counted
      run. The user decided on 2026-12-31 to count from 24 December. See
      Verification Runs, which also says how far merges were still held.
- [x] 9. Given a remote whose `main` advances with a change to
      `CHANGELOG.md` that merges cleanly, when `release:finalise` runs,
      then it exits non-zero naming `CHANGELOG.md` after one push, pushes
      nothing and creates no release; when `prerelease:finalise` runs
      instead, it publishes as in criterion 2.
- [x] 10. The CI timing tool classifies a failed `Finalise prerelease` step
      ending with the kept-moving message as `main-kept-moving`, one ending
      with the conflict message as `built-commit-conflicts-with-main`, and
      a human-readable `! [rejected] HEAD -> main (non-fast-forward)` line
      as `rejected-push`; a merge-path log that later fails elsewhere is
      not `rejected-push`; and the `race-rejected-pushes` figure stays 7.

## Verification Runs

The maintainer fills this in for criterion 8.

- Counting starts: 2026-12-24, when #339 brought the fix to `main` at 19:37 UTC.
  First run: 51679214501, which published `v1.24.0-pre.140`. The user decided
  this on 2026-12-31.
- **The criterion was met at `v1.24.0-pre.149`**: ten runs, one on the merge path,
  none failed because `main` moved. The list goes on to `v1.24.0-pre.158`: 19
  runs, still one on the merge path and none failed for that reason.
- **Merges were mostly still held back.** The coordinator's merge watch waited
  for a running prerelease before it merged. So `main` seldom moved during a
  prerelease, and the merge path has run once in practice, not often.

| Run ID | Attempt | Prerelease | Outcome | Merge path taken |
|--------|---------|------------|---------|------------------|
| 51679214501 | 7 | pre.140 | Passed | No |
| 51780245475 | 1 | pre.141 | Passed | No |
| 51994626129 | 6 | pre.142 | Passed | No |
| 52060325013 | 1 | pre.143 | Passed | No |
| 52227536253 | 1 | pre.144 | Passed | No |
| 52238986961 | 2 | pre.145 | Passed | No |
| 52295065038 | 3 | pre.146 | Passed | No |
| 52413245303 | 1 | pre.147 | Passed | No |
| 52505697574 | 1 | pre.148 | Passed | No |
| 52631415021 | 1 | pre.149 | Passed | **Yes** |
| 52634316351 | 3 | pre.150 | Passed | No |
| 52650085123 | 2 | pre.151 | Passed | No |
| 52667541532 | 2 | pre.152 | Passed | No |
| 52667552706 | 2 | pre.153 | Failed, see below | No |
| 52694712179 | 3 | pre.154 | Passed | No |
| 52837570202 | 2 | pre.155 | Passed | No |
| 53029346555 | 2 | pre.156 | Passed | No |
| 53045320918 | 1 | pre.157 | Passed | No |
| 53060002326 | 1 | pre.158 | Passed | No |

- **The merge path, run 52631415021, job 162887945574.** The first push was
  rejected with `HEAD:refs/heads/main [rejected] (fetch first)`. The log then says
  `main moved; merging into e8d53ada…`, and the next push and the release passed.
- **The one failure, run 52667552706, job 163043618458,** was not about `main`. The
  first push passed. Then the check of the uploaded files could not download one
  from GitHub (HTTP 618), and the release stayed a draft. It was published by
  hand.
- **Not in the table:** jobs cancelled before they got a runner, 17 in all. They
  ran no step, so they say nothing about `main`.

## Open Questions

- None. The fix shape (merge into `main` rather than rebase, at most 4
  pushes, conflicts fail closed) is decided in Requirements.

## Dependencies

- Blocked by: none for merging. Closing needs the maintainer to stop
  holding merges and record the start of counting (criterion 8).
- Blocks: PP-1036. The epic's prerelease race criterion counts every
  prerelease run across PP-1036's 8 qualifying merges, and a run that fails
  because `main` moved cannot meet it. That criterion stays with PP-1036
  and the epic. This item closes on its own criteria above.
- Coupled: PP-1050 (done) judges a `main` run on the GitHub Actions job
  with the key `prerelease` and on every job that job needs, directly or
  through other jobs. This item keeps that job's key and `needs` list
  unchanged (Requirement 9), so PP-1050's rule needs no change. If a later
  change renames or splits that job, it is coordinated with PP-1050, not
  made here.
- Coupled: the CI timing tool (PP-1020) records each failed job's cause
  by matching named signatures. This item adds signatures for the
  kept-moving and conflict messages (Requirement 11), so criterion 8, and
  PP-1036's count, can be judged by the tool as well as from the job
  logs. The signatures pin finalise's message wording.
- External: the `main` ruleset and the repository's public visibility,
  both owned by the maintainer. Requiring linear history, removing the
  releaser GitHub App's bypass, or making the repository private would
  break Requirement 3, and the local test remote would not show it. Any
  such change is checked against this item first.
- Related, no order enforced: PP-1019 (finalise's uploads), PP-1026 (the
  prerelease job's cross-compile), PP-1023 (the release compile's start)
  and PP-1042 (the version stamp). This item is urgent and preferably
  lands first. Its tests are the only guard, so whichever lands later
  keeps them passing.
- Related: PP-1029 preserves the reference runs' logs, which expire in
  mid-February 2027. This item's acceptance does not need them: its
  failure evidence is the run IDs recorded above.

## Assumptions

- The `main` ruleset forbids force-pushes and deletion and requires a
  pull request, but does not require linear history. The releaser GitHub
  App (whose token reaches finalise as `RELEASER_TOKEN`) already bypasses
  the pull request rule to push version-bump commits, so it can push a
  merge commit the same way. Checked against the ruleset on 24 December
  2026.
- The merge commit is never built or released. The commits that `main`
  advanced by each have their own run of the `Main` workflow, queued
  behind this one on the
  `accelerator-release` lock. Each of those runs pulls `main` with this
  version bump in it and cuts the next prerelease.
- A merge that conflicts with the version bump is rare, because only
  version-bump commits normally change those lines and the lock serialises
  them.

## Technical Notes

- `tasks/release.py` `_publish` runs `git.commit_version`,
  `git.tag_version`, `git.push`, then `github.create_release` and
  `github.upload_and_verify_release`. Both `prerelease_finalise` and
  `release_finalise` call it.
- `tasks/git.py` `push` runs `git push --atomic <remote> HEAD
  'refs/tags/v<version>'`, using `RELEASER_TOKEN` under CI. It neither
  fetches nor retries. The existing tests are in
  `tests/unit/tasks/test_git.py`.
- Checked against git 2.56 while planning: `--porcelain` prints
  `!\tHEAD:refs/heads/main\t[rejected] (fetch first)` and the tag's
  `[rejected] (atomic push failed)`; a real in-flight move makes both refs
  read `[remote rejected] (atomic transaction failed)`; a narrow fetch into
  a depth-1 `file://` clone after a PR merge rooted below the boundary plus
  20 commits needed no deepening for `merge-tree` to find the merge base.
- `git merge-tree --write-tree` needs git 2.38 or later.
- The publishing jobs check out with `actions/checkout` at its default
  depth and `persist-credentials: false`. The public repository fetches
  anonymously, as `Prepare prerelease`'s pull already does, but the fetch
  in Requirement 3 may need to deepen the history to find the merge base.
- The prerelease marketplace entry pins `v<version>`, so installs resolve
  the tag, which is the built commit.

## Drafting Notes

Extracted from source documents, then revised after review 1: the fix shape
was decided, the field criterion now counts every prerelease run whatever
its outcome, and the epic's 8-merge criterion was left with PP-1036. Pass 2
fixed the merge direction, the conflict trigger and the retry count, and
bounded the observation. Pass 3 settled how the CI timing tool's exemption
applies, mixed rejections, the stable job's post-stable prerelease, and
the external ruleset coupling. Pass 4 settled how an atomic push's
consequential tag rejection is read, fixed the merge-path log line, and
pinned when the observation is met. Planning (see the plan's Decision
Log) fixed the off-tree merge and the release from the built commit's
tree, failed a stable release closed on a moved CHANGELOG, read rejections
from `--porcelain`, kept the fetch narrow and anonymous, and gave the CI
timing tool the new signatures.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (ranked candidates table, entry [2]; "Prerelease race" appendix)
- `meta/work/PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release.md`
- Plan: `meta/plans/2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving.md`
- Codebase research: `meta/research/codebase/2026-12-24-PP-1033-prerelease-finalise-survive-main-moving.md`
- `tasks/release.py`, `tasks/git.py`, `.github/workflows/main.yml`
  (`prerelease` and `release` jobs)
