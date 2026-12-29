---
type: "plan-review"
id: "2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling-review-1"
title: "Plan Review: Dependency-Pinning Convention for the Build Tooling Implementation Plan"
date: "2026-12-29T23:31:16+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1111-dependency-pinning-convention-for-the-build-tooling"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "security", "safety", "standards"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-29T23:46:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Dependency-Pinning Convention for the Build Tooling Implementation Plan

**Verdict:** REVISE

The phasing is sound — the drift check lands first, every gate reuses an
established pattern, and policy sits in a pure module behind thin shells.
The weaknesses concentrate in two places: the drift check can be defeated by
the bare inner `uv run` calls, and the Phase 5 automerge design grants but
never withdraws, classifies against the wrong base, and leaves several ways
for an unreviewed change to merge.

### Cross-Cutting Themes

- **Automerge is never withdrawn** (flagged by: security, safety,
  architecture) — a later push that fails classification leaves auto-merge on;
  the gate checks the PR author, not the pusher; nothing binds the merge to the
  classified commit.
- **The floor rule is answered two ways** (flagged by: architecture,
  correctness) — the conformance test requires floor == lock permanently,
  while the classifier treats lock-only changes as mergeable.
- **Lock-only and non-dependency changes pass unexamined** (flagged by:
  architecture, safety, security, test-coverage, correctness) — transitive
  major moves, lock source changes, `[tool.uv]` edits and ranged-to-exact
  switches are all "in range".
- **Trust-path packages become auto-mergeable** (flagged by: safety,
  correctness) — `httpx` and `cryptography` are exercised live only on push,
  and a `GITHUB_TOKEN` auto-merge starts no push pipeline.
- **Classifier returns a bare bool** (flagged by: code-quality, architecture)
  — no reasons, and failure looks like "not eligible".

### Tradeoff Analysis

- **Strict floor == lock vs tolerance of lock-only bumps**: equality keeps
  floors honest but makes every lock-only bump of a direct dependency red;
  recommend equality plus a classifier that allows lock-only moves only for
  transitive packages, and pass the choice back to the user.

### Findings

#### Major

- 🟡 **Safety**: Inner `uv run` calls re-lock silently and can hide the drift the check exists to catch
  **Location**: Phase 1
- 🟡 **Safety / Security / Architecture**: Auto-merge is enabled but never disabled, and not bound to the classified commit
  **Location**: Phase 5, Section 2
- 🟡 **Security**: The job with write permission may execute caches written by the PR's own CI runs
  **Location**: Phase 5, Section 2
- 🟡 **Security**: No release-age cooldown before auto-merging upstream releases
  **Location**: Phases 4-5
- 🟡 **Safety / Correctness**: Trust-anchor dependencies become auto-mergeable while their code path runs only on push
  **Location**: Phase 3, Section 3 with Phase 5
- 🟡 **Architecture / Correctness**: Conformance test and classifier apply different floor-raise rules
  **Location**: Phase 3, Section 2 and Phase 5, Section 1
- 🟡 **Architecture**: Lock-only changes to transitive packages count as in range without being acknowledged
  **Location**: Phase 5, Section 1
- 🟡 **Correctness**: Classification diffs against base.sha rather than the merge base, and never rejects a lowered floor
  **Location**: Phase 5, Section 1
- 🟡 **Correctness**: Concurrently auto-merged updates land merged states no CI run has checked
  **Location**: Phase 5
- 🟡 **Correctness**: `pytest.raises(Exit, match=...)` can never match invoke's `Exit`
  **Location**: Phase 1, Section 1
- 🟡 **Correctness**: Resolved-version comparison raises KeyError on the virtual root package
  **Location**: Phase 3, Section 3
- 🟡 **Code Quality**: Update classification returns a bare bool and conflates "not eligible" with failure
  **Location**: Phase 5, Section 1
- 🟡 **Code Quality**: Convention rules are split between `parse` and `follows_convention`
  **Location**: Phase 3, Section 1
- 🟡 **Test Coverage**: Classifier has no case for non-dependency edits to pyproject.toml
  **Location**: Phase 5, Section 1
- 🟡 **Test Coverage**: Missing mutation-killing cases: mixed changes, lowered floors, nested file paths
  **Location**: Phase 5, Section 1
- 🟡 **Test Coverage**: No tests that the update-scope task fails closed when its subprocesses fail
  **Location**: Phase 5, Section 1
- 🟡 **Test Coverage**: Drift detection by real uv is only verified manually
  **Location**: Phase 1
- 🟡 **Standards**: `UnconventionalRequirement` breaks the `*Error` naming ruff enforces (N818)
  **Location**: Phase 3, Section 1
- 🟡 **Standards**: `deps:update-scope` is used by the workflow but never declared in mise.toml
  **Location**: Phase 5

#### Minor

- 🔵 **Code Quality**: `next_major_ceiling` returns a minor ceiling for 0.x
- 🔵 **Code Quality / Architecture**: Classifier signature mixes file scope with range comparison
- 🔵 **Code Quality**: `_comment_above` would be copied rather than shared
- 🔵 **Code Quality / Correctness**: String versions and a narrow parser; reordered or spaced specifiers
- 🔵 **Code Quality**: Rewrite silently drops "why this dependency exists" comments
- 🔵 **Security**: Pre-release guard optional while `prerelease = "allow"` stays on
- 🔵 **Security**: Lock-only changes accepted without checking their sources
- 🔵 **Safety**: Deleting the workflow does not stop PRs already set to auto-merge
- 🔵 **Test Coverage**: Operator mutations and Dependabot's output shape untested
- 🔵 **Test Coverage**: Workflow tests do not check the merge gating or step inputs
- 🔵 **Test Coverage**: Pre-release test never fails; `[tool.uv]`-unchanged has no test
- 🔵 **Test Coverage**: Exact-pin reason assertion satisfied by any path
- 🔵 **Standards**: Pass/fail predicate named like an action in an install-only namespace
- 🔵 **Standards**: One concept, four names in Phase 5
- 🔵 **Standards**: Replacing the tasks/CLAUDE.md bullet drops "Shared helpers live in tasks/shared/"
- 🔵 **Standards**: No test file named for the update-scope task
- 🔵 **Architecture**: No recovery path when Dependabot's uv writes a different lock
- 🔵 **Correctness**: Classifier compares only requirements; other manifest edits unconstrained

#### Suggestions

- 🔵 **Code Quality / Architecture**: Drop the subprocess committed-lock unit test
- 🔵 **Code Quality**: Give the `Exact pin:` comment a fixed shape
- 🔵 **Architecture**: One `locked_versions` reader in the model
- 🔵 **Test Coverage**: Validate dependabot.yml against its schema
- 🔵 **Safety**: Baseline for the version comparison assumes `@-`
- 🔵 **Correctness**: The classifier must import only build-group packages

### Strengths

- ✅ The drift check lands first, so every later manifest change is checked.
- ✅ Every gate reuses an established pattern (`git_tokens`, `test_vcs_pin_lockstep`, `_BUILD_SYSTEM_CHECK_GATES`), and CI gains no job.
- ✅ Policy lives in a pure module behind thin invoke and workflow shells.
- ✅ The automerge workflow uses `pull_request`, top-level `permissions: {}`, and checks out the base commit.
- ✅ The classifier fails closed on anything it does not understand.
- ✅ Per-phase rollback, with proposals (Phase 4) separated from automatic merging (Phase 5).
- ✅ The proposed manifest's floors and ceilings match `uv.lock` exactly.

### Recommended Changes

1. **Make the drift check authoritative** — `--frozen` on every inner `uv run`, a guard that keeps it so, the check run with frozen mode explicitly off, a real-uv drift test in the integration lane, and `Exit` asserted through `.message`.
2. **Settle the floor rule once** — floor equals the lock, every in-range update raises it, and lock-only changes are in range only for transitive packages.
3. **Model the in-range update explicitly** — a `DependencyUpdate` with named, reason-giving predicates covering files, the rest of the manifest, ceilings, exact pins, lowered floors, form switches, pre-releases, transitive majors and lock sources; compared from the merge base.
4. **Split the workflow** — an unprivileged classify job with no caches, and a reconcile job that enables auto-merge bound to the head commit or disables it, gated on author, actor and commit authors.
5. **Throttle and delay proposals** — a cooldown and one open update at a time.
6. **Fix the standards and correctness slips** — `*Error` naming, mise registration, one domain name, the CLAUDE.md sentence, the comparison script.

## Per-Lens Results

Each lens returned its findings in the session; the titles above are the
lens findings verbatim, grouped by severity.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Safety**: Inner `uv run` calls re-lock silently — Resolved
- 🟡 **Safety / Security / Architecture**: Auto-merge never withdrawn — Partially resolved (disable path unreachable on failed or out-of-range classification and on human pushes)
- 🟡 **Security**: Write job may run PR-written caches — Resolved
- 🟡 **Security**: No release-age cooldown — Resolved
- 🟡 **Safety / Correctness**: Trust-path packages auto-mergeable — Partially resolved (passed back)
- 🟡 **Architecture / Correctness**: Two floor-raise rules — Resolved
- 🟡 **Architecture**: Transitive lock-only changes unacknowledged — Resolved
- 🟡 **Correctness**: Diff against base tip; lowered floor — Resolved
- 🟡 **Correctness**: Concurrent merges untested — Partially resolved (security updates escape the one-open limit)
- 🟡 **Correctness**: `Exit` match; comparison KeyError — Resolved
- 🟡 **Code Quality**: Bare bool verdict — Partially resolved (task exit code still mixes verdict and failure)
- 🟡 **Code Quality**: Rules split across parse and follows_convention — Resolved
- 🟡 **Test Coverage**: Non-dependency edits; mutation cases; fail-closed task — Resolved
- 🟡 **Test Coverage**: Real-uv drift only manual — Partially resolved
- 🟡 **Standards**: `*Error` naming; unregistered task — Resolved

### New Issues Introduced

- 🟡 **Correctness / Security / Code Quality / Test Coverage**: Out-of-range verdict exits 1, so `reconcile` and its disable branch never run
- 🟡 **Correctness / Security / Safety**: A person pushing to a Dependabot branch skips both jobs
- 🟡 **Correctness**: Banning post-failure `if:` contradicts the job-token withdrawal step every workflow needs
- 🟡 **Correctness / Code Quality**: Version ordering needed but not modelled
- 🟡 **Correctness / Test Coverage**: Packages added to or removed from the lock have no rule
- 🟡 **Architecture / Correctness / Safety / Security**: Security updates escape the cooldown and the one-open limit
- 🟡 **Security**: Build-group packages that run in release and signing jobs merge without review (passed back)
- 🟡 **Test Coverage**: No test pins the drift check's command
- 🔵 Minor: `gh pr merge` without a checkout needs the PR URL and `GH_TOKEN`; `Exact pin` shape vs wrapped comments; `[package.dev-dependencies]` also changes; Verdict stores `in_range` twice; naming of module, task and jobs; registration in `tasks/__init__.py`; scan in its own file; merge-base regression test; Dependabot fixture; emergency stop and `xargs -r`; stdlib-only rationale; lock model too narrow.

### Assessment

The drift check and the declarations are sound. Phase 5's state handling
needed rework: withdraw on every push, classify as data, enable only on an
explicit verdict. Edited before pass 3.

## Re-Review (Pass 3) — 2026-12-29

**Verdict:** COMMENT

Lenses re-run: architecture, code-quality, correctness, test-coverage,
security, safety (standards had only minors in pass 2, all addressed).

### Previously Identified Issues

- 🟡 Out-of-range verdict skipped the disable path — Resolved (withdraw on every push; enable only on an explicit verdict)
- 🟡 Human pushes skipped both jobs — Resolved
- 🟡 Post-failure `if:` ban vs the job-token step — Resolved
- 🟡 Version ordering unmodelled — Resolved
- 🟡 Lock additions and removals — Resolved
- 🟡 Security updates escaping the limits — Partially resolved (see below)
- 🟡 Drift command not pinned — Resolved
- 🔵 All pass-2 minors — Resolved

### New Issues Introduced

- 🟡 **Architecture / Security / Correctness**: The security-update flag had no readable source and defaulted to false — addressed: the flag is dropped; lock-only security updates wait for a person (no floor moves), in-range direct ones merge without the cooldown, documented and passed back
- 🟡 **Correctness**: `in_range` captured from prefixed `mise run` output — addressed: the task writes one line to the file named by `--output`
- 🔵 `order=True` Version sketch; post-releases and trailing zeros; two-dot diff in the fork test; classify step's `GH_TOKEN`; committer identity; failed withdraw relying on head-commit binding — addressed (explicit ordering, `.postN` and `4.0 == 4`, `README.md` in the fork test, token asserted, committer checked, withdraw retried and verified, a manual check of head-commit enforcement)
- 🔵 Provenance bundled into `DependencyUpdate` — accepted at this size

### Assessment

Two distinct majors remained, under the revise threshold, and both were
addressed by edits after this pass. The plan is acceptable for
implementation once the user answers the passed-back decisions.
