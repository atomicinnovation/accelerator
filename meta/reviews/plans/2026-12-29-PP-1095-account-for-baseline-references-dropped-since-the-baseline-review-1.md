---
type: "plan-review"
id: "2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline-review-1"
title: "Plan Review: Account for the Baseline References Dropped Since the Baseline Implementation Plan"
date: "2026-12-29T14:50:01+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
target: "plan:2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "compatibility", "documentation", "safety", "standards"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-29T14:58:03+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Account for the Baseline References Dropped Since the Baseline Implementation Plan

**Verdict:** REVISE

The plan extends the coverage check along its existing seams. It shares the
entry grammar, feeds records through the same judge, and adds an
origin-aware verdict that fails safe. The phasing keeps each change
mergeable. But it leaves several joints unspecified:

- how the records' malformed entries reach `Coverage`;
- how the judge tells which rule failed;
- how `NamedCommit` equality survives an origin.

It also misses three of the project's rules:

- the index format version bump;
- the `--copies` root on `--check`;
- jj's snapshot size option.

It has two correctness gaps:

- where the misread-identity correction is applied;
- what happens to a successor that does not survive to `d66ee540`.

Safety asks for the record to prove that its commit touched the
reference's test file.

### Cross-Cutting Themes

- **Coverage assembly in the shell** (architecture, code-quality,
  correctness). The records' malformed entries and the merge have no route
  into `judge_coverage`. The ledger should be one aggregate, read once.
- **Gate-change-specific names for ledger-wide concepts** (architecture,
  code-quality, compatibility, standards): `MalformedGateChange` and
  "Malformed gate-change entries".
- **The index format changes** (compatibility, documentation, standards).
  A new table needs `INDEX_FORMAT_VERSION` 3, a new digest, and the README
  pins.
- **Where the correction applies** (architecture, correctness). It belongs
  at the run-record boundary, before tests are grouped by identity.
- **The shared grammar's move list** (architecture, code-quality,
  correctness, standards). Some of the dependencies the plan moves are
  missing from the list, and the private names are exported across
  modules.

### Tradeoff Analysis

- **Safety against compatibility with PP-1049.** A fifth rule (the commit
  must change the reference's file) applies to records only. Arguments
  keep PP-1049's four rules.

### Findings

#### Major

- 🟡 **Architecture / Code Quality / Correctness**: The records' malformed
  entries and the merge are wired in the task, not in `judge_coverage`.
  *Phase 2 §3*
- 🟡 **Architecture / Code Quality**: The ledger is two parsers, one of
  which depends on the other. *Phase 1 §2*
- 🟡 **Code Quality**: The verdict table needs a typed rule, but the judge
  returns only a reason string. *Phase 2 §2*
- 🟡 **Code Quality**: An origin field changes `NamedCommit` equality, which
  the dedupe relies on. *Phase 1 §2, Phase 2 §1*
- 🟡 **Safety**: A record is accepted without checking that its commit
  touched the reference. *Phase 2 §2*
- 🟡 **Safety**: An ordinary sibling commit in a CI-change pull request
  (#322, `e9453571`) records its removals as ordinary. *Phase 4 §2*
- 🟡 **Documentation**: `format_version` 3 breaks the pinned README test
  `test_measure.py`. *Phase 3 §3*
- 🟡 **Documentation / Compatibility / Standards**: The new index table needs
  `INDEX_FORMAT_VERSION` 3 and a new digest. *Phase 3 §2*
- 🟡 **Test Coverage**: No test shows that a not-applied record leaves the
  lane count alone. *Phase 2 §2*
- 🟡 **Test Coverage**: The per-OS accounting is tested only where it
  cannot fail. *Phase 1 §2*
- 🟡 **Test Coverage**: No committed guard checks that the real ledger
  parses against the real inventory. *Phase 4*
- 🟡 **Standards**: `--check` leaves out `--copies`. *Phase 3 criteria*
- 🟡 **Standards**: Malformed records would surface under gate change
  names. *Phase 2 §4*
- 🟡 **Standards**: The regenerated inventory's commit needs jj's
  `snapshot.max-new-file-size=32MiB`. *Phase 3 §3*
- 🟡 **Correctness**: The correction must be applied before tests are
  grouped by identity. *Phase 3 §2*
- 🟡 **Correctness**: There is no rule for a successor that does not
  survive to `d66ee540`. *Phase 4 §1*

#### Minor

- 🔵 The `named_commits_of` import cycle; the private names in the shared
  grammar; the move list leaving out the holdings, the item error and the
  constants (architecture, code-quality, standards, correctness).
- 🔵 A not-applied record carries a refusal's remedy text; "refused"
  overloads the README's "refusal" (code-quality, standards).
- 🔵 The misread-identity validator still allows a rename, and does not
  refuse an existing `as_ran` (safety, correctness).
- 🔵 The regeneration diff is not bounded (safety).
- 🔵 The Phase 4 verification is not recorded (safety).
- 🔵 Missing tests (test-coverage):
  - the dedupe's surviving origin;
  - both not-applied branches;
  - the file reader and the template example;
  - test 4 split;
  - the validator's edges;
  - the existing assertions on "rejected" and schema 1.
- 🔵 Documentation gaps (documentation):
  - pins for the new README prose;
  - the README's refusal and exit sentence;
  - the item conventions widened to the new kind;
  - the dated note citing an option label from outside the repository;
  - `mise.toml`'s description.
- 🔵 Ledger and command gaps (standards):
  - `--` in the check-coverage commands;
  - the retrospective heading form against the template;
  - the fixture refresh procedure;
  - a `test_imports.py` question already decided;
  - the `ledger_section` name clash and the module name.
- 🔵 Correctness gaps (correctness):
  - scope `everywhere` on gate change items;
  - the dated note above the fields;
  - a record the checkout lacks;
  - an identical argument relaxing its verdict;
  - the overlap rule ignoring pipeline scope;
  - the heading commit against the `Commit` field.

### Strengths

- ✅ The shared grammar is a pure refactor under green tests, done first.
- ✅ The origin and the verdict keep the four rules in one judge, and "not
  applied" fails safe.
- ✅ A record overlapping a gate change entry is malformed, which closes the
  shadowing hazard.
- ✅ The correction is a recorded choice, and the sealed copies are never
  edited.
- ✅ The phases are ordered so that the tooling lands empty before the
  data, and the data waits on the user's approval.
- ✅ The commands are real `mise` leaves, VCS is jj only, and the versions
  are bumped where the shapes change.

### Recommended Changes

1. **Introduce an `ExperimentLedger` read once.** It holds the gate
   changes, the ordinary change records and the malformed ledger entries,
   and owns the cross-section rule. `judge_coverage` takes it and the
   arguments.
2. **Type the judge's failed rule** (`NamedCommitRule`), and map
   (rule, origin) to a verdict in one function. Keep the word "rejected".
3. **Keep `NamedCommit` equality on the claim.** `origin` is
   `field(default=FromArgument(), compare=False)`, and when an argument and
   a record are identical, the argument's stricter verdict wins.
4. **Add the record-only rule** that the commit changes the reference's
   test file. Pass Q3 (`e9453571`) back to the user.
5. **Phase 3:**
   - apply the correction to the run records in `assembly.py`;
   - tighten the validator;
   - bump the index format to 3 with a digest;
   - pin the README;
   - run `--check` with `--copies`;
   - commit with jj's 32 MiB snapshot option;
   - bound the diff;
   - refresh the fixture through `inventory_fixture.py`.
6. **Phase 4:**
   - the successor rule;
   - scope `everywhere`;
   - the note above the fields;
   - the heading convention;
   - a self-contained decision text;
   - the verification recorded;
   - a committed real-ledger guard test, landing in Phase 2.
7. **Add the missing tests and documentation pins** listed in the minor
   findings.

## Per-Lens Results

### Architecture

**Summary**: The plan extends along the existing seams, but the ledger
aggregate and coverage assembly are misplaced, and the correction sits
downstream.

**Findings**: 2 major and 4 minor, as above.

### Code Quality

**Summary**: The domain names are good. The verdict needs a typed rule,
the malformed path needs a design, and equality must stay on the claim.

**Findings**: 3 major, 3 minor and 2 suggestions.

### Test Coverage

**Summary**: The tests are well placed. The gaps are at the joins between
pieces: lane counts for not-applied records, per-OS accounting, and a
real-ledger guard.

**Findings**: 3 major, 5 minor and 1 suggestion.

### Correctness

**Summary**: The core logic holds. The gaps are where the correction is
applied, the successor rule, and the wiring details.

**Findings**: 2 major, 6 minor and 2 suggestions.

### Compatibility

**Summary**: The versioning is right for the coverage document and the
choices, but the index format bump is missed.

**Findings**: 1 major, 1 minor and 2 suggestions.

### Documentation

**Summary**: Documentation is planned thoroughly, but the README pin tests
and the index's description and versioning are missed.

**Findings**: 2 major, 4 minor and 2 suggestions.

### Safety

**Summary**: The plan mostly fails safe. The new persistent allowlist
needs proof that each commit touched its reference, and the sibling
ordinary commit needs the user's eye.

**Findings**: 2 major and 3 minor.

### Standards

**Summary**: The plan mostly follows convention, but misses `--copies`,
the index version, jj's snapshot size, and the gate-change-specific
names.

**Findings**: 4 major, 5 minor and 2 suggestions.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-29T14:58:03+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Architecture / Code Quality / Correctness**: the coverage was
  assembled in the task. Resolved (`ExperimentLedger` and `judge_coverage`).
- 🟡 **Architecture / Code Quality**: two parsers, one depending on the
  other. Resolved.
- 🟡 **Code Quality**: the verdict needed a typed rule. Resolved
  (`NamedCommitRule`, `verdict_of`).
- 🟡 **Code Quality**: an origin changed `NamedCommit` equality. Resolved
  (`compare=False`).
- 🟡 **Safety**: a record was not tied to its file. Resolved
  (`CHANGES_THE_TEST_FILE`).
- 🟡 **Safety**: the sibling ordinary commit in #322. Resolved (passed back
  as Q3, with A as the default).
- 🟡 **Documentation**: the README pin for format 3. Resolved.
- 🟡 **Documentation / Compatibility / Standards**: the index format 3 and
  its digest. Resolved.
- 🟡 **Test Coverage**: three gaps, all resolved:
  - a not-applied record's lane count;
  - per-OS accounting;
  - a real-ledger guard.
- 🟡 **Standards**: three gaps, all resolved:
  - `--copies` on `--check`;
  - the malformed entries' names;
  - jj's 32 MiB snapshot option.
- 🟡 **Correctness**: the correction before grouping. Partially resolved in
  pass 2 (it was placed in `assembly.py`, after `DerivedRuns` is built).
  Resolved by the pass-2 edits: it now applies in `CopiedRuns.read`,
  before `derive_runs`.
- 🟡 **Correctness**: the successor rule. Resolved.

### New Issues Introduced

Pass 2 raised the following, and all were addressed in the pass-2 edits:

- 🟡 **Architecture / Correctness**: the correction must apply in
  `CopiedRuns.read`.
- 🔵 **Architecture**: an overlapping record item yields no named commit.
- 🔵 **Code Quality**: three items:
  - `verdict_of` could not decide one row, so the rule is split into
    `HELD_BEYOND_THE_COUNTED_RUNS`;
  - `EntryReading` is made generic in its holdings, and `test_reference`
    is moved;
  - malformed entries are held only on `ExperimentLedger`.
- 🔵 **Test Coverage**: two items:
  - Vitest and suffix cases for the file rule;
  - the `section` constructors, with `read_gate_changes` kept until Phase
    2 deletes it.
- 🔵 **Correctness**: a moved test file under jj and git.
- 🔵 **Safety**: the file part is anchored to the leaf's test root, not
  matched by suffix.
- 🔵 **Standards**: the U+FFFD criterion becomes `! grep -q`.

### Assessment

One major finding and minor ones remained after pass 2, below the REVISE
threshold, and the pass-2 edits address every one of them. The plan is
ready for implementation once the user answers Q1, Q2 and Q3. Phase 4
lands only after the user approves its entries.
