---
type: "pr-review"
id: "377-review-1"
title: "[PP-1110] Find a recorded test's file by its lane's layout in the coverage check"
date: "2026-12-30T02:26:33+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:377"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation", "usability"]
review_number: 1
pr_number: 377
tags: ["build-system", "tests", "ci-experiment"]
last_updated: "2026-12-30T02:26:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #377 - [PP-1110] Find a recorded test's file by its lane's layout in the coverage check

**Verdict:** COMMENT

The structure is sound: each lane has an explicit layout decision, tree access stays behind the `CommitHistory` port, and every lookup outcome is matched exhaustively. The layouts resolve correctly for the shapes the repository has today. One finding matters for the rule's purpose: for the Rust lanes, a commit made after the test's file was deleted can be accepted. The rest are minor, mostly rejection reasons whose advice does not fit the case that produces them.

### Cross-Cutting Themes

- **Rejection reasons that misdirect** (flagged by: architecture, code quality, documentation, usability): the "cannot locate" remedy points at a past tree nobody can edit, and a crate missing from the parent tree is blamed on a valid identity.
- **What paths alone cannot show** (flagged by: correctness, documentation, usability): a deleted module file and an inline module look the same, as do an inline module and another target's file. Both limits follow from settled decisions, but neither is written down.

### Tradeoff Analysis

- **Strictness vs settled scope**: closing either gap fully means reading sources or a second tree, which the plan ruled out. Recording the limits is cheap; closing the first one needs a decision that touches Q1 and D9.

### Strengths

- ✅ The judge sees only a closed set of answers, and `assert_never` stops a new outcome being accepted unseen.
- ✅ Guard tests hold the layout table equal to `LANE_RUNNERS` in both directions, so a new lane cannot inherit a wrong layout.
- ✅ The crate map comes from the recorded commit's parent, so a commit that deletes a whole crate can still be recorded.
- ✅ `tree_before` and `changed_paths` agree on the first parent, for merges and root commits, in jj and git.
- ✅ The accept and reject paths run over real jj and git repositories and assert the exact reasons.

## Inline Comments

### `tasks/shared/baseline_coverage/test_layouts.py:319-323` — A commit made after the test's file was deleted can be accepted

**Severity**: major | **Confidence**: high | **Lens**: Correctness, Usability

`_deepest_held` takes the deepest file the recorded commit's parent holds. If an earlier commit already deleted the test's module file, the search falls back to an ancestor, and any later commit that changes that ancestor passes.

Reproduced: for `accelerator foo::tests::t`, with a parent tree that holds `cli/launcher/src/lib.rs` but no longer `foo.rs`, the lookup answers `TestFile("cli/launcher/src/lib.rs")`, and a commit changing only `lib.rs` is accepted. When such a commit does not change `lib.rs`, it is rejected with a reason that calls `lib.rs` "the reference's test file", which it never was.

**Impact**: the rule exists to catch a record that names the wrong commit. A pytest record of that later commit would be rejected, so D9's "a nextest record is held as strictly as a pytest one" does not hold here. Both Rust layouts are affected. No ledger record is affected today.

**Suggestion**: this is a consequence of the settled design (Q1 option B, D9), so it needs a decision rather than a quiet fix. Paths alone cannot tell a deleted module file from a module that was always inline. Either record the limit in the Decision Log and `tasks/README.md`, or also look the test up in the baseline commit's tree and reject a record whose parent no longer holds that file. The second option would also refuse a test whose module was moved between the baseline and its removal.

---

### `tasks/shared/baseline_coverage/test_layouts.py:316` — An inline module is taken for another target's file of the same name

**Severity**: minor | **Confidence**: high | **Lens**: Correctness

Restricting the search to the target's own root (Q5, D13) does not separate targets that share a directory: every `tests/*.rs` root sits in `tests/`, and `src/lib.rs` and `src/main.rs` share `src/`.

Reproduced: if `cli/config-adapters/tests/consent.rs` held an inline `mod credentials { ... }`, `config-adapters::consent credentials::t` would resolve to the separate target `tests/credentials.rs`. The correct commit is rejected and a commit changing only `credentials.rs` is accepted. No integration test in `cli/` has such a name clash today.

**Suggestion**: paths alone cannot settle this, and the plan rules out reading sources, so state the limit beside the `path` and `#[path]` exclusions in `tasks/README.md`.

---

### `tasks/shared/baseline_coverage/named_commits.py:197-202` — The 'cannot locate' remedy cannot be followed

**Severity**: minor | **Confidence**: high | **Lens**: Architecture, Code Quality, Documentation, Usability

Every `TestFileNotLocatable` ends "correct the record's commit, or the cli/ workspace it reads". That workspace is in the recorded commit's parent, which is history, so nobody can correct it. For the libtest lanes it is also untrue, since that layout reads no manifest.

**Impact**: an author may edit today's `cli/` manifests, rerun and get the same rejection. The judge also carries Cargo knowledge that D3 keeps out of it. The plan gives this wording, but no Decision Log entry or coordinator decision settles it.

**Suggestion**: end the shared text at "correct the record's commit", or add a remedy that can work, such as teaching the lane's layout where that parent keeps the test. A test pins the present wording for nextest; none pins the libtest reason through the judge.

---

### `tasks/shared/baseline_coverage/test_layouts.py:255-259` — A crate missing from the parent tree is reported as a bad identity

**Severity**: minor | **Confidence**: high | **Lens**: Usability

The ledger parser already refuses any reference the baseline inventory does not hold (`InventoryHoldings.reference`), so a mistyped crate name is listed as malformed and never reaches this case. A real record gets here with a correct identity and a commit made after the crate was renamed or deleted. It is told that its identity "does not fit the nextest layout".

**Impact**: the author looks for a fault in a valid identity, and changing it to the crate's new name makes the entry malformed.

**Suggestion**: this contradicts the premise of Q4 (option A), that only a genuinely wrong crate name reaches this outcome. Requirement 6 fixes the outcome and the words "does not fit the nextest layout", but not the rest of the reason. Extending it with, say, "record the commit that renamed or removed the crate" stays within both.

---

### `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py:460-472` — No test looks up two commits through one TestLayouts

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

Every lookup in this file uses the single commit `LATER`, and `_judge` in `test_named_commit_judgement.py` builds fresh layouts on each call. If `ParentWorkspaces.before` returned the first workspace it cached whatever commit was asked for, no test would fail.

**Impact**: the real check judges the whole ledger with one `TestLayouts`, so that regression would judge every later Rust record against the wrong parent tree.

**Suggestion**: add a test with two commits whose trees hold the test in different files, and assert each commit's own answer.

---

### `tests/unit/tasks/shared/build_measurement/test_history.py:255-257` — The read-only guard does not see `--ignore-working-copy`

**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

`_subcommand` drops every argument that starts with `-`, so `test_the_adapters_only_issue_read_only_commands` admits `file list` and `file show` by name alone. Dropping `--ignore-working-copy` from either new command would fail no test, yet jj would then snapshot the working copy during a check the README calls read-only. The older jj reads have the same blind spot.

**Suggestion**: assert the flag on the jj commands `tree_before` issues. Leave `working_copy_changes` out, since it omits the flag on purpose.

---

### `tasks/shared/baseline_coverage/test_layouts.py:20-21` — The component directories are a second copy of those in paths.py

**Severity**: minor | **Confidence**: medium | **Lens**: Architecture, Code Quality

`tasks/shared/paths.py` already owns these directories as `FRONTEND` and `SERVER`, and nothing ties the copies together. If a component moves, `paths.py` must change, while these literals can go stale unnoticed and refuse correct records made after the move. The two also differ on the trailing slash. D14 settles that the server's directory is a constant; this is only about where its value comes from.

**Suggestion**: derive both, for example `SERVER.relative_to(REPO_ROOT).as_posix()`, as `build_measurement/locations.py` does.

---

### `tasks/shared/baseline_coverage/test_layouts.py:310-315` — Root-file precedence is carried only by tuple order

**Severity**: suggestion | **Confidence**: high | **Lens**: Code Quality

`_roots_to_search` depends on each `roots` tuple running from least to most particular, and the only sign of that is `reversed` here, well away from the tuples. Reordering a tuple looks harmless but changes the file a record is held to, although the existing tests would catch it.

**Suggestion**: put the order in the name, for example `roots_most_particular_first`, and iterate forwards. `_files_along` and `_deepest_held` use the same order when no root is held, so change them together.

---

### `tasks/README.md:1933-1938` — The nextest bullet leaves out parts of the search

**Severity**: suggestion | **Confidence**: high | **Lens**: Documentation

Three things the code does are missing here: `tests/<name>/main.rs` is preferred to `tests/<name>.rs`; when the tree holds none of the root files, the modules of all of them are searched; and a test reached only by an unfollowed `path` or `#[path]` is looked for in the default layout, so its record may be rejected naming a file that never held it.

**Suggestion**: add a short clause for each.

---

### `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py:486-489` — The guard for a new lane does not say what to do

**Severity**: suggestion | **Confidence**: high | **Lens**: Usability

A developer who adds a lane meets `assert ['test:unit:new'] == []`. The lane is named, but not the file to edit or the choice to make. The sibling guard in `tests/unit/tasks/shared/ci_timing/test_lanes.py` carries a message.

**Suggestion**: add one, for example "lanes with no test layout decision: ...; give each a layout, or NoKnownLayout, in tasks/shared/baseline_coverage/test_layouts.py".

---

## Findings Not Posted

- **Two outcome types for each failure** (code quality, `test_layouts.py:61`): dropped. A layout does not know its lane, so the pair keeps lane knowledge in `TestLayouts`; the merge is a preference.
- **Move the Cargo search to its own module** (architecture and code quality, `test_layouts.py:130`): dropped. The file is 379 lines, and both lenses offered this as a later step that need not block the PR.
- **"Give the lane a test layout" is impractical for the TAP lanes** (usability, `named_commits.py:186`): dropped. It contradicts Q3 and D4, which settle that remedy and its cost.
- **The changed-file reason can name a file that never held the test** (usability, `named_commits.py:203`): merged into the finding on commits made after the file was deleted.

## Per-Lens Results

### Architecture

**Summary**: Dependency direction respects the package's import-boundary tests, and only `wiring.py` imports the history adapters. No critical or major concerns.

**Comments**:

- minor: the judge's 'cannot locate' case hard-codes a nextest remedy (`named_commits.py:197`)
- minor: component directories copied from `paths.py` (`test_layouts.py:20`)
- suggestion: Cargo resolution shares a module with the lane table (`test_layouts.py:130`), not posted

### Code Quality

**Summary**: Parsing is separated from tree lookup, and identities are parsed into domain types before any tree is read.

**Comments**:

- minor: the 'cannot locate' remedy (`named_commits.py:197`)
- minor: root precedence carried by tuple order (`test_layouts.py:310`), posted as a suggestion because tests pin the order
- suggestion: two outcome types for each failure (`test_layouts.py:61`), not posted
- suggestion: the Cargo search fills half the module (`test_layouts.py:130`), not posted
- suggestion: directory constants repeat `paths.py` (`test_layouts.py:20`)

### Test Coverage

**Summary**: Each criterion about the rule's behaviour has a test. Two mutations survive, found by reading rather than by a mutation tool.

**Comments**:

- minor: no test uses two commits through one `TestLayouts` (`test_test_layouts.py:460`)
- minor: the read-only guard ignores `--ignore-working-copy` (`test_history.py:255`)

### Correctness

**Summary**: The lookup is sound for every layout, manifest and history shape in the repository today, and unknown, unfit and unlocatable tests are rejected.

**Comments**:

- minor: an inline module taken for another target's file (`test_layouts.py:319`)
- major: a commit made after the test's file was deleted can be accepted (`test_layouts.py:319`), found while checking the usability lens's finding on the same fallback, and reproduced

### Documentation

**Summary**: The README section matches the code, and the task's help text and the experiment ledger's instructions are not made stale.

**Comments**:

- minor: the 'cannot locate' remedy (`named_commits.py:198`)
- suggestion: the nextest bullet omits part of the root-file rule (`tasks/README.md:1933`)
- suggestion: the consequence of an unfollowed path is not stated (`tasks/README.md:1937`), merged with the previous one

### Usability

**Summary**: The reasons name the lane and layout and are much clearer than before, but some misdirect in cases a developer can reach.

**Comments**:

- major: the 'cannot locate' remedy (`named_commits.py:197`), posted as minor because the verdict itself is right
- major: a missing crate blamed on the identity (`test_layouts.py:255`), posted as minor for the same reason
- minor: a reason can name a file that never held the test (`named_commits.py:203`), merged
- minor: the unknown-layout remedy (`named_commits.py:186`), not posted
- minor: the new-lane guard has no message (`test_test_layouts.py:486`), posted as a suggestion
