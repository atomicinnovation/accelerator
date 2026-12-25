---
type: "pr-review"
id: "339-review-1"
title: "[PP-1033] Merge finalise's version bump into a main that moved"
date: "2026-12-24T17:56:10+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:339"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "standards", "usability"]
review_number: 1
pr_number: 339
tags: ["release", "prerelease-finalise"]
last_updated: "2026-12-24T17:56:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #339 - [PP-1033] Merge finalise's version bump into a main that moved

**Verdict:** COMMENT

The design is sound and the core is well tested. A pure porcelain parser feeds a bounded, exhaustively matched publication loop through a narrow `MainCheckout` port. All eight lenses looked for a path that force-pushes, moves the tag, leaks or persists `RELEASER_TOKEN`, or claims "nothing was pushed" after something reached the remote, and none found one. One low-probability path can still publish a release from a tree other than B's: `gh release create` falls back to creating the tag from the default branch. That fallback was harmless when main's HEAD was always B; now that main's HEAD can be the merge, it is not, and the fix is one flag. The remaining findings are about diagnosability, recovery guidance and a few test gaps.

### Cross-Cutting Themes

- **Failures after the push carry less guidance than failures before it** (flagged by: architecture, usability, safety). Every `MainPublicationError` says exactly what reached the remote. A `create_release` failure after a successful publish, or a `settle()` failure in the stable job, does not say that main and the tag are already out, or that the post-stable prerelease was skipped. `upload_and_verify_release` does alert and keep the draft, so the gap is mainly `create_release`, and it predates this PR.
- **git's own stderr is lost on the merge path** (flagged by: code quality, usability). `contains` and `merge_onto` run with `hide=True, warn=True` and raise `CheckoutCommandError(command)` with no exit code and no stderr. So `GitFailedAfterARejectionError` cannot tell a git older than 2.38 apart from a missing object in the depth-1 clone.
- **The CI timing signatures lag behind the switch to porcelain output** (flagged by: architecture, correctness, usability). The widened `rejected-push` alternative matches only human-readable output, which finalise no longer prints. Most of the new terminal failures, such as `PushRefusedError`, `MainHistoryRewrittenError` and `PushOutcomeUnknownError`, will show up as Unmatched.

### Tradeoff Analysis

- **Operator guidance vs message-as-contract**: usability wants richer, case-specific next steps in each message. Architecture notes that the messages are already matched by regex in `failure_signatures.toml`. Matching on the qualified exception class name, which already appears in the uncaught-exception line, would let the wording evolve freely.

### Strengths

- ✅ The functional core is cleanly separated from the imperative shell. `publish_onto_main` depends only on the `MainCheckout` protocol and matches on a closed `PushVerdict` with `assert_never`, so every outcome can be tested in memory.
- ✅ `PushReport` fails closed. An unreported ref, a non-zero exit with no rejections, or an exit-0 push missing either ref becomes OUTCOME_UNKNOWN. MAIN_MOVED applies only when the tag was held back by `atomic push failed`.
- ✅ Nothing can force-push: there is no `--force` and no `+` refspec, and `test_never_forces_a_push` pins this. The tag refspec always names the same local tag on B, and every retry is a fresh merge onto the latest tip, so main only ever fast-forwards.
- ✅ The release is built from B. `merge-tree --write-tree` and `commit-tree` never touch the index or the working tree, the release is created and verified while HEAD is still B, and `settle()` runs last. `_assert_released_after_publication` checks this against real git state.
- ✅ The token is handled well. It stays an unexpanded shell variable, now double-quoted. The push clears `credential.helper` through `GIT_CONFIG_COUNT`. The fetch after a rejection never uses the token, and tests assert that the secret value never appears in the command.
- ✅ Every retry checks `contains(tip, built.sha)` first, so a push that landed despite being reported rejected becomes `MainAlreadyHoldsTheBuiltCommitError` ("do not re-run"), not a second merge.
- ✅ Everything spliced into a command is validated or quoted: object ids must match `[0-9a-f]{40,64}`, tags must match `v[0-9A-Za-z.+-]+`, and messages, URLs and paths go through `shlex`.
- ✅ The in-flight move is tested against a real bare remote, with a file-based handshake in the pre-receive hook instead of sleeps.

### General Findings

- 🔵 **Safety**: The merge path depends on the releaser app's ruleset bypass allowing merge commits on main. If main requires linear history, every moved-main release becomes a `PushRefusedError`. That still fails closed and the message is accurate, but it is worth confirming outside the code.
- 🔵 **Safety**: In the stable job, a failed `settle()` raises `LocalCheckoutNotAdvancedError` ("do not re-run the release"), and the post-stable prerelease then never runs. The message could say that the later steps were skipped and will be cut by the next push to main.
- 🔵 **Test Coverage**: The acceptance suite only runs the token-less `file://` push. The CI push environment (the token URL plus `GIT_CONFIG_COUNT`) is only ever asserted as data.
- 🔵 **Standards**: `.accelerator/state/integrations/linear/last-sync.json` rides along in a build-system PR, while recent history records Linear syncs separately (#337). Consider splitting it out or mentioning it in the description.
- 🔵 **Architecture**: Exception wording is now a contract with `tasks/shared/ci_timing`. `test_failures.py` guards it, but matching on the qualified class name would be sturdier.

### Additional Findings

- 🔵 `tests/unit/tasks/shared/test_main_publication.py:581` — `FAILURES_THAT_PUSHED_NOTHING` is a hand-kept list. A test that every `MainPublicationError` subclass is classified as "pushed nothing" or "published" would stop a new subclass from skipping the contract (test coverage)
- 🔵 `tasks/shared/main_publication.py:256` — `ScriptedCheckout.push` never raises `CheckoutCommandError`, so the behaviour of a push failure on a retry (it escapes untranslated) is unpinned (test coverage)
- 🔵 `tasks/shared/main_publication.py:274` — the trailing bare `raise AssertionError` is unreachable and has no message. Consider letting exhaustion fall out of the loop as `MainKeptMovingError` (code quality)
- 🔵 `tasks/git.py:126` — `push` chooses between a bare `HEAD` and `<sha>:refs/heads/main` based on `update.merges`. Always pushing `{update.commit}:refs/heads/main` would remove the flag and make the destination explicit on both paths (architecture, code quality)
- 🔵 `tasks/git.py:110` — the `ReleaseCheckout` docstring describes the release-then-settle ordering, which `_publish` owns, and will go stale if that changes (standards)
- 🔵 `tasks/shared/main_publication.py:123` — fail-closed messages differ on the next step. Only the frozen-file error says "re-run the release". A rewritten main or a tag that already exists needs investigation, not a re-run (usability)
- 🔵 `tasks/shared/ci_timing/failure_signatures.toml:3` — the new signatures are scoped to `Finalise prerelease` only, not `Finalise stable release` or `Finalise post-stable prerelease` (correctness)

## Inline Comments
### `tasks/release.py:194-197` — 🔵 **Safety** — the only path found to a release from a tree other than B's

`github.create_release` runs `gh release create <tag> --draft --generate-notes` without `--verify-tag`. If GitHub cannot see the tag when this runs, `gh` creates the tag itself from the default branch's current state. That could happen if the tag was deleted by hand between the push and this call, or through an API consistency hiccup. Before this PR main's HEAD was always B, so the fallback was harmless. After a merge, main's HEAD is the merge commit M, so the fallback would cut `vX` on M's tree while the assets uploaded and verified are B's. Nothing downstream would notice.

The probability is low, since the atomic push was just ACCEPTED. But the fix is one flag: add `--verify-tag` in `create_release`, so a missing tag fails before anything is published. A test could assert the flag in the recorded `gh release create` command.

---
### `tasks/git.py:147-151` — 🟡 **Code Quality / Usability** — `contains` and `merge_onto` drop git's exit code and stderr

Both run with `hide=True, warn=True`. On an unexpected exit they raise `CheckoutCommandError(command)` with only the command string. No `UnexpectedExit` is chained, unlike `_output` and `_run_or_raise`. The same holds for `merge_onto` at lines 169-174.

So when `GitFailedAfterARejectionError` fires, the log says nothing was pushed but not why. A git older than 2.38 rejecting `merge-tree --write-tree` (exit 129) looks the same as a missing object in the depth-1 clone (exit 128), and a race is hard to reproduce by re-running.

Suggestion: build the error from the `Result`, for example `CheckoutCommandError(f"{command} exited {result.exited}: {result.stderr.strip()}")`, through a shared helper so that every adapter failure carries the same diagnostics. It would also be clearer to check the exit code before splitting `merge-tree`'s stdout.

---
### `tasks/release.py:186-190` — 🔵 **Architecture / Usability** — a failure between publishing and settling says nothing about what is already published

Once `publish_onto_main` returns, main (possibly at a new merge commit) and `vX` are on the remote. If `create_release` then fails, for example from a gh or API error, the operator sees only the raw exception. Nothing says the tag is out or that re-running will hit `already exists`. `upload_and_verify_release` does emit its forensic alert and keep the draft, so the gap is mainly `create_release`, and it predates this PR. It now matters more, because main may be at a merge SHA that appears nowhere else in the log.

Suggestion: wrap `_release_from_the_built_tree` in a translation like `_translating` that re-raises, chained, a domain error naming `published.tip` and the tag, saying that main and the tag are published, the release is missing or a draft, and the job must not be re-run.

---
### `tasks/shared/push_report.py:112-120` — 🔵 **Test Coverage / Correctness** — no test pins the verdict for a report where one ref updated and another was rejected

When any ref is rejected the verdict is REFUSED, even if the other ref's status is `Updated`. `PushRefusedError` then says "nothing was pushed", which would be false for, say, an updated main beside a rejected tag. The reverse, main `fetch first` beside an updated tag, passes `_main_moved`, because the companion set it checks is empty. `--atomic` should make both shapes impossible, but the parser is meant to be the safety net for anomalous remotes.

Suggestion: add a parametrised case, for example `report(MAIN_FAST_FORWARDED, TAG_ALREADY_EXISTS, exited=1)`, and choose the conservative verdict deliberately. OUTCOME_UNKNOWN would mean that any `Updated` beside a rejection never yields a "nothing was pushed" message.

---
### `tasks/shared/ci_timing/failure_signatures.toml:14` — 🔵 **Architecture / Correctness / Usability** — the widened `rejected-push` pattern can only match output finalise no longer prints

The `non-fast-forward` alternative still matches the human-readable `! [rejected]  HEAD -> main (...)` line. Finalise now always pushes with `--porcelain`, which prints `!\tHEAD:refs/heads/main\t[rejected] (...)`, and `test_a_merge_that_failed_later_in_the_upload_is_not_a_rejected_push` depends on that form *not* matching. So the widening only ever matches pre-PR logs. Meanwhile the new terminal failures, such as `PushRefusedError` (an existing tag or a hook decline), `MainHistoryRewrittenError`, `MainChangedAFrozenFileError` and `PushOutcomeUnknownError`, match no signature and will show as Unmatched.

Suggestion: say that `rejected-push` covers historical logs only (or revert the widening), and add signatures for the new terminal messages. Matching on the qualified class name in the uncaught-exception line would be sturdier than matching prose.

---
### `tests/integration/tasks/moving_main.py:684-693` — 🔵 **Test Coverage** — the fail-closed helper does not check that main only moved forward or that the tag is untouched

Both success helpers call `_assert_main_only_moved_forward`, but `assert_failed_without_a_release` does not. The "tag absent from the remote" check is repeated by hand in some tests and missing from others. In `test_an_existing_tag_fails_after_one_push_without_a_release` and its moved-main variant, the pre-existing tag object is never compared before and after, although that is the one end-to-end scenario that can show finalise never replaces a tag.

Suggestion: have the helper call `_assert_main_only_moved_forward(remote)`, take an `existing_tag: str | None` argument and assert `remote.tag_object(RELEASE_TAG) == existing_tag`, then drop the per-test duplicates.

---
### `tests/unit/tasks/test_git.py:148-150` — 🔵 **Test Coverage** — the token remote is checked with `shlex.split`, never by a real shell

`shlex.split` leaves `${RELEASER_TOKEN}` literal, and the acceptance suite always unsets the token. So a quoting regression, such as the variable ending up inside the single-quoted segment, would keep every test green, and CI would push with the literal `${RELEASER_TOKEN}` as the password. That failure would only show up on a real release.

Suggestion: set `RELEASER_TOKEN=ghs_test`, take the remote word from the recorded command, run it through `sh -c 'printf %s '<word>`, and assert that it expands to a single word `https://x-access-token:ghs_test@host/my repo.git`.

---
### `tasks/git.py:139-145` — 🔵 **Security / Standards** — the fetch's anonymity is enforced by the workflow, not by this method, and it clears credential helpers differently from the push

`fetch_main` clears `credential.helper` and sets `GIT_TERMINAL_PROMPT=0`, but a persisted `http.<url>.extraheader` (what `actions/checkout` writes with `persist-credentials: true`) or a token-bearing `url.*.insteadOf` would still apply. Today this is safe only because every release-job checkout sets `persist-credentials: false`, yet the docstring claims the guarantee for the class. If that setting is ever changed, the fetch would quietly send a possibly expired checkout token and fail as `MainCouldNotBeFetchedError`.

Separately, this method disables helpers with an inline `-c credential.helper=`, while `_push_remote` uses the named `NO_CREDENTIAL_HELPER` environment. Using one mechanism, extended to reset the extra header as well (check that the reset covers URL-scoped entries) and asserted next to `test_never_fetches_with_the_releaser_token`, would make the guarantee local and auditable.

---
### `tasks/shared/main_publication.py:151-159` — 🔵 **Usability** — the unknown-outcome and "create it by hand" messages give no way to check or recover

`PushOutcomeUnknownError` asks the operator to decide whether to re-run based on whether "the remote holds vX", but it does not say how to check, or which main commit was being pushed. On the merge path that commit is a SHA that appears nowhere else in the log. This error and `MainAlreadyHoldsTheBuiltCommitError` both end with "a maintainer creates it by hand", with no pointer to how. That is a rare, high-stakes procedure: release from the tag's commit rather than main's merge, find the signed assets, and verify before un-drafting.

Suggestion: include `update.commit` and a concrete check, such as `git ls-remote origin refs/heads/main refs/tags/vX`, and link a short recovery section in `tasks/README.md` from both messages.

---
### `tasks/shared/push_report.py:126-151` — 🔵 **Code Quality** — the verdict predicates call `pop` on a property's return value

`_main_moved` and `_main_may_have_moved` both take `self._rejected_by_ref` and `.pop(MAIN_BRANCH_REF)` from it. This is correct only because the property builds a new dict on every access. If it ever became a `cached_property`, which is a natural optimisation, the first predicate would remove main from the shared dict and the second would silently misclassify in-flight rejections.

Suggestion: split without mutating, for example with a helper that returns `(main_rejection, companions)` for both predicates to use.

---

## Per-Lens Results

### Architecture
**Summary**: Clean functional core over a narrow `MainCheckout` port; dependencies point adapter to domain only. Small seams: push refspec chosen from `merges`, no guidance for failures between publish and settle, a widened CI-timing pattern that only matches historical logs, exception wording as a contract with ci_timing.

### Code Quality
**Summary**: Well built; the main gap is diagnosability (`contains`/`merge_onto` drop stderr). Minor: unreachable `AssertionError`, `pop` on a property's return value, the `merges` flag in the adapter. Dropped: parse-before-exit-check in `merge_onto` (harmless), tag ref built twice (trivial), unread exception attributes (low value).

### Test Coverage
**Summary**: Strong three-layer coverage of release-safety properties. Gaps: no real-shell expansion of the token URL, no pinned verdict for mixed updated+rejected, the failure helper lacks forward-only/tag checks, a hand-kept "pushed nothing" list, no push-raises case.

### Correctness
**Summary**: Porcelain parsing, atomic rejection reasons, merge-tree output and exit codes and the 4-push bound all fail closed; the release always happens at B. Only the CI-timing signature issues.

### Security
**Summary**: No path publishes from a tree other than B's, moves the tag, force-pushes or leaks the token. Defence-in-depth: the fetch's anonymity relies on `persist-credentials: false` in the workflow.

### Safety
**Summary**: Every "nothing was pushed" raise site was checked against what had reached the remote, and each holds. Residual: `gh release create` without `--verify-tag` could fall back to main's HEAD (M) if the tag were not visible; a failed settle in the stable job skips the post-stable prerelease without saying so; ruleset must allow merge commits.

### Standards
**Summary**: Follows conventions. Minor: credential helpers disabled two ways; docstring describes ordering owned by `_publish`; Linear sync state bundled into the PR.

### Usability
**Summary**: Messages are accurate about what reached the remote. Gaps: no guidance after a post-publish `create_release` failure (downgraded from major to minor on verification: `upload_and_verify_release` already alerts and keeps the draft, and the gap predates this PR), lost stderr, no check command or recovery runbook, inconsistent next steps, unclassified CI-timing failures.
