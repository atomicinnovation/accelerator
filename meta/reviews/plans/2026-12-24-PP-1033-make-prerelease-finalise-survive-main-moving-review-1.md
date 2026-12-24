---
type: "plan-review"
id: "2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving-review-1"
title: "Plan Review: Make Prerelease Finalise Survive Main Moving Implementation Plan"
date: "2026-12-24T14:34:20+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-24-PP-1033-make-prerelease-finalise-survive-main-moving"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "compatibility", "standards"]
review_number: 1
review_pass: 4
tags: ["build-system", "ci", "release", "prerelease", "git"]
last_updated: "2026-12-24T15:03:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Make Prerelease Finalise Survive Main Moving Implementation Plan

**Verdict:** REVISE

The plan's structure is sound and every lens credits it: a pure push
report, a bounded domain loop over a narrow port, a git adapter, an
off-tree merge that keeps the release verified from B's tree, atomic
pushes of an unchanged tag, and a classifier that refuses anything it does
not recognise. The gaps are at the edges. The loop never checks that the
fetched tip descends from what it built on, so a rewound `main` would have
excised history merged back with a ruleset-bypassing token. A push with no
per-ref status is reported as "nothing was published" when its outcome is
unknown. Several tests would pass before the code they demand exists or
break for the wrong reason, and the new exception names fail the repo's
ruff N818 rule.

### Cross-Cutting Themes

- **Unchecked ancestry of the fetched tip** (flagged by: security, safety)
  — D4 assumes `main` only fast-forwards, but nothing enforces it before
  merging B back in. A rewritten `main` would be undone automatically.
- **Existing `_publish` callers in `test_release.py`** (flagged by:
  test-coverage, compatibility, standards, correctness, code-quality) —
  `TestStagedManifestGuard` is missed, `_publish(ctx)` gains a required
  `kind`, and patching `main_publication.publish_onto_main` would not take
  effect.
- **Message/signature coupling untested** (flagged by: test-coverage,
  architecture, compatibility) — the CI timing patterns are tested against
  hand-typed strings, not the real exception messages.
- **In-flight reason set too narrow** (flagged by: compatibility,
  correctness) — receive-pack's companion-ref reasons (`atomic push
  failure`, mixed failed-ref-update reasons) and GitHub's possible
  `incorrect old value provided` are classified REFUSED.
- **`merge-tree` exit-code handling** (flagged by: security, safety) — a
  conflicted `merge-tree` still prints a tree id; nothing pins that
  `commit-tree` never runs after a non-zero exit.
- **Side effects and git syntax in the domain** (flagged by: architecture,
  code-quality) — the loop prints directly and `MainUpdate` carries a git
  refspec.
- **Harness fixture hazards** (flagged by: correctness, test-coverage) —
  adjacent `version`/`description` lines conflict; branch name,
  `RELEASER_TOKEN`, control-file placement and handshake timeouts are
  unstated.

### Tradeoff Analysis

- **Safety vs simplicity on unknown outcomes**: safety suggests confirming
  an unknown push outcome with a fetch. Recommendation: report the outcome
  as unknown and name what to check, and detect a landed push on the
  fetches the merge path already makes, without adding a fetch to the
  failure path.

### Findings

#### Major

- 🟡 **Security / Safety**: No check that the fetched tip descends from the push's base
  **Location**: Phase 2, bounded loop; D4
  A rewound or rewritten `main` would get B's excised history merged back and a release published from it; today that is a harmless rejection.
- 🟡 **Safety**: "Nothing was published" is asserted for pushes whose outcome is unknown
  **Location**: Phase 1, PushReport.of / PushRefused
  A non-zero exit with no per-ref status can follow a server-side apply.
- 🟡 **Standards**: New exception names break ruff N818
  **Location**: Phases 1-3 exceptions
  `select = ["ALL"]` with no N818 ignore; every existing exception ends in `Error`.
- 🟡 **Test Coverage**: Phase 1 acceptance tests pass against today's code
  **Location**: Phase 1 tests
  Nothing demands `--porcelain` or `PushRefused`.
- 🟡 **Test Coverage / Compatibility / Standards / Correctness / Code Quality**: `test_release.py` callers missed and patch target ineffective
  **Location**: Phase 1 §5, Phase 2 §4
  `TestStagedManifestGuard` and every `tr._publish(ctx)` call break for the wrong reason.
- 🟡 **Test Coverage / Architecture**: Signatures tested against hand-typed strings
  **Location**: Phase 5 tests; D6
  Rewording an exception keeps tests green while classification silently stops.
- 🟡 **Compatibility / Correctness**: MAIN_MAY_HAVE_MOVED expects a pairing receive-pack does not produce
  **Location**: Phase 4
  Companion refs read `atomic push failure` or a different failed-ref-update reason.
- 🟡 **Correctness / Test Coverage**: Clean bump-owned advance conflicts on adjacent lines
  **Location**: Phase 1 harness; Phase 3 clean-change test
  The `description` line sits next to `version` in the real file.

#### Minor

- 🔵 **Safety**: The loop does not recognise its own push having landed — **Location**: Phase 2 loop
- 🔵 **Security / Safety**: `merge-tree` conflict fail-closed rests on unspecified `_output` / `warn=True` handling — **Location**: Phase 2 §3, Phase 3
- 🔵 **Safety**: A failed post-release fast-forward reports a published release as failed — **Location**: Phase 2 §4
- 🔵 **Security**: New commands interpolate the origin URL and tag unquoted — **Location**: Phase 1 §4, Phase 2 §3
- 🔵 **Security**: Harness's `denyNonFastForwards` would mask a force-push regression — **Location**: Phase 1 harness; D7
- 🔵 **Correctness**: Final-push in-flight verdict reported as kept-moving without confirming fetch — **Location**: Phase 2 loop / Phase 4
- 🔵 **Correctness**: Unrecognised `!` summaries must count as rejections — **Location**: Phase 1 §2
- 🔵 **Code Quality**: Loop checks the verdict twice and exits via `break` — **Location**: Phase 2 §2
- 🔵 **Code Quality**: Merge path is the default for any unrefused verdict — **Location**: Phase 4
- 🔵 **Code Quality**: `PushRefused` message empty when no ref was rejected — **Location**: Phase 1 §3
- 🔵 **Code Quality**: Frozen-files abstraction generic, message CHANGELOG-specific — **Location**: Phase 2 §2
- 🔵 **Architecture / Code Quality**: Domain loop prints; refspec syntax in `MainUpdate` — **Location**: Phase 1 §3, Phase 2 §2
- 🔵 **Architecture**: "Move the branch last" lives in caller line order — **Location**: Phase 2 §4
- 🔵 **Architecture**: Frozen path duplicated from `paths.CHANGELOG`, away from prepare — **Location**: Phase 2 §2
- 🔵 **Code Quality**: Harness control-file protocol has no single owner; `finalise` returns loose values — **Location**: Phase 1 §1
- 🔵 **Test Coverage**: Phase 3 tests partly green before Phase 3; filter skips one — **Location**: Phase 3
- 🔵 **Test Coverage**: No test runs the frozen-file check on a retry — **Location**: Phase 2 tests
- 🔵 **Test Coverage**: Tag-peels check misses a re-created tag; criterion 3 skips criterion-2 checks — **Location**: Phase 2 tests
- 🔵 **Test Coverage**: Harness determinism details unstated — **Location**: Phase 1 §1
- 🔵 **Test Coverage**: In-flight handshake timeout fails confusingly — **Location**: Phase 4
- 🔵 **Test Coverage**: Surviving loop/adapter mutations — **Location**: Phase 2 tests
- 🔵 **Test Coverage / Compatibility**: The figure of 7 is not checked by the named tests — **Location**: Phase 5
- 🔵 **Compatibility**: git 2.38 floor recorded only in the Decision Log — **Location**: D1
- 🔵 **Compatibility**: GitHub's lost-race wording may be missing — **Location**: Phase 4 / D10
- 🔵 **Compatibility**: Conflict paths parsed without `-z` — **Location**: Phase 3
- 🔵 **Standards**: Phase filters miss tests the phase names — **Location**: Phases 3 and 5
- 🔵 **Standards**: Integration harness imports from the unit-test tree — **Location**: Phase 1 §1
- 🔵 **Standards**: A test name and a D4 pin are truncated — **Location**: Phase 2 tests; D4

#### Suggestions

- 🔵 **Security**: Disable credential helpers on the push and fetch — **Location**: D4
- 🔵 **Safety**: Bound network stalls while holding the release lock — **Location**: Phase 2 §3
- 🔵 **Architecture**: Name a failed fetch — **Location**: Phase 2 §3
- 🔵 **Code Quality**: Give the publication failures a common base carrying domain values — **Location**: Phases 2-3
- 🔵 **Correctness**: Assert the non-fast-forward test's first push reads `non-fast-forward` — **Location**: Phase 2 tests
- 🔵 **Compatibility**: Write synthetic signature steps as real job-log lines — **Location**: Phase 5
- 🔵 **Standards**: Sketch lines exceed 80 columns — **Location**: Phases 1-2 sketches

### Strengths

- ✅ Clean functional core / imperative shell split (D11) matching the existing Protocol ports in `tasks/shared/`, each layer tested at its own level.
- ✅ The off-tree merge makes "verified from B's tree" structural: the shim and public key stay B's through the release.
- ✅ Atomic pushes of one unchanged tag object; no `+`, `--force` or lease; the marketplace pin resolves to B.
- ✅ Classification fails closed; only client-written moved-`main` statuses trigger a merge; D10 demands fetched evidence for ambiguous rejections.
- ✅ Exactly 4 pushes, never a fifth; merge base stays B's parent on every retry; CHANGELOG guard diffs from B's parent each time.
- ✅ The fetch is narrow, anonymous and writes only `FETCH_HEAD`; the token stays an unexpanded shell variable.
- ✅ A real-git harness with a waiting hook and outside mover produces git's genuine in-flight rejection; the recorder checks release ordering as behaviour.
- ✅ Phases are independently mergeable and each is no less safe than today.

### Recommended Changes

1. **Guard ancestry and detect a landed push after each fetch** (addresses: ancestry; own push landed) — refuse when `based_on` is not an ancestor of the tip; stop with a named error when B already is.
2. **Report an unknown push outcome honestly** (addresses: "nothing was published"; empty message) — distinct message naming the exit code and what to check.
3. **Rename exceptions with an `Error` suffix under a common base** (addresses: N818; exception family).
4. **Make Phase 1 and Phase 3 tests red first** (addresses: red-first; Phase 3 partly green; filters).
5. **List every `test_release.py` site and patch at the use site** (addresses: test callers).
6. **Build signature tests from the real messages** (addresses: coupling; fixture realism; figure of 7).
7. **Widen and confirm the in-flight verdict; count unknown `!` lines as rejections; make retry conditions exhaustive** (addresses: Phase 4 pairing; mixed reasons; GitHub wording; final push; `!` lines; default merge path).
8. **Check `merge-tree`'s exit before reading it, with `-z`** (addresses: exit handling; `-z`).
9. **Harden the harness** (addresses: adjacent lines; determinism; control protocol; handshake timeout; cross-tree import; force-push masking).
10. **Move refspec rendering and announcing out of the domain; own the release ordering** (addresses: print; refspec; ordering; frozen path).
11. **Harden commands** (addresses: quoting; credential helpers; stalls; fetch failure; fast-forward failure; git floor).
12. **Close test gaps** (addresses: retry frozen check; tag identity; criterion 3; mutations; non-fast-forward assertion; truncated name; widths).

## Per-Lens Results

### Architecture

**Summary**: A sound functional-core/imperative-shell structure matching the Protocol ports in `tasks/shared/`. Weaknesses are small: one sequencing invariant lives outside the domain, git and repository details leak into domain types, the loop prints, and message/signature coupling is unenforced.

**Findings**:
- 🔵 minor/high — Phase 2 §4: "Move the branch last" invariant lives in the caller. Ordering is enforced by line order in `_publish`, which siblings will edit; make it explicit in the domain or a named helper.
- 🔵 minor/medium — Phase 2 §2: Stable prepare's rewrites duplicated away from prepare. Derive from `paths.CHANGELOG`; define kinds beside the prepare tasks.
- 🔵 minor/medium — Phase 5: Message/signature coupling unenforced. Build signature test lines from `str(...)` of the real exceptions.
- 🔵 minor/medium — Phase 2 §2: Print inside the functional core. Announce through the port or an injected reporter.
- 🔵 suggestion/medium — Phase 2 §3: A failed fetch raises an unnamed `UnexpectedExit`. Wrap in a named failure.
- 🔵 suggestion/low — Phase 1 §3: Refspec syntax in `MainUpdate`. Let the adapter render it.

### Code Quality

**Summary**: Three independently testable parts with precise domain names. Risks: refspec syntax in a domain type, a harder-than-necessary loop that defaults unknown verdicts to merging, an unowned harness control protocol, and gaps in the test-patching plan.

**Findings**:
- 🔵 minor/high — Phase 1 §3, Phase 2 §2: Git refspec syntax leaks into `MainUpdate`; `MAIN_BRANCH_REF` lives in the parser.
- 🔵 minor/medium — Phase 2 §2: Loop checks the verdict twice and exits through `break`; use guard clauses.
- 🔵 minor/medium — Phase 4: Merge path is the default for any unrefused verdict; make it exhaustive.
- 🔵 minor/medium — Phase 1 §3: `PushRefused` has an empty reason when no ref was rejected.
- 🔵 minor/medium — Phase 2 §2: Generic frozen-files abstraction with a CHANGELOG-specific message.
- 🔵 minor/medium — Phase 2 §2: The domain loop writes to stdout directly.
- 🔵 minor/high — Phase 1 §5, Phase 2 §4: `TestStagedManifestGuard` missed; `main_publication.publish_onto_main` patch target would not take effect.
- 🔵 minor/medium — Phase 1 §1: Harness control-file protocol has no single owner; `finalise` returns four loose values.
- 🔵 suggestion/low — Phases 2-3: Publication failures share no base type and carry context inconsistently.

### Test Coverage

**Summary**: Strong risk coverage with a real-git acceptance suite for both tasks. Main gaps: tests that would pass before their code exists, missed `test_release.py` updates, mutations no assertion would catch, signatures not tied to real messages, and unstated harness hermeticity details.

**Findings**:
- 🟡 major/high — Phase 1 tests: Acceptance tests pass against today's code; assert the exact `--porcelain` command and `PushRefused` type and message.
- 🟡 major/high — Phase 1 §5 / Phase 2 §4: Existing `test_release.py` tests break for the wrong reason; patch at the use site and pass a kind.
- 🟡 major/medium — Phase 5: Signatures tested against hand-typed strings.
- 🔵 minor/high — Phase 3: Tests partly green before Phase 3; `--filter conflict` skips one.
- 🔵 minor/medium — Phase 2 tests: No test runs the frozen-file check on a retry.
- 🔵 minor/medium — Phase 2 tests: Tag-peels check misses a re-created tag; criterion 3 does not repeat criterion-2 checks.
- 🔵 minor/medium — Phase 1 §1: Branch name, `RELEASER_TOKEN`, absolute paths, control-file placement and `plugin.json` layout unstated.
- 🔵 minor/medium — Phase 4: Handshake timeout fails confusingly.
- 🔵 minor/medium — Phase 2 tests: Fetch/merge counts in kept-moving, merge-refspec porcelain, `files_changed`, and upload-failure ordering untested.
- 🔵 minor/medium — Phase 5: The figure of 7 is not checked by the named tests.

### Correctness

**Summary**: The bounded loop is logically sound and git plumbing is used correctly. Remaining defects are at the edges of classification and in one harness fixture.

**Findings**:
- 🟡 major/medium — Phase 1 harness / Phase 3: Clean bump-owned advance conflicts if `description` is adjacent to `version`.
- 🔵 minor/high — Phase 2 / Phase 4: An in-flight rejection on the 4th push is reported as kept-moving without a confirming fetch.
- 🔵 minor/medium — Phase 4: Mixed ref-update failure reasons across refs are REFUSED.
- 🔵 minor/medium — Phase 1 §2: `!` lines with other summaries must count as rejections; ACCEPTED only on exit 0 with no `!`.
- 🔵 minor/high — Phase 1 §5 / Phase 2 §4: `TestStagedManifestGuard` also patches `tgit.push`.
- 🔵 suggestion/medium — Phase 2 tests: Assert the non-fast-forward test's first push really reads `non-fast-forward`.

### Security

**Summary**: Well built: unexpanded token, anonymous fetch, unchanged tag object, release verified from B's tree, fail-closed classification. One significant gap: no ancestry check before merging a fetched tip.

**Findings**:
- 🟡 major/medium — Phase 2 §2-3; D4: No check that the fetched tip descends from B's parent; run `merge-base --is-ancestor` and refuse.
- 🔵 minor/medium — Phase 2 §3: Conflict fail-closed rests on an unspecified `_output` raising.
- 🔵 minor/medium — Phase 1 §4, Phase 2 §3: Origin URL and tag interpolated unquoted into commands run with a bypass token.
- 🔵 minor/medium — Phase 1 harness; D7: `denyNonFastForwards` models a guard production lacks for the App; assert no `+`/`--force` and ancestry after each accepted push.
- 🔵 suggestion/low — D4: A system credential helper could store the URL-embedded token; run with `-c credential.helper=`.

### Safety

**Summary**: Atomic, bounded, fail-closed, release from B's tree; no new partial-publication state. Gaps are where a push's outcome is unknown or `main`'s history does not match assumptions, and a post-release fast-forward failure would mislead.

**Findings**:
- 🟡 major/medium — Phase 1 §2-3: "Nothing was published" asserted for unknown outcomes.
- 🔵 minor/medium — Phase 2 / Phase 4: The loop does not recognise its own push having landed.
- 🔵 minor/medium — Phase 2 §3; D4: "main only fast-forwards" assumed, not checked.
- 🔵 minor/high — Phase 3: With `warn=True` a conflicted tree could reach `commit-tree`; check the exit before reading output.
- 🔵 minor/medium — Phase 2 §4: A failed fast-forward after release reports a published release as failed.
- 🔵 suggestion/medium — Phase 2 §3, Phase 1 §4: No stall bound on network operations under the release lock.

### Compatibility

**Summary**: Most contracts hold; moved-`main` statuses are client-written. Weak spots are server-side `[remote rejected]` reasons, missed `_publish` test callers, and the unstated git 2.38 floor.

**Findings**:
- 🟡 major/medium — Phase 4: MAIN_MAY_HAVE_MOVED expects a pairing receive-pack never produces (`atomic push failure` on companions).
- 🟡 major/high — Phase 1 §5, Phase 2 §4: Existing `_publish` test callers not all named; patch target would not take effect.
- 🔵 minor/medium — D1: git 2.38 floor recorded only in the Decision Log; add to prerequisites and the harness.
- 🔵 minor/low — Phase 4 / D10: GitHub may report `incorrect old value provided`.
- 🔵 minor/medium — Phase 3: Parse conflict paths with `-z`.
- 🔵 suggestion/medium — Phase 5: Make synthetic fixtures match real job-log output; state why the figure stays 7.

### Standards

**Summary**: Modules, tests, lanes and the Decision Log follow conventions. One hard conflict: exception names fail N818. Smaller gaps in filters, test updates, cross-tree imports and truncated names.

**Findings**:
- 🟡 major/high — Phases 1-3: New exception names break N818.
- 🔵 minor/high — Phase 1 §5, Phase 2 §4: `TestStagedManifestGuard` not listed.
- 🔵 minor/high — Phases 3, 5: Phase filters miss tests the phase names.
- 🔵 minor/medium — Phase 1 §1: Integration harness imports from the unit-test tree.
- 🔵 minor/medium — Phase 2; D4: A test name and pin truncated with an ellipsis.
- 🔵 suggestion/medium — Sketches: Lines exceed 80 columns.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-24T14:51:38+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Security / Safety**: No check that the fetched tip descends from the push's base — Resolved (D12, `_confirm_main_moved`)
- 🟡 **Safety**: "Nothing was published" asserted for unknown outcomes — Partially resolved (no-status pushes are unknown; `[remote failure]` still refused)
- 🟡 **Standards**: Exception names break N818 — Resolved
- 🟡 **Test Coverage**: Phase 1 acceptance tests pass against today's code — Resolved
- 🟡 **Test Coverage / Compatibility / Standards / Correctness / Code Quality**: `test_release.py` callers — Resolved
- 🟡 **Test Coverage / Architecture**: Signatures tested against hand-typed strings — Resolved
- 🟡 **Compatibility / Correctness**: In-flight companion reasons — Resolved (rule now too wide; see below)
- 🟡 **Correctness / Test Coverage**: Adjacent-line fixture conflict — Resolved
- 🔵 Minor and suggestion findings from pass 1 — Resolved, except: refspec constant placement and frozen-files message (partially resolved); D4's truncated pin (corrected only through D15); fetch stall-flag assertion elided; the figure of 7 argued rather than tested (accepted: no historical logs to test against).

### New Issues Introduced
- 🟡 **Safety / Test Coverage / Correctness**: `[remote failure]` is classified REFUSED with a "nothing was published" message, though git prints it when the remote may have applied the update; a planned test pins it.
- 🔵 **Correctness**: Widened in-flight rule admits the tag's own ref-update failure, contrary to Requirement 6.
- 🔵 **Correctness / Compatibility**: `shlex.quote` leaves the token-URL fragments unquoted, contradicting the pinned test string.
- 🔵 **Correctness**: Trailing NUL yields an empty conflict path.
- 🔵 **Security**: The token rewrite now applies to any URL scheme, not only `https`.
- 🔵 **Safety**: Several merge-path git failures surface as raw `UnexpectedExit` without saying nothing was published.
- 🔵 **Architecture**: Merge-message policy (`[skip ci]`) lives in the adapter; the adapter builds domain errors; `settle` depends on the whole port; `LocalCheckoutNotAdvancedError` has no stated home.
- 🔵 **Code Quality**: `assert_never` on a property-access subject; Phase 1 `announce` parameter no test demands; `paths.` namespace and a `version` parameter shadowing the module; frozen files half-generic; unmoved-tip refusal does not say `main` was unmoved; inconsistent value retention; two encodings of "merged".
- 🔵 **Standards**: Partial supersession in D14/D15 leaves active entries with stale anchors; a test named "after two merges" covers three.
- 🔵 **Test Coverage**: No real-git test of an unknown outcome; signature precedence unpinned; some "red first" tests are green at their phase.
- 🔵 Suggestions: validate commit ids; bound the push's stall via its environment.

### Assessment
One major finding remains after deduplication (the `[remote failure]` classification, flagged by three lenses), which is below the revise threshold, so the plan is acceptable. Every finding, major and minor, was then fixed in the plan: `[remote failure]` and no-status pushes are `OUTCOME_UNKNOWN`; the in-flight rule admits only companion reasons on other refs; quoting tests pin `shlex.quote`'s real output and the token goes only over `https`; commit ids are validated where read; the push's stall bound travels in its environment; the domain owns failure meaning, the merge message and a `GitFailedAfterARejectionError` wrapper; `settle` takes a one-method `LocalBranch`; `LocalCheckoutNotAdvancedError` sits outside the publication family; Decision Log anchors are updated in place; regression guards are marked; a dropped-connection acceptance test and a signature-precedence test are added.

## Re-Review (Pass 3) — 2026-12-24T14:59:35+00:00

**Verdict:** COMMENT

### Previously Identified Issues
- 🟡 **Safety / Test Coverage / Correctness**: `[remote failure]` classified REFUSED — Resolved (unreported refs are `OUTCOME_UNKNOWN`)
- 🔵 **Correctness**: Widened in-flight rule admits the tag's own failure — Resolved for per-ref reasons; the transaction-wide case is inherently unattributable (now stated in D10)
- 🔵 **Correctness / Compatibility**: `shlex.quote` vs pinned token string — Resolved
- 🔵 **Correctness**: Trailing NUL empty conflict path — Resolved
- 🔵 **Security**: Token rewrite for any scheme — Resolved
- 🔵 **Safety**: Raw `UnexpectedExit` on the merge path — Resolved
- 🔵 **Architecture**: Merge message in adapter; adapter-built errors; `settle` port width; `LocalCheckoutNotAdvancedError` home — Resolved
- 🔵 **Code Quality**: `assert_never` subject; Phase 1 `announce`; `paths.`/`version` naming; half-generic frozen files; unmoved-tip message; value retention; two encodings of merged — Resolved
- 🔵 **Standards**: Partial supersession; misnamed criterion-3 test — Resolved
- 🔵 **Test Coverage**: Real-git unknown outcome; signature precedence — Resolved; red-first labelling — Partially resolved

### New Issues Introduced
- 🔵 **Safety / Correctness / Compatibility**: The push's 1000 B/s, 60 s stall bound could abort a push the server is still applying, creating the unknown-outcome state.
- 🔵 **Compatibility**: The https-only token rule fails a push that succeeds today on a non-https origin.
- 🔵 **Safety**: The unknown-outcome message names what to check but not what to do.
- 🔵 **Safety / Code Quality / Correctness**: Prose says the fetch runs with `warn=True`; the sketch relies on it raising.
- 🔵 **Correctness / Test Coverage**: `ACCEPTED` decided by exit 0 alone, not by a status for both refs.
- 🔵 **Correctness**: The tag-lock REFUSED case tested is one stock receive-pack never emits.
- 🔵 **Code Quality**: Broad `except Exception` relabels programming errors as git failures; `GitFailedAfterARejectionError` wording names merging; `PublishedMain.built` unused; `RefStatus` admits an impossible state; final-push confirmation reads as side-effect only.
- 🔵 **Architecture**: `MainPublicationError`'s stated meaning does not fit all members.
- 🔵 **Standards**: D1's `merge_onto` anchor goes stale in Phase 3; D6, D11, D15 anchors missing or unsketched.
- 🔵 **Test Coverage**: Some red-first tests already green; no message-contract test; in-flight equal-reason branch untested; object-id and `--ff-only` partly tested; no exit-0 incomplete-report test; dropped-connection test does not assert the remote is unchanged.
- 🔵 Suggestions: reset credential helpers on the push; validate the merge-tree tree id; restrict the token to the expected host; state Requirement 2 equivalence on the token path.

### Assessment
No critical or major findings remain; the plan is ready for implementation. All pass-3 findings were then fixed in the plan: the push carries a dead-connection bound (1 B/s for 600 s, D16) and, under the token, a credential-helper reset in its environment, with its command text unchanged; a non-https origin is pushed to as `origin` without the token, as today; `ACCEPTED` needs an updated status for both refs; the unknown-outcome message says what to do; the adapter raises only `CheckoutCommandError`, which one `_translating` helper maps to named errors; every object id, including the tree, is validated; `PublishedMain` holds only its update and `RefStatus` a single outcome; the loop raises kept-moving where it decides; the family's meaning is "stopped before any release was created"; D10 states the transaction-wide attribution limit; anchors for D1, D6, D11 and D15 are fixed; regression guards are labelled and the missing tests are added. Restricting the token to a fixed host was not adopted: the host is the one `actions/checkout` sets, as today.

## Re-Review (Pass 4) — 2026-12-24T15:03:23+00:00

**Verdict:** COMMENT

A final check by the correctness and safety lenses of the pass-3 edits.

### Previously Identified Issues
- All pass-3 findings — Resolved (the loop, verdict rules, translation, push environment, origin handling and object-id validation are consistent across phases, and the counts match criteria 1-6 and 9).

### New Issues Introduced
- 🔵 **Correctness**: The message-contract test contradicted the `PushRefusedError` wording and the capitalised frozen-file sentence.
- 🔵 **Correctness**: `_push_remote` read the origin URL on every push, outside `_translating` on retries.
- 🔵 **Correctness**: Phase 4 did not state where `MAIN_MAY_HAVE_MOVED` sits in the verdict order.
- 🔵 **Safety**: "Create the release from the tag" names no supported mechanism.
- 🔵 **Safety**: A failed stable-job fast-forward skips the post-stable prerelease without saying so.
- 🔵 **Safety** (suggestion): The unknown-outcome message should point at git's error for pre-transfer failures.

### Assessment
No critical or major findings. All six items were fixed in the plan: `PushRefusedError` and the frozen-file message carry the contract wording; the origin URL is read only under the token, as today; `MAIN_MAY_HAVE_MOVED` is decided with `MAIN_MOVED`, after `OUTCOME_UNKNOWN`, with a `[remote failure]` regression guard; the published-without-release messages say not to re-run and that a maintainer creates the release by hand; D1's cost records the skipped post-stable prerelease; the unknown-outcome message points at git's error. The plan is ready for implementation.
