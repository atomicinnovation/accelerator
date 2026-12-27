---
type: "plan-review"
id: "2026-12-27-PP-1081-read-zoned-link-local-nameservers-review-1"
title: "Plan Review: Read Zoned Link-Local Nameservers Implementation Plan"
date: "2026-12-27T21:14:37+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-27-PP-1081-read-zoned-link-local-nameservers"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "compatibility", "test-coverage", "standards"]
review_number: 1
review_pass: 2
tags: ["research", "dns", "ipv6", "macos", "dependencies"]
last_updated: "2026-12-27T21:19:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Read Zoned Link-Local Nameservers Implementation Plan

**Verdict:** REVISE

The plan is basically sound. The pin move, the expected lock movement, the
deny-skip removal and the numeric release comparison all hold up against the
current lock, the research's patched-copy run and the 0.26.4 crate sources.
Three major gaps reach the REVISE threshold. The lock and notices
expectations miss a crate the bump adds (`array-const-fn-init`), the
CLI command named throughout is wrong, and the testing strategy implies
regression coverage that CI cannot provide. The remaining findings are small
edge cases in the guard and in how the criteria are worded.

### Cross-Cutting Themes

- **Pre-release handling in the guard** (flagged by: correctness,
  test-coverage) — `_release_key` drops a `-suffix`, so `0.26.4-alpha.1`
  counts as 0.26.4, no test drives that behaviour, and `+metadata` raises
  an error.
- **Expected lock diff too strict** (flagged by: correctness,
  compatibility) — `array-const-fn-init` is a new crate and
  `system-configuration-sys` is not mentioned, so the "stop if anything else
  moves" rule would trip on a correct diff.
- **Sibling hickory crates** (flagged by: correctness, test-coverage) — the
  guard floors only hickory-resolver. That is right because the fix lives in
  `hickory-resolver/src/system_conf/apple.rs`, but the plan should say so.
- **Claims about other reqwest clients** (flagged by: test-coverage,
  compatibility, standards) — the changelog's claim about other HTTP
  clients is backed only by a timing check. reqwest's Google-DNS fallback is
  the real behaviour change and is not stated.

### Findings

#### Major

- 🟡 **Compatibility**: prefix-trie 0.10.2 adds a new crate
  (array-const-fn-init) the plan does not expect
  **Location**: Phase 1, steps 3 and 4
  Both the lock-diff stop rule and the notices-diff expectation will trip on
  a correct change, and a new proc-macro joins the shipped closure without
  anyone deciding to accept it.
- 🟡 **Standards**: CHANGELOG entry and verification steps name a CLI
  command that does not exist
  **Location**: Phase 1, step 0, step 6 and Manual Verification
  The command is `accelerator research fetch web metadata`, not
  `accelerator research web metadata`.
- 🟡 **Test Coverage**: No automated test exercises the defect; the plan
  should say so where it claims coverage
  **Location**: Testing Strategy
  The guard checks a version number, and the three real-resolver tests pass
  in CI with or without the fix.

#### Minor

- 🔵 **Correctness / Test Coverage**: A pre-release of 0.26.4 is treated as
  the 0.26.4 release, and no test drives it
  **Location**: Phase 1, step 1 (`_release_key`)
  A pre-release sorts before its release in semver, and build metadata
  raises a ValueError.
- 🔵 **Correctness**: The expected lock diff may be stricter than what cargo
  produces
  **Location**: Phase 1, step 3
  `system-configuration-sys` and any added transitive crates are not
  mentioned.
- 🔵 **Test Coverage**: The "any copy below the floor fails" rule has no
  self-test
  **Location**: Phase 1, step 2
  A refactor to `max(releases)` would pass every self-test.
- 🔵 **Test Coverage**: The guard checks only hickory-resolver, though the
  fix spans proto and net too
  **Location**: Phase 1, step 1
  The plan does not record which crate the upstream fix lives in.
- 🔵 **Test Coverage**: The changelog's claim about other HTTP clients is
  only checked by timing
  **Location**: Phase 1, step 6 / Manual Verification
  The timing does not tell the before and after states apart.
- 🔵 **Standards**: Fixed entry describes a defect in features that are
  themselves unreleased
  **Location**: Phase 1, step 6
  `fetch web metadata` and `fetch doi metadata --page` are both under
  `[Unreleased]` / `### Added`.
- 🔵 **Compatibility**: An unmatched skip is a cargo-deny warning, so
  deny:check's exit code cannot confirm "no unmatched skip"
  **Location**: Success Criteria
  `tasks/deny.py` does not pass `-D warnings`.

#### Suggestions

- 🔵 **Correctness**: The guard floors only hickory-resolver, not the hickory
  crates it ships with
  **Location**: Phase 1, step 2
  Say that cargo's resolution enforces the sibling versions.
- 🔵 **Standards**: Test names hard-code the release floor that a constant
  already names
  **Location**: Phase 1, step 1
- 🔵 **Standards**: `_release_key` re-creates `_version_key` under a
  different name
  **Location**: Phase 1, step 1
- 🔵 **Compatibility**: Every reqwest client changes DNS behaviour on
  affected networks, not just the page transport
  **Location**: Phase 1, step 6 and What We're NOT Doing
  reqwest falls back to Google's public DNS when `builder_tokio()` fails.

### Strengths

- ✅ The lock movement matches a recorded `--precise 0.26.4` run, and
  `core-foundation` 0.9.4's only dependent is `system-configuration` 0.7.0,
  so the deny skip really does become unmatched.
- ✅ reqwest 0.13.5 accepts `hickory-resolver = "0.26"`, so one copy stays
  in the graph, and the MSRV holds (hickory 1.88, prefix-trie 1.81, against
  the workspace's 1.90.0).
- ✅ Release comparison is numeric, and the `0.26.10` self-test catches
  lexical ordering. The lock fixture puts hickory-proto at 0.26.4 next to
  hickory-resolver at 0.26.3, which proves the guard filters by name.
- ✅ The guard has a real red step against 0.26.3, runs in
  `test:integration:deny` (which CI runs on Linux and macOS), and needs no
  cargo or network.
- ✅ The guard follows the deny-lane precedents: a `Regression:` docstring,
  an inline lock fixture, and the `parents[3]` path. The code fits in 80
  columns, and the rewritten pin comment gives the real reason.
- ✅ The notices and deny checks are taken through their own red and green
  steps rather than assumed to pass.

### Recommended Changes

1. **Name `array-const-fn-init` in the expected lock and notices diffs, and
   accept it deliberately** (addresses: prefix-trie adds a new crate;
   expected lock diff too strict). Also name `system-configuration-sys` as
   staying at 0.6.0, and phrase the stop rule as "nothing outside
   hickory-resolver's dependency closure changes".
2. **Use `accelerator research fetch web metadata` throughout** (addresses:
   nonexistent CLI command).
3. **Drop the changelog step** (addresses: Fixed entry for unreleased
   features; changelog claim about other clients). Neither the feature nor
   the `cli/` hickory resolver is in v1.23.0.
4. **State what no automated test covers, and why there is no hermetic
   seam** (addresses: no automated test exercises the defect).
5. **Make pre-releases sort before their release, ignore build metadata, and
   pin both with self-tests** (addresses: pre-release handling).
6. **Add a `_rejecting_releases` helper with a mixed-copies self-test**
   (addresses: any copy below the floor).
7. **Name tests by behaviour, explain why `_release_key` is its own helper,
   and record that the fix lives in hickory-resolver** (addresses: the
   suggestions).
8. **Check the deny output for an `unmatched-skip` warning, and record the
   reqwest Google-DNS fallback change for the pull request** (addresses:
   deny warning; reqwest clients).

## Per-Lens Results

### Correctness

**Summary**: The plan holds up on correctness. The pin edit and
`--precise 0.26.4` were run on a scratch copy and recorded the lock movement
the plan claims. The guard compares numerically and finds the lock path
correctly. The remaining gaps are pre-release handling and the sibling-crate
lockstep.

**Findings**:
- 🔵 minor (medium): A pre-release of 0.26.4 is treated as the 0.26.4
  release. Phase 1, step 1. `0.26.4-alpha.1` gets the same key as 0.26.4,
  and `+metadata` raises a ValueError.
- 🔵 minor (medium): The expected lock diff may be stricter than what cargo
  produces. Phase 1, step 3. Name `system-configuration-sys`, allow
  transitive additions, and phrase the rule as dependency-closure-only.
- 🔵 suggestion (low): The guard floors only hickory-resolver. Phase 1,
  step 2. Say that cargo's resolution enforces the sibling versions.

### Compatibility

**Summary**: The dependency move is mostly right. reqwest needs no change,
the MSRV holds, and the deny-skip removal is correct. prefix-trie 0.10.2
adds `array-const-fn-init` 0.1.1, which the plan does not expect.

**Findings**:
- 🟡 major (high): prefix-trie 0.10.2 adds array-const-fn-init. Steps 3 and
  4. Add it to the expected additions and the notices diff, and accept it
  explicitly. Its `MIT/Apache-2.0` slash licence form is read as
  `MIT OR Apache-2.0`.
- 🔵 minor (medium): An unmatched skip is a warning. Success Criteria.
  Read the output for the warning, since the exit code cannot show it.
- 🔵 suggestion (high): Every reqwest client changes DNS behaviour on
  affected networks. reqwest falls back to Google DNS today. Say so in the
  PR.

### Test Coverage

**Summary**: The guard follows the deny-lane pattern, has a real red step
and runs in CI. It checks the version only. Pre-release handling,
mixed copies and the missing-package branch are not pinned by tests.

**Findings**:
- 🟡 major (high): No automated test exercises the defect. Testing
  Strategy. State the gap and look for a hermetic seam.
- 🔵 minor (high): Pre-release handling has no test and goes the wrong way.
  Phase 1, step 1.
- 🔵 minor (medium): The any-copy rule has no self-test. Phase 1, step 2.
- 🔵 minor (low): The guard checks only hickory-resolver. Phase 1, step 1.
- 🔵 minor (medium): The changelog's claim about other clients is only
  checked by timing. Step 6 / Manual Verification.

### Standards

**Summary**: The plan follows the project's conventions closely. The
changelog entry and the verification steps name a command that does not
exist, and the entry records a fix for unreleased features.

**Findings**:
- 🟡 major (high): The CHANGELOG entry and verification steps name a
  nonexistent CLI command. Steps 0 and 6, and Manual Verification.
- 🔵 minor (medium): The Fixed entry describes unreleased features. Step 6.
- 🔵 suggestion (medium): The test names hard-code the floor. Step 1.
- 🔵 suggestion (low): `_release_key` duplicates `_version_key` under a
  different name. Step 1.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-27

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Compatibility**: prefix-trie 0.10.2 adds a new crate
  (array-const-fn-init) the plan does not expect — Resolved
- 🟡 **Standards**: CHANGELOG entry and verification steps name a CLI
  command that does not exist — Resolved
- 🟡 **Test Coverage**: No automated test exercises the defect; the plan
  should say so where it claims coverage — Resolved
- 🔵 **Correctness / Test Coverage**: A pre-release of 0.26.4 is treated as
  the 0.26.4 release — Resolved
- 🔵 **Correctness**: Expected lock diff may be stricter than what cargo
  produces — Resolved
- 🔵 **Test Coverage**: The "any copy below the floor fails" rule has no
  self-test — Resolved
- 🔵 **Test Coverage**: The guard checks only hickory-resolver — Resolved
- 🔵 **Test Coverage**: The changelog's claim about other HTTP clients is
  only checked by timing — Resolved (entry dropped)
- 🔵 **Standards**: Fixed entry describes unreleased features — Resolved
- 🔵 **Compatibility**: An unmatched skip is only a cargo-deny warning —
  Resolved
- 🔵 **Correctness**: The guard floors only hickory-resolver — Resolved
- 🔵 **Standards**: Test names hard-code the release floor — Resolved
- 🔵 **Standards**: `_release_key` re-creates `_version_key` — Resolved
- 🔵 **Compatibility**: Every reqwest client changes DNS behaviour on
  affected networks — Resolved

### New Issues Introduced

- 🔵 **Correctness**: The notices will list array-const-fn-init under MIT
  only, not under both MIT and Apache-2.0. The renderer resolves `OR` to
  the first accepted licence. Addressed after this pass.
- 🔵 **Standards**: Step 1's "minimum to pass" added `_CLI_LOCK` before any
  test needed it. Addressed after this pass: it moved to step 2, and step 1
  became two red-green pairs.
- 🔵 **Test Coverage**: Two self-test names did not describe the behaviour
  they pin. Addressed after this pass: they were renamed to
  `test_every_copy_below_the_floor_is_reported` and
  `test_only_the_resolver_crate_is_read_from_the_lock`.

### Assessment

Every finding from pass 1 is resolved. The plan's guard code was run
against the current lock: the self-tests pass, and the real-lock check
fails naming `['0.26.3']` and 0.26.4. That is the intended red step. The
plan is ready for implementation.
