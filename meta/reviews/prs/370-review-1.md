---
type: "pr-review"
id: "370-review-1"
title: "[PP-1095] Account for the baseline references dropped since the baseline"
date: "2026-12-29T20:10:00+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:370"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "documentation", "compatibility"]
review_number: 1
pr_number: 370
tags: ["build-system", "baseline-coverage"]
last_updated: "2026-12-29T20:10:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #370 - [PP-1095] Account for the baseline references dropped since the baseline

**Verdict:** COMMENT

A well-structured change: the shared ledger grammar, the `ExperimentLedger` aggregate, the explicit accepted / rejected / not applied verdicts and the misread correction applied once at the inventory's read boundary are all sound, the docs moved with the code, and the 16 retrospective entries and 3 records follow the grammar the code enforces with counts that sum to 312. One real logic error stands out: the misread validator's UTF-8 width check is inverted. The rest are a structural gap in the new test-file rule for non-pytest leaves, two README inaccuracies and a few narrow test gaps.

### Cross-Cutting Themes

- **Test-file layout for non-pytest leaves** (flagged by: architecture, correctness, code quality) — `test_file_of` falls back to pytest for every leaf but `test:unit:frontend`, so ledger records for Rust and Playwright leaves are always rejected with a remedy no commit can meet.
- **Gate-change accounting rule written out in a third place** (flagged by: architecture, code quality) — `experiment_ledger.py` re-derives what `references.py` and `lane_counts.py` already compute.
- **The ledger's identity still lives in `gate_changes`** (flagged by: architecture, code quality) — `LEDGER_FILE_NAME` is imported from `gate_changes.py`, and the report header still says `Gate-change ledger:`.

### Strengths

- ✅ `ledger_entries.py` lifts the existing grammar without reimplementing it, and `test_imports.py` pins the layering (sections depend only on the grammar; the grammar knows no section).
- ✅ `NamedCommitVerdict` plus `BrokenRule` make the third state explicit; tests assert the rule broken, not message text; the JSON document's schema version is bumped to match.
- ✅ A not-applied record leaves its reference judged by the runs, so it cannot hide lost coverage; an argument contradicting a record is refused.
- ✅ The misread correction is applied before anything is derived, refuses a lane not reporting the misread identity and a leg already reporting the real one, and leaves the sealed copies untouched.
- ✅ jj's `changed_paths` now names both sides of a move, matching git's `diff-tree`.
- ✅ All three reshaped formats are version-bumped with every committed artefact and fixture regenerated; no out-of-repo consumer exists.
- ✅ `test_the_committed_ledger_reads_with_no_malformed_entry` holds the real 16 entries and 3 records against the real inventory.

### General Findings

- 🔵 **Architecture / Code Quality**: move `LEDGER_FILE_NAME` into `experiment_ledger.py` and relabel the report's `Gate-change ledger:` as `Experiment ledger:`.
- 🔵 **Architecture**: `named_commits_of` reconciles arguments with records inside `judge_coverage`; the input reconciliation could sit in `check_coverage` beside the other input validation.
- 🔵 **Architecture**: `ledger_entries.py` also carries `InventoryHoldings`, tying the "section-agnostic grammar" to the inventory model.
- 🔵 **Compatibility**: the misread is corrected only for the baseline; if invoke's per-chunk decode damages a later ubuntu run the same way, that run's reference shows missing until the separate root-cause item lands.
- 🔵 **Compatibility**: a format-2 choices file is refused with generic pydantic errors rather than a version-aware message.
- 🔵 **Compatibility**: the text report's headings changed (`Malformed ledger entries`, origins); nothing in the repo parses them.
- 🔵 **Documentation**: the PR description says each of the 3 ordinary records carries a dated note (only the gate change entries do) and that an argument naming a commit the checkout lacks is "refused" (it is rejected as a named commit).

### Additional Findings

- 🔵 `tasks/shared/baseline_coverage/named_commits.py:127` — two rules share one reason; `reason` hides the broken rule's text for not-applied records (code quality, correctness)
- 🔵 `tasks/shared/baseline_coverage/named_commits.py:25` — `test_file_of`'s `test_` prefix reads like a pytest test (code quality)
- 🔵 `tasks/shared/baseline_inventory/misread_identities.py:63` — `_record_as_it_ran` nests loops with a flag and a two-meaning `None` (code quality)
- 🔵 `tasks/shared/baseline_inventory/choices.py:198` — `_refuse_another_than_one_character` omits the width check from its name (code quality)
- 🔵 `meta/measurements/PP-1014-experiment-ledger.md:38` — the retrospective heading form is in the opening paragraph but not the Gate change template (documentation)
- 🔵 `meta/measurements/PP-1014-experiment-ledger.md:2020` — "7 named commits" counts references, not the 3 commits (documentation)
- 🔵 `tasks/shared/build_measurement/history.py:53` — the new jj template is untested for a deleted file (test coverage)


## Inline Comments

### `tasks/shared/baseline_inventory/choices.py:209-210` — UTF-8 width check against the U+FFFD span is inverted
**Severity**: major | **Confidence**: high | **Lens**: Correctness

🟡 **Correctness**

Decoding with `errors='replace'` turns each damaged chunk piece into one U+FFFD per maximal invalid subpart, so every U+FFFD stands for at least one byte: a span of N U+FFFD needs a character at least N bytes wide (`len(span) <= width`). The check refuses `width > len(span)`, the reverse. Splitting `→` (`e2 86 92`) after its second byte gives `'\ufffd\ufffd'` (verified: `b[:2].decode('utf-8','replace') + b[2:].decode('utf-8','replace')`), which this refuses; and `"\ufffd\ufffd\ufffd" -> "a"` is accepted though one byte cannot give three U+FFFD. The real ubuntu case passes only because its split gave 3 U+FFFD for 3 bytes, where both readings agree.

**Suggestion**: refuse `len(span) > width`, reword the message, swap the two tests (`a character shorter than its span` refused; a 3-byte character for a 2-U+FFFD span accepted), and correct the README's "a character no longer in UTF-8 than its span".

---

### `tasks/shared/baseline_coverage/named_commits.py:31-42` — Test-file layout falls back to pytest for every leaf but test:unit:frontend
**Severity**: major | **Confidence**: high | **Lens**: Architecture, Correctness

🟡 **Architecture / Correctness**

`test_file_of` knows only `test:unit:frontend`; every other leaf is read as pytest at the root, split on `::`. `test:unit:cli` (`accelerator config_command::core::…`), `test:unit:visualiser` (`src/lib.rs activity_feed::…`) and `test:e2e:visualiser` (`[chromium] › e2e/…`) identities resolve to paths no commit can touch, so a record for them is always rejected under "changes the test file", with a remedy no commit can satisfy. The plan records this as an accepted cost (D13), but the README now tells gate-change authors to record ordinary removals in the ledger.

**Suggestion**: make the layout explicit per leaf, and for a leaf with no known layout either skip the rule or refuse the record with a message pointing to `--removed`/`--renamed`.

---

### `tasks/README.md:1909-1911` — 'Not applied' stated more broadly than the code applies it
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

A record whose commit the checkout lacks is not applied only when the checkout holds every counted run's head (`HELD_BEYOND_THE_COUNTED_RUNS`); otherwise the broken rule is `HELD_BY_THE_CHECKOUT` and the record is rejected. "as when the checkout does not hold it" suggests the harmless outcome always.

**Suggestion**: narrow the clause to the case the code treats as not applied.

---

### `tasks/README.md:1883-1885` — Malformed-record conditions omit a reference recorded twice
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

`ordinary_change_records.py` also lists a reference an earlier record already names as malformed ("is already recorded in …; record each reference once"). The README names only an unparseable record and one a gate change accounts for.

**Suggestion**: add the duplicate-reference case.

---

### `tests/unit/tasks/shared/baseline_coverage/test_coverage.py:420-427` — The CI-change test never exercises CI-change behaviour
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

`test_a_ci_change_with_neither_an_entry_nor_a_record_leaves_it_missing` passes no record, argument or gate change, so the reference is missing whatever the history says; the `tasks/a.py` CI path is never consulted, and the test passes identically with an ordinary path.

**Suggestion**: rename it to what it checks, or give it a record at the CI-changing commit and assert the record is rejected under `NO_CI_CHANGE` and the reference stays missing.

---

### `tasks/shared/baseline_coverage/experiment_ledger.py:44-98` — records_beside_it mutates the malformed list it is handed, and re-derives the gate-change accounting rule
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality, Architecture

🔵 **Code Quality / Architecture**

`records_beside_it(records, malformed)` returns filtered records and also appends to the caller's `malformed` list, which `parse_experiment_ledger` gives no hint of. `entries_accounting_for` re-derives the rule `references._ReferenceJudge.by_runs` (and `lane_counts.expected_count`) apply: gate changes cover a reference in every pipeline it ran in. Two places to keep in step.

**Suggestion**: return the duplicates rather than appending, and put the accounting rule on `GateChangeLedger` for all three callers.

---

### `tasks/shared/baseline_coverage/named_commits.py:109-124` — Duplicate-vs-conflict test leans on origin being compare=False; the isinstance guard never fires
**Severity**: minor | **Confidence**: high | **Lens**: Code Quality

🔵 **Code Quality**

`argument != record` separates a duplicate claim from a conflict only because `NamedCommit.origin` is `field(compare=False)`, which is easy to miss and also changes hashing. `recorded` only ever holds `FromRecord` origins, so the `isinstance` guard is there for the type checker.

**Suggestion**: compare `(kind, commit)` explicitly and have the ledger hand back records already paired with their entry.

---

### `tasks/shared/baseline_coverage/ordinary_change_records.py:126-132` — A ledger without the new section is refused outright
**Severity**: minor | **Confidence**: high | **Lens**: Compatibility

🔵 **Compatibility**

`section_body(text, ORDINARY_CHANGES, source)` raises when the heading is absent, so `--ledger` pointed at any ledger written before this PR is refused, though its meaning (no ordinary records) is unambiguous.

**Suggestion**: either read a missing section as empty, or state in the README that the section is required from this version on.

---

### `tasks/shared/baseline_coverage/experiment_ledger.py:63-71` — Overlap with a gate change is tested only for removed references
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

`records_beside_it` filters both `removed` and `renamed`, but every test puts the gate-change-accounted reference in the record's removed list. Leaving `renamed` unfiltered, or swapping the field names, passes every test.

**Suggestion**: add a case where a gate change accounts for a reference in the record's renamed list.

---

### `tasks/shared/baseline_inventory/misread_identities.py:87-95` — No test applies two corrections to one run, or relies on the leaf filter
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

🔵 **Test Coverage**

`records_as_they_ran` folds corrections into `as_they_ran[misread.run]` so a second builds on the first; reading `records[misread.run]` instead would drop the first silently. The `leg.leaf != misread.lane.leaf` filter is never exercised either.

**Suggestion**: add a test with two corrections in one run, and one where the as-read text also appears in another leaf on the same OS.

---

## Per-Lens Results

### Architecture

**Summary**: Structurally sound: shared entry grammar, an `ExperimentLedger` aggregate with import fitness tests, and the misread corrected once at the inventory's read boundary. Main concern: the per-leaf test-file layout table in `named_commits.py` with a silent pytest default; smaller ones: the gate-change accounting rule re-derived in a third place, `LEDGER_FILE_NAME` still owned by `gate_changes`, argument/record reconciliation inside `judge_coverage`, and `InventoryHoldings` inside the grammar module.

### Code Quality

**Summary**: Clean extraction and explicit verdicts with no comments in production code. Concerns: `records_beside_it` mutating its argument, duplicated accounting logic, equality relying on `compare=False`, the layout table's placement and `test_` prefix, two rules sharing one reason, a nested-loop flag in `_record_as_it_ran`, and ledger-wide names still saying "gate change".

### Test Coverage

**Summary**: Strong: every rule has a focused test pinning the rule broken, the committed ledger is read in a test, and the layering is enforced. Gaps: the CI-change test does not exercise CI-change behaviour, overlap tested only for removed references, no two-corrections-in-one-run or leaf-filter test, no deleted-file test for the new jj template.

### Correctness

**Summary**: The verdict and merge logic is sound and the ledger content matches the rules (counts sum to 312). One real logic error: the UTF-8 width check against the U+FFFD span is inverted (verified: `→` split after its second byte yields 2 U+FFFD, which is refused). Also: records for non-pytest leaves always rejected; the not-applied reason hides the specific cause.

### Documentation

**Summary**: Docs moved with the code and almost every claim checks out. Inaccuracies: the README's not-applied condition is broader than the code's; the malformed list omits a reference recorded twice; the retrospective heading form is missing from the Gate change template; "7 named commits" counts references; two PR-description wordings.

### Compatibility

**Summary**: All three reshaped formats are version-bumped with artefacts regenerated and no outside consumers. Edge cases: a ledger lacking the new section is refused outright, a format-2 choices file gets generic errors, the misread recurrence on later ubuntu runs is uncorrected, and the text report's headings changed.

---
*Review generated by /accelerator:review-pr*
