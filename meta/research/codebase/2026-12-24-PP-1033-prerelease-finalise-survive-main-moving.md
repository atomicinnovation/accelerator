---
type: "codebase-research"
id: "2026-12-24-PP-1033-prerelease-finalise-survive-main-moving"
title: "How prerelease and release finalise publish today, and what merging into a moved main touches"
date: "2026-12-24T14:13:22+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1033"
parent: "work-item:PP-1033"
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "codebase-research:2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease", "codebase-research:2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow"]
topic: "How prerelease and release finalise publish today, and what merging into a moved main touches"
tags: ["research", "codebase", "build-system", "ci", "release", "prerelease", "git", "ci-timing"]
revision: "c693ef3cb0dd3a8604912ef50e43c39dde8b97c6"
repository: "accelerator"
last_updated: "2026-12-24T14:13:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How prerelease and release finalise publish today, and what merging into a moved main touches

**Date**: 2026-12-24T14:13:22+00:00
**Author**: Toby Clemson
**Git Commit**: c693ef3cb0dd3a8604912ef50e43c39dde8b97c6
**Branch**: none (jj workspace `prerelease-finalise`)
**Repository**: accelerator

## Research Question

For PP-1033, how do `prerelease:finalise` and `release:finalise` bump,
commit, tag, push and create the GitHub release today? How do the `main.yml`
`prerelease` and `release` jobs check out, authenticate and push? Which files
does the version bump own? What tests and fixtures exist, including any
local-remote patterns? How do the CI timing tool and the PP-1050
qualification read the prerelease job and its failure signatures? What do
the documents say about the `main` ruleset? What does run 51073007561 show?
And could the change alter the work of the measured jobs?

## Summary

- **Both finalise tasks are one function.** `prerelease_finalise` and
  `release_finalise` both call `_publish` (`tasks/release.py:172-180`).
  `_publish` commits with `git add .` and a `[skip ci]` message, creates
  the annotated tag `v<version>`, and runs one
  `git push --atomic <url> HEAD 'refs/tags/v<version>'`. Only after that
  does it run `gh release create --draft --generate-notes` and the
  upload-and-verify step. Nothing in finalise fetches, retries, or parses
  the push's output.
- **The job checks out at depth 1, with no tags and no persisted
  credential.** Pulls and fetches run anonymously. The push gets its
  credential from a token minted just before Finalise and placed in the
  remote URL.
- **Run 51073007561 confirms the race.** P was `bd384acf`, the depth-1
  boundary itself; prepare's pull reported `Already up to date.` PR #327
  (`731c2339`) merged at 15:32, mid-compile. Finalise failed at 15:57 with
  `! [rejected] HEAD -> main (fetch first)`, 93 minutes after prepare
  started. Version `1.24.0-pre.136` was then cut again, by the next run, at
  18:55.
- **Four findings bear on the approach. None blocks it.**
  1. **The merge path can change the files the release is verified
     with.** After the push, `upload_and_verify_release` re-verifies every
     signature by running the tracked shim `bin/accelerator-verify-<platform>`
     against the tracked `keys/accelerator-release.pub`. If the merge
     checks the merged tree out before the upload, a moved `main` that
     changed either file would verify the B-built release against
     different files.
     - Fix: build the merge commit without touching the working tree
       (`git merge-tree --write-tree` plus `git commit-tree`), push it, run
       the release from B's tree, and only then move the local branch and
       working tree to the merge commit.
     - Requirement 3's "after a successful push the local branch is at the
       merge commit" needs reading as "by the time finalise exits". The
       post-stable `prerelease:prepare` depends on `git:check-clean`
       (`mise.toml:970`), so the branch and working tree must move
       together.
  2. **`release:finalise` can misfile CHANGELOG entries.**
     - `release:prepare` runs `keepachangelog.release`. That inserts
       `## [<version>] - <date>` straight after the `## [Unreleased]` line.
     - A PR merged during the stable compile usually adds its entry under
       `### …`, a few lines lower. That merges cleanly, so the entry lands
       under the stable version's heading although the release does not
       contain it.
     - CHANGELOG.md was edited by 115 non-merge commits since 17 November.
     - This is a release-correctness concern for the stable path only. The
       item treats a clean merge of a bump-owned file as fine (Requirement
       5), so it should decide this case explicitly.
  3. **The shallow fetch needs verifying empirically.** In this run the
     merge base P was the shallow boundary itself, and C's second parent
     is a PR branch rooted below it. Whether a plain fetch into the depth-1
     clone lets `git merge` find P cheaply, or pulls a lot of history, is
     not settled by the code.
     - Criterion 2's 20-commit case with a PR merge is exactly this case.
     - The tests must clone through a `file://` URL. A plain-path clone
       ignores `--depth`.
     - Prepare's existing pull already fetches every branch, in about 18 s.
  4. **The in-flight race is hard to simulate locally.** A `pre-receive`
     hook cannot update refs while quarantine is active. The test needs a
     workaround, and GitHub's exact wording for that rejection is unknown.
     The client-side line `error: atomic push failed for ref
     refs/heads/main. status: 5` precedes the `! [rejected]` line in the
     real log. Parsing `git push --porcelain` per-ref status is sturdier
     than matching prose.
- **The measured jobs keep their shape.** The uncontended path is
  unchanged. On the merge path, a run that used to fail now succeeds after
  a fetch and a second push, which adds seconds to the prerelease job's
  execution, to `wall_to_prerelease_seconds` and to the
  `prerelease:finalise` task timing. All three include Finalise.
  Qualification never reads steps.
  - **Signatures:** a run that fails with kept-moving or a conflict
    classifies as `unmatched`, unless its log also holds an earlier
    `! [rejected] HEAD -> main (fetch first)` line. Then it classifies as
    `rejected-push`.
  - **Release job:** the stable job's Finalise steps are named differently
    (`Finalise stable release`, `Finalise post-stable prerelease`), so the
    signature never matches them. That job is not judged in any case.
- **The ruleset facts hold.** The PP-1014 research and epic confirm the
  points below. No ADR constrains finalise.
  - PR required, `CI passed` required but not strict.
  - No deletion and no non-fast-forward pushes.
  - Linear history not required; merge commits are kept.
  - The releaser App bypasses the whole ruleset, not only the PR rule.
    That bypass means no server-side rule stops the App force-pushing, so
    "never force-push" rests on finalise's code and tests alone.

## Detailed Findings

### Finalise today (`tasks/release.py`, `tasks/git.py`, `tasks/github.py`)

- `_publish` (`tasks/release.py:172-180`) runs these steps in order:
  1. `version.read`
  2. `_assert_no_leaked_artifacts`: `git status --porcelain -uall` refuses
     `.sec`, `dist/` and `.debug.tar.gz` (`:49-63`)
  3. `_assert_staged_manifest_is_current` (`:66-111`)
  4. `git.commit_version`
  5. `git.tag_version`
  6. `git.push`
  7. `github.create_release`
  8. `github.upload_and_verify_release`
- `prerelease_finalise` (`:211-214`) and `release_finalise` (`:246-249`)
  are identical wrappers. A fix in `_publish` or `git.py` covers both, as
  Requirement 8 wants. The local-dev `release` task (`:264-277`) chains
  release → post-stable prerelease in one process.
- `git.commit_version` (`tasks/git.py:90-97`) runs `git add .` and then
  `git commit -m 'Bump version to <v> [skip ci]'`.
- `git.tag_version` (`:78-87`) runs `git tag -a 'v<v>' -m 'Release version
  <v>'`. The tag is annotated, so its object points at B. Re-pushing it
  unchanged with each retry is enough to satisfy Requirement 1.
- `git.push` (`:41-75`):
  - With `RELEASER_TOKEN` set, it reads `git remote get-url origin` and
    rewrites it to `https://x-access-token:${RELEASER_TOKEN}@…`. The
    variable is left for the shell to expand.
  - It then runs `git push --atomic <url> HEAD 'refs/tags/v<v>'`.
    Locally it pushes to `origin` instead.
  - It uses `context.run` without `warn`, so a rejection raises
    `UnexpectedExit` and the output is not inspected.
  - Because it pushes to a URL rather than a remote name, the push never
    updates `refs/remotes/origin/main`.
- `git.pull` (`:35-38`) is a bare `git pull`.
- `github.create_release` (`tasks/github.py:75-101`) runs `gh release create
  v<v> --draft --generate-notes --title v<v> [--prerelease]`, with no
  `--target`. It relies on the tag already being on the remote, so the
  release follows the tag (Requirement 7).
- `upload_and_verify_release` (`tasks/github.py:422-473`):
  - It uploads every staged asset with `--clobber`.
  - It re-verifies each asset through `_run_shim` (`:188-200`). That runs
    `vendored_shim_path(host_platform())`, which is `bin/accelerator-verify-<platform>`
    and tracked, against `RELEASE_PUBLIC_KEY`
    (`keys/accelerator-release.pub`, also tracked; `tasks/shared/paths.py:87,
    149-152`).
  - It then publishes the draft. On failure it keeps the draft and the
    tag. The comment "Never delete a tag here" explains why.
  - **These two tracked files are read after the push.** This is what
    makes a working-tree merge before the upload unsafe (finding 1).

### The version bump and its files

- **`version.bump`** (`tasks/version.py:93-136`) calls `write` (`:74-90`).
  `write` rewrites `.claude-plugin/plugin.json` and the
  `[workspace.package].version` in `cli/Cargo.toml`. It then syncs
  `cli/Cargo.lock` through `cargo metadata`, which updates only the
  per-member version lines; the lock carries 48 member version lines.
- **`prerelease:prepare`** (`tasks/release.py:186-202`) also rewrites the
  prerelease marketplace JSON's `source.ref` to `v<v>`
  (`tasks/marketplace.py:41-53`).
- **`release:prepare`** (`:217-237`) rewrites `.claude-plugin/marketplace.json`
  and runs `changelog.release` (`tasks/changelog.py`). That calls
  `keepachangelog.release`, which is line-oriented: it inserts a blank line
  and `## [<v>] - <date>` after `## [Unreleased]`, and rewrites any
  `[Unreleased]:` link line. CHANGELOG.md has no link lines today.
- **Conflict likelihood.** The lock's member blocks follow the pattern
  `version = …` / `dependencies = [` / first dependency. A PR that adds a
  dependency leaves an unchanged line between its change and the version
  line, so the merge stays clean. A conflict needs a change directly next
  to a version line, such as a member gaining its first dependencies, or a
  hand edit of the version. That supports the item's "conflicts are rare"
  assumption.
- **Commit counts since 17 November:**
  - 52 non-bump commits touched `cli/Cargo.lock`.
  - 40 were bumps.
  - 76 were PR merges.
  - Only one non-bump commit touched `plugin.json`.
- **The CHANGELOG case differs (finding 2).** It merges cleanly and
  silently files the PR's entry under the stable heading.

### The `main.yml` jobs

- **The `prerelease` job** (`main.yml:1098`, `name: Create prerelease`):
  - It needs 14 jobs and runs only for `push` events, in environment
    `publish`.
  - It holds the concurrency group `accelerator-release` with
    `cancel-in-progress: false` and `queue: max`.
  - Its permissions include `contents: write`.
  - Its steps, in order:
    - an App token
    - `Checkout code` (`:1150-1159`), using that token with
      `persist-credentials: false`
    - mise
    - the cache
    - `Download assembled runtime`
    - `Prepare prerelease` (`:1222-1227`)
    - `Sign prerelease`
    - `Attest binary provenance`
    - `Refresh releaser token for the push` (`:1251`)
    - `Finalise prerelease` (`:1257-1261`), with `GH_TOKEN` set to the job
      token and `RELEASER_TOKEN` set to the fresh App token
- **The checkout shape, from the run log:**
  - It fetches with `fetch --no-tags --prune --no-recurse-submodules
    --depth=1 origin +<sha>:refs/remotes/origin/main`.
  - It then runs `checkout --force -B main refs/remotes/origin/main`, so
    the local `main` tracks `origin/main` and `git pull` works.
  - Prepare's `git pull` fetched every branch through the default refspec.
    It took about 18 s, and it is anonymous.
  - A narrower fetch (`git fetch --no-tags origin refs/heads/main`) is
    open to finalise.
- **The `release` job** (`:1303`):
  - It has the same lock and the same checkout settings (`:1341-1350`).
  - Its steps: `Prepare stable release` (`:1419`), sign, attest, refresh
    (`:1444`), `Finalise stable release` (`:1450-1454`), then `Prepare
    post-stable prerelease` (`:1456-1461`, which pulls again), sign,
    attest, refresh (`:1481`), and `Finalise post-stable prerelease`
    (`:1487-1491`).
  - Its race window is longer, because `release:prepare` pulls and then
    compiles for hours.
- **The commits `main` advanced by still get their own prerelease.** Each
  push runs in its own workflow concurrency group
  (`main-${{ … || github.run_id }}`, `:15-17`). The serialisation comes
  from `accelerator-release` alone, so the advancing commits' runs queue
  behind the lock and each cuts its own prerelease. This supports the
  item's assumption.
- **PP-1066's D26 is enforced by a test.** That decision gives every
  checkout `persist-credentials: false`, and
  `tests/unit/tasks/job_token_rules.py` checks it. Any fetch finalise adds
  must stay anonymous or carry the token explicitly. The checkout must not
  change, which is also Requirement 9.

### Evidence: run 51073007561 (2026-12-22)

These figures come from read-only `gh run view` and its job logs.

- **The run and the job.** The run was for push `bd384acf` (the PR #326
  merge) and was created at 13:45. Job `Create prerelease` (157727791744)
  ran from 14:24:41 to 15:57:37, with failure as its conclusion.
- **Prepare.** `Prepare prerelease` ran from 14:26:44 to 15:57:10. Its
  pull reported `Already up to date.`, so P was the checkout sha itself:
  a true depth-1 history.
- **The commit that moved `main`.** `main` gained `731c2339` at 15:32:15.
  That is the PR #327 merge, with parents `bd384acf` and `526af5bc`.
- **Finalise.** `Finalise prerelease` ran from 15:57:27 to 15:57:30. Its
  log:
  ```
  [main f2423fb7d] Bump version to 1.24.0-pre.136 [skip ci]
  error: atomic push failed for ref refs/heads/main. status: 5
  To https://github.com/atomicinnovation/accelerator
   ! [rejected]            HEAD -> main (fetch first)
  error: failed to push some refs to 'https://github.com/atomicinnovation/accelerator'
  ```
  The tag ref is not listed in this human-readable output.
- **The version was reused.** The next run cut `1.24.0-pre.136` as
  `ab1bde24` on top of `731c2339`, at 18:55. The lost prerelease's version
  number was simply used again.

### Existing tests and reusable fixtures

- **The git task tests mock the context.** `tests/unit/tasks/test_git.py`
  (lane `test:unit:tasks`) uses a `MagicMock(spec=Context)`. It asserts the
  exact push string `git push --atomic origin HEAD 'refs/tags/v1.2.3'`,
  and the token URL rewrite that keeps the secret out of the arguments
  (`:29-71`). Nothing tests `pull`, `commit_version` or `tag_version`.
- **The release tests also mock.** `tests/integration/tasks/test_release.py`
  (lane `test:integration:tasks`) patches commit, tag, push and release in
  `TestPrereleaseFinalise` (`:319-342`), but asserts no order.
  `test_cross_compile_happens_after_version_bump` (`:133-157`) shows the
  call-log pattern for asserting order.
- **Real-git helpers exist.**
  `tests/unit/tasks/shared/build_measurement/repositories.py` provides:
  - `isolate(monkeypatch, tmp_path)`, which sets hermetic git config and
    identity and `GIT_CEILING_DIRECTORIES`
  - `GitRepository`, with `.commit` and `.merge`
- **One bare-remote harness exists.**
  `tests/unit/tasks/ci_experiment/jj_experiment.py:104-192` creates
  `git init --bare` origins and inspects remote refs with `git rev-parse`.
- **None of this builds the item's test remote yet.** No test uses
  `receive.denyNonFastForwards`, a receive hook, or `git clone --depth`.
- **A `gh` stub records calls in order.** `tests/unit/tasks/stub_gh.py`
  (`StubGh`) is a PATH-injected script that records each argv to
  `calls.jsonl` and answers per subcommand.
  - The fixture `stub_gh` is in `tests/unit/tasks/conftest.py:83-87`.
  - `create_release` and upload use `context.run(..., pty=True)`. A real
    `invoke.Context` under pytest may need the stub reached another way,
    or the release calls patched, as the existing tests do.
  - The autouse fixtures clear `GH_TOKEN`, but not `RELEASER_TOKEN`.
- `tests/support/tools.py:18-25` `require("git")` skips locally and fails
  under CI.

### CI timing tool and PP-1050 qualification

- **The qualification rule.** It reads the workflow YAML at the run's own
  commit (`tasks/shared/ci_timing/workflow.py:233-245`).
  `PRERELEASE_JOB_KEY = "prerelease"` (`:20`). `judgement_of`
  (`qualification.py:85-97`) judges the transitive `needs` of `prerelease`,
  plus the needs of the `CI passed` gate. It never reads steps or
  durations.
- **What a key rename would do.** Renaming the key falls back to a
  whole-run judgement and a different critical-path kind, and comparisons
  then refuse to mix the two (`comparison.py:573-574`). This item does not
  touch the key.
- **The failure signature.** `tasks/shared/ci_timing/failure_signatures.toml`
  defines `rejected-push` with `step = "Finalise prerelease"` and pattern
  `! \[rejected\] +HEAD -> main \(fetch first\)`.
- **How matching works** (`failures.py:204-232`).
  - It runs on failed jobs only.
  - Only the first failed step's lines are searched.
  - The first signature that matches wins.
  - With no match, the cause is `unmatched`, and the `##[error]` lines
    plus 10 lines of context are kept.
- **No signature matches the other moved-`main` rejections.** There is
  none for `(non-fast-forward)` or for an in-flight rejection.
- **What it measures.**
  - The prerelease job's execution: completed minus started, less the
    probe (`reading.py:201-206`).
  - The critical path (`job_graph.py:173-213`).
  - `wall_to_prerelease_seconds` (`job_graph.py:272-284`), on success only.
  - Per-step and per-task records, which are compared (`comparison.py:464-480`).
  - Historical reference figures, such as `race-rejected-pushes` = 7 at
    `reference_figures.toml:1283-1291`, are pinned to fixed runs and
    unaffected.
- **The existing fixture.**
  `tests/unit/tasks/fixtures/ci-timing/step-attribution/rejected-push.log`
  is taken from run 45032281846.

### Risk that the change alters the measured jobs' work

- **No change to the workflow or the job graph.** `main.yml`, the job
  key, name, `needs`, lock and steps all stay the same. Qualification is
  unchanged.
- **The uncontended path runs identical commands.** Its timing does not
  change.
- **The merge path turns failures into successes.** It adds one narrow
  fetch, a merge and up to 3 more pushes to Finalise, which is seconds
  against Finalise's 7–9 minutes. Those runs now enter the success-only
  figures (`wall_to_prerelease_seconds` and job execution). The effect is
  negligible, but it is not zero.
- **A fetch that is not narrow costs more.** If finalise fetches every
  branch, as `git pull` does, or deepens the shallow history, the cost
  grows. Keep the fetch narrow.
- **The commit-and-tag behaviour is unchanged.** Nothing the build, sign or
  attest steps produce changes. The tag stays on B, and the marketplace
  entry pins `v<v>`, so installs resolve B.

## Code References

- `tasks/release.py:172-180` - `_publish`, shared by both finalise tasks
- `tasks/release.py:186-202`, `:217-237` - prerelease and stable prepare, each
  with `git.pull`, the bump, marketplace and (stable) changelog
- `tasks/git.py:35-38` - `pull`
- `tasks/git.py:41-75` - `push`: atomic, token URL, no fetch or retry
- `tasks/git.py:78-97` - annotated tag; `git add .` and the `[skip ci]`
  commit
- `tasks/version.py:74-136` - bump: plugin.json, `cli/Cargo.toml`,
  `cli/Cargo.lock`
- `tasks/marketplace.py:26-53` - stable and prerelease marketplace refs
- `tasks/changelog.py` - `keepachangelog.release` (stable only)
- `tasks/github.py:75-101` - `create_release` (draft, generated notes, no
  target)
- `tasks/github.py:188-200`, `:422-473` - re-verify with the tracked shim
  and key after the push; the preserved draft on failure
- `tasks/shared/paths.py:87, 89-94, 149-152` - key, plugin, marketplace,
  changelog and shim paths
- `mise.toml:968-992` - prepare depends on `git:check-clean`; finalise tasks
- `.github/workflows/main.yml:15-17, 1098-1265, 1303-1495` - concurrency,
  the `prerelease` job, the `release` job
- `tasks/shared/ci_timing/failure_signatures.toml:1-4` - `rejected-push`
- `tasks/shared/ci_timing/workflow.py:20, 266-284`;
  `qualification.py:85-97` - the PP-1050 rule
- `tests/unit/tasks/test_git.py`, `tests/integration/tasks/test_release.py`,
  `tests/unit/tasks/stub_gh.py`,
  `tests/unit/tasks/shared/build_measurement/repositories.py`,
  `tests/unit/tasks/ci_experiment/jj_experiment.py` - tests and helpers

## Architecture Insights

- Finalise is a straight line of side effects with no inspection of git's
  output. The fix needs:
  - a typed push outcome: accepted, moved-`main` rejection, or other
    rejection. `git push --porcelain` gives one line per ref, with `!` and
    the reason, including `(atomic push failed)` for the tag.
  - a bounded loop around fetch, merge and push.
- That domain logic belongs in `tasks/git.py`, or in a small module beside
  it, with `_publish` composing it. Both finalise tasks inherit it.
- The atomic push already guarantees nothing is pushed on rejection. That
  property makes "pushed nothing" in criteria 4–6 hold by construction for
  each failed attempt.

## Historical Context

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`:
  - Candidate [2] (line 852).
  - The "Prerelease race" appendix (lines 1106-1111): 7 failed runs, all
    `fetch first`.
  - The "Reference runs" appendix (lines 1083-1104): Finalise took 7.2–8.8
    minutes.
  - The ruleset (lines 191-198).
  - Its "pull or rebase" wording and its line numbers are out of date.
- `meta/work/PP-1014-…`, lines 531-533: merge commits are kept.
- `meta/work/PP-1050-qualify-a-main-run-on-its-prerelease-not-on-its-release.md`
  and `meta/research/codebase/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`:
  the judgement by key.
- `meta/plans/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`:
  D26, at lines 1923-1941.
- `meta/work/PP-1036-run-the-merge-to-release-improvement-loop.md`, lines
  59-60: the race criterion that this item unblocks.

## Related Research

- `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
- `meta/research/codebase/2026-12-21-PP-1050-qualify-a-main-run-on-its-prerelease.md`
- `meta/research/codebase/2026-12-23-PP-1066-give-mise-a-github-token-in-every-ci-workflow.md`

## Open Questions

1. **Where does the merge happen?** Two options:
   - In the index and working tree, which is the simplest but changes the
     shim and key the release is verified with.
   - Off-tree, with `merge-tree --write-tree` (git 2.38 or later; the
     runner uses Homebrew git) and `commit-tree`, moving the branch and
     working tree only after the release.

   The second keeps the release verified against B's tree. It needs
   Requirement 3's local-branch wording read as "when finalise exits".
2. **What should `release:finalise` do with CHANGELOG entries that arrive
   mid-compile?** Options: accept that they are misfiled under the stable
   heading, fail closed when the advance touched `CHANGELOG.md`, or
   re-home them under `[Unreleased]`. Today the item says a clean merge of
   a bump-owned file is merged like any other.
3. **How much does a plain fetch into the depth-1 clone download, and does
   it let `git merge` find P when C's second parent descends from below the
   boundary?** Settle it by test, through a `file://` remote at
   `--depth 1`. Note that GitHub's protocol v2 server may behave
   differently from a local one.
4. **How does the test simulate an in-flight move?** `pre-receive` cannot
   update refs while quarantine is active. And what wording does GitHub use
   for that rejection? It is likely `[remote rejected] … (cannot lock ref
   …)` or `(failed to update ref)`, unverified. Misreading it either way
   is safe: a misread retry is bounded, and a misread failure is today's
   behaviour.
5. **Should the CI timing tool gain signatures?** It could add ones for
   `(non-fast-forward)`, kept-moving and conflict, as a follow-up. That
   would be outside this item, which keeps judging criterion 8 from the
   job logs.
