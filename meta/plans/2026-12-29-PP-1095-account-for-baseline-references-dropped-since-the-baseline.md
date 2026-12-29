---
type: "plan"
id: "2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline"
title: "Account for the Baseline References Dropped Since the Baseline Implementation Plan"
date: "2026-12-29T14:42:54+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1095"
parent: "work-item:PP-1095"
derived_from: ["codebase-research:2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline"]
relates_to: ["plan:2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory"]
tags: ["build-system", "baseline-coverage", "experiment-ledger", "baseline-inventory", "measure"]
revision: "54ffd674590da2638945b204436d9b33792b3ebb"
repository: "accelerator"
last_updated: "2026-12-29T19:18:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Account for the Baseline References Dropped Since the Baseline Implementation Plan

## Overview

`measure:check-coverage` reports 312 baseline references missing over
PP-1022's three runs, and the coverage is `lost`. The 312 break down as
follows (the work item PP-1095 and the codebase research
`2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline`):

- 304 dropped by 16 CI-change commits;
- 7 dropped by 3 ordinary commits;
- 1 misread by the inventory, because the CI log was damaged.

This plan makes the repository account for all 312:

- **A ledger record of ordinary removals and renames.** This is a new
  section of the experiment ledger. The coverage check reads it and judges
  it by the rules for `--removed` and `--renamed`, plus one more: the
  commit must change the reference's test file. A record that no counted
  run reaches yet is "not applied" rather than rejected.
- **A recorded correction of a misread identity** in the inventory's
  recorded choices, applied when the inventory is regenerated.
- **Ledger content:** 3 ordinary records, and 16 retrospective gate change
  entries for the CI-change commits.

The documents this plan names, by type:

- **Work item:** `meta/work/PP-1095-account-for-the-baseline-references-ordinary-commits.md`.
- **Codebase research:** `meta/research/codebase/2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline.md`.
- **Experiment ledger (measurement record):** `meta/measurements/PP-1014-experiment-ledger.md`.
- **Baseline inventory (measurement record):** `meta/measurements/PP-1014-baseline-inventory.json`,
  with its test files under `PP-1014-baseline-inventory/tests/` and its
  index `PP-1014-baseline-inventory.md`.
- **Recorded choices (measurement record):** `meta/measurements/PP-1014-baseline-inventory-choices.json`.
- **Task documentation:** `tasks/README.md`.
- **Pass-back questions (coordinator note, outside the repository):**
  `~/.local/share/accelerator/coordinator/skill-design/pp1095-questions.md`.

## Current State Analysis

- **Ordinary removals and renames can only be passed as arguments.**
  `check_coverage` (`tasks/measure.py:4678-4784`) builds `NamedCommit`s
  from `--removed`/`--renamed` (`_named_commits`, `:4635-4647`).
  `judge_named_commits` (`named_commits.py:133-151`) judges each one by
  four rules, in order (`_why_rejected`, `:92-120`):
  - the checkout holds the commit;
  - the baseline does not contain it;
  - a counted pipeline run contains it;
  - it is no CI change.
- **The ledger's only parsed section is `## Gate changes`**
  (`gate_changes.py:43-45,530-567`). Its entry grammar (`_lines_of`,
  `_EntryReading`, `MalformedEntry`) is private to `gate_changes.py`. An
  entry can name a commit only in its heading, which is kept as
  `GateChange.entry` and printed by `--mapping` as `entry: <heading>`.
- **Any named-commit judgement, even a rejected one, decides its
  reference.** Gate change entries for that reference are then ignored
  (`references.py:225-252`). An accepted judgement outweighs a rejected
  one (PP-1049's plan, D26).
- **The ledger's shape is pinned by a test.**
  `tests/unit/tasks/test_experiment_ledger.py` pins:
  - the template kinds and their fields (`FIELDS_BY_KIND`, 18-87);
  - the record sections, in order (`RECORD_SECTIONS`, 104-112);
  - the kinds the opening paragraph names (166-173).
- **The inventory must regenerate byte for byte** from the saved copies and
  the recorded choices (`baseline_inventory/regeneration.py:179-200`,
  `measure:baseline-inventory --check`). The choices are format 2
  (`choices.py:22,199-212`), and none of their fields corrects an identity.
- **The misread identity came from the CI log itself.** The saved ubuntu
  log of source run 50716900970/1 holds EF BF BD ×3 where `→` should be.
  The cause is invoke's per-chunk decode on the runner
  (`tasks/notices.py:273-275`).

## Desired End State

Over runs 52288254054/1, 52295065038/3 and 52339719958/1, with no
`--removed` or `--renamed`, `mise run measure:check-coverage` reports
`Coverage: holds`, with `missing references 0` and no refused recorded
entry. `--mapping` accounts for each reference in one of three ways:

- each of the 7 ordinary references shows `named commit: <kind> at <sha>`,
  recorded in its ledger entry;
- each of the 304 others shows `entry: <heading naming its commit>`;
- the frontend reference shows `still runs`, under its true identity.

`mise run` exits 0.

### Key Discoveries:

- Each of the 311 references was collected at the baseline, was not
  collected at `d66ee540`, and disappears at exactly one commit
  (research, Attribution).
- A gate change replacement is accounted for only when it is found in the
  counted runs (`references.py:79-117`). So a retrospective entry names
  each replacement by its id at `d66ee540`, the counted runs' tree.
- The expected lane count subtracts accepted named removals and gate change
  removals and replacements, and adds replacement references that are not
  baseline references (`lane_counts.py:54-82`). A split therefore raises
  the expected count by one.
- `test_measure.py::TestMeasureNamespaceDocs::test_the_coverage_check_is_documented`
  asserts the README's `--removed '<leaf>|<os>|<identity>=<commit>'`
  string. That string stays.
- Test builders to reuse:
  - in `tests/unit/tasks/shared/baseline_coverage/`: `histories.py`
    (`FakeHistory`), `inventories.py`, `records.py`, `saved_sets.py`
    (`ledger_text`, `SavedSet.write_ledger`, real jj and git `History`), and
    `test_gate_changes.py`'s `entry`, `ledger` and `parsed`;
  - `tests/unit/tasks/ledger_templates.py`.

## What We're NOT Doing

- Changing PP-1049's CI-change definition (Q1, option B rejected).
- Moving the coverage baseline. Requirement 3 and its criterion stay as
  the user worded them, and are not exercised.
- Fixing invoke's per-chunk decode in CI. That is the root cause of the
  misread identity, and a follow-up work item is raised for it in Phase 3.
- Holding `--removed`/`--renamed` arguments to the new "changes the test
  file" rule. Only ledger records are held to it.
- Changing the inventory JSON's format version. Its shape does not change.
  The recorded choices and the index change format, to 3 each.
- Changing how `--removed` and `--renamed` arguments are judged among
  themselves. PP-1049's D26 stays.
- Matching a renamed test's new identity for ordinary renames. PP-1049
  leaves this out on purpose.
- Pushing, opening a pull request or releasing.

## Implementation Approach

Every phase is strict red, green, refactor. Each behaviour is written as a
failing test first, then the minimum code to pass it, then refactored with
the tests green. The phases land independently, in order, with `mise run`
green after each.

Phases 1 and 2 build the tooling, with the new ledger section left empty.
Phase 3 corrects the inventory. Phase 4 adds the ledger content, and lands
only once the user has approved its entries.

Domain names follow the ledger's language:

- the **experiment ledger** is the one document the coverage check reads,
  with two accounting sections;
- an **ordinary change record** is one `####` entry of
  `## Ordinary removals and renames`;
- the **origin** of a named commit is the argument or the record it came
  from;
- a **misread identity** is an identity the runner's log damaged, together
  with the identity that actually ran.

No new code carries a comment.

Assumptions (the pass-back answers):

- Q1 option A, which the user decided on 2026-12-29: 16 retrospective gate
  change entries, one per CI-change commit.
- Q2 option A, which the user decided on 2026-12-29: a recorded correction
  of the misread identity in the choices.
- Q3 option A, which the user decided on 2026-12-29: `e94535710672` is
  recorded as ordinary, by PP-1049's per-commit rule.

---

## Phase 1: Share the ledger entry grammar and read the experiment ledger once

### Overview

First, move the entry grammar out of `gate_changes.py` into a module of its
own, under public names, without changing behaviour. Then add:

- a parser for `## Ordinary removals and renames`;
- an `ExperimentLedger`, read once, that holds both sections and owns the
  rules that span them.

Nothing outside the package uses either yet.

### Changes Required:

#### 1. Ledger entry grammar (refactor under green tests)

**File**: `tasks/shared/baseline_coverage/ledger_entries.py` (new).

**Changes**: move the following from `gate_changes.py`, renamed to public
names:

| From (`gate_changes.py`) | To (`ledger_entries.py`) |
|---|---|
| `_FIELD_LINE`, `_ITEM_LINE`, `_ENTRY_HEADING` | `FIELD_LINE`, `ITEM_LINE`, `ENTRY_HEADING` |
| `_TOP_LEVEL_BULLET`, `_NONE` | `TOP_LEVEL_BULLET`, `NONE` |
| `FIELD_MISSING`, `OUTSIDE_THE_FIELDS` | the same names |
| `_ItemLines`, `_FieldLines`, `_EntryLines` | `ItemLines`, `FieldLines`, `EntryLines` |
| `_lines_of`, `_is_unindented` | `entry_lines`, `is_unindented` |
| `_shape_problem` | `shape_problem` |
| `_UnreadableItemError` | `UnreadableItemError` |
| `_InventoryHoldings` and its `reference` lookup | `InventoryHoldings` |
| `_EntryReading` (`require`, `items`, `_item`, `report_outside`) | `EntryReading[H]`, generic in its holdings: readers are `Callable[[str, H, str], T]` |
| `_test_reference` | `test_reference` |
| `MalformedEntry` | `MalformedLedgerEntry`, which gains `section: str` |
| `_gate_changes_section` | `section_body(text, heading, source)` |

`entries_of(section_body)` yields `(heading, body)` pairs.

`InventoryHoldings` keeps `reference` in the shared module. The lane and
check lookups stay in `gate_changes.py`, as a `GateChangeHoldings` that
wraps it. Gate change readers use `EntryReading[GateChangeHoldings]`, and
record readers use `EntryReading[InventoryHoldings]`.

`MalformedLedgerEntry.section` has no default. The two positional
constructors in `test_gate_changes.py` (lines 435 and 525) gain it.

`parse_gate_changes` returns `(GateChangeLedger, malformed)`, and
`GateChangeLedger` loses its `malformed` field. So `ExperimentLedger` is
the only place that holds malformed entries.

Importers are updated: `coverage.py`, `coverages.py`, `test_coverage.py`
and `test_gate_changes.py`. Only their imports change, and there is no
re-export. `test_imports.py` finds modules by glob, so its existing rules
cover the new modules with no edit.

`test_gate_changes.py` stays green. Only its imports, the
`MalformedLedgerEntry` name and section, and the destructuring of
`parse_gate_changes`'s result change. A test pins that a gate change's
malformed entry has `section == "Gate changes"`.

#### 2. Ordinary change records

**Files**:

- `tasks/shared/baseline_coverage/ordinary_change_records.py` (new);
- `tests/unit/tasks/shared/baseline_coverage/test_ordinary_change_records.py`
  (new, written first).

**The section.**

```markdown
## Ordinary removals and renames

#### e94535710672: Guard the gate's tools step against removal and reordering

- **Commit**: e94535710672...
- **Baseline references removed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::...
- **Baseline references renamed**: none
```

**The domain types.**

```python
@dataclass(frozen=True, slots=True)
class OrdinaryChangeRecord:
    entry: str
    commit: CommitSha
    removed: tuple[TestReference, ...]
    renamed: tuple[TestReference, ...]

    def named_commits(self) -> tuple[NamedCommit, ...]: ...


def parse_ordinary_change_records(
    text: str, inventory: BaselineInventory, *, source: Path
) -> tuple[tuple[OrdinaryChangeRecord, ...], tuple[MalformedLedgerEntry, ...]]: ...
```

**`NamedCommit` gains an origin** (`named_commits.py`):

```python
@dataclass(frozen=True, slots=True)
class FromArgument: ...


@dataclass(frozen=True, slots=True)
class FromRecord:
    entry: str


type NamedCommitOrigin = FromArgument | FromRecord


@dataclass(frozen=True, slots=True)
class NamedCommit:
    kind: OrdinaryChange
    reference: TestReference
    commit: CommitSha
    origin: NamedCommitOrigin = field(default=FromArgument(), compare=False)
```

Equality stays on the claim (kind, reference and commit). The default
keeps every existing constructor working.

Parser tests, each red first:

1. A record with a commit and removed and renamed items yields one
   `NamedCommit` per item, of the matching kind, with origin
   `FromRecord(<heading>)`.
2. A section with no entries yields no records and nothing malformed.
3. A missing section refuses with `UnreadableLedgerError`. The message
   names `## Ordinary removals and renames` and says to restore the section
   or name the ledger with `--ledger`.
4. Whole-record problems make the record malformed, and it yields no named
   commit:
   - a missing `Commit` field;
   - a commit that is not a full 40-character lower-case SHA;
   - a heading that does not begin with a prefix of at least 12
     characters of its `Commit`.
5. Item problems make only that item malformed, and the record's other
   items still apply:
   - a reference the inventory does not hold;
   - an item continued onto a second line;
   - a field that is neither `none` nor items.
6. Text after the fields is malformed, with `section ==
   "Ordinary removals and renames"`.
7. A reference named in two records, or twice in one, is malformed on its
   later appearance, whatever its commits. The problem names the earlier
   heading.
8. Reference text uses PP-1051's text form. An identity holding `|`, `=` or
   an escaped newline round-trips.
9. The ledger template's example record parses with no malformed entry
   (via `tests/unit/tasks/ledger_templates.py`, once Phase 2 adds the
   template; until then, a fixture record).

#### 3. The experiment ledger, read once

**Files**:

- `tasks/shared/baseline_coverage/experiment_ledger.py` (new);
- `tests/unit/tasks/shared/baseline_coverage/test_experiment_ledger_reading.py`
  (new, written first).

```python
@dataclass(frozen=True, slots=True)
class ExperimentLedger:
    gate_changes: GateChangeLedger
    ordinary_changes: tuple[OrdinaryChangeRecord, ...]
    malformed: tuple[MalformedLedgerEntry, ...]

    def recorded_commits(self) -> tuple[NamedCommit, ...]: ...


def parse_experiment_ledger(
    text: str, inventory: BaselineInventory, *, source: Path
) -> ExperimentLedger: ...


def read_experiment_ledger(
    path: Path, inventory: BaselineInventory
) -> ExperimentLedger: ...
```

The module's dependencies point one way: `experiment_ledger` imports both
section parsers, and neither section parser imports the other.

Tests, each red first:

1. Both sections are parsed from one read, and `malformed` holds both
   sections' entries.
2. A record is malformed when the reference it names is removed or replaced
   by gate change items covering every one of the reference's baseline
   pipelines. The problem names the gate change entry. The overlapping item
   yields no `NamedCommit`, and `recorded_commits()` omits it. A gate change
   scoped to only some of those pipelines leaves the record well-formed.
3. An unreadable file refuses, naming the path. `read_gate_changes` and its
   reader tests stay until Phase 2 switches the task over. Phase 2 then
   deletes both.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "baseline_coverage"` passes.
- [x] `mise run build-system:check` passes.

#### Manual Verification:

- [x] `jj diff` shows that `test_gate_changes.py` changed only as listed
      above, and that `gate_changes.py` imports `ledger_entries` but not
      the reverse.

#### Deviations, as implemented:

- `GateChangeLedger` keeps its `malformed` field, and `parse_gate_changes`
  still returns the ledger alone, until Phase 2 hands `judge_coverage` the
  experiment ledger (D4). Phase 2 drops the field, and changes every test
  that builds a `GateChangeLedger`.
- The grammar's line patterns and `is_unindented` stay private to
  `ledger_entries.py`, and `test_reference` is `reference_written_as`
  (D3). `EntryReading` gains a public `report`, which the record parser
  uses for its commit and duplicate problems.
- `test_imports.py` gains two tests that pin the one-way dependencies
  between the grammar, the two section parsers and the experiment ledger.
- Parser test 9 (the template's example record) waits for Phase 2's
  template. Test 1's record stands in for it until then.

---

## Phase 2: Apply the ledger's ordinary change records in the coverage check

### Overview

`judge_coverage` takes the experiment ledger and the arguments. It merges
the ledger's recorded commits with the arguments, and collects every
malformed ledger entry. Records are held to one more rule than arguments:
the commit must change the reference's test file. A record whose commit no
counted run contains is "not applied", not rejected.

The changes also cover:

- the report and the JSON document, which show each commit's origin;
- the real ledger, which gets its template, an empty section and a guard
  test;
- `tasks/README.md`, which documents the record.

### Changes Required:

#### 1. The judge's rules, typed

**File**: `tasks/shared/baseline_coverage/named_commits.py`.
**Tests**: `test_named_commit_judgement.py`, written first, against real jj
and git repositories.

```python
@unique
class NamedCommitRule(StrEnum):
    HELD_BY_THE_CHECKOUT = "held by the checkout"
    HELD_BEYOND_THE_COUNTED_RUNS = "held beyond the counted runs"
    AFTER_THE_BASELINE = "after the baseline"
    REACHED_BY_A_COUNTED_RUN = "reached by a counted run"
    NO_CI_CHANGE = "no CI change"
    CHANGES_THE_TEST_FILE = "changes the test file"


@unique
class NamedCommitVerdict(StrEnum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NOT_APPLIED = "not applied"


@dataclass(frozen=True, slots=True)
class BrokenRule:
    rule: NamedCommitRule
    reason: str
```

**The judge.**

- `_NamedCommitJudge.broken_rule(named) -> BrokenRule | None` replaces
  `_why_rejected`. It checks the rules in the existing order.
  `CHANGES_THE_TEST_FILE` is checked only for `FromRecord`, after
  `NO_CI_CHANGE`.
- The test file is the identity's file part: the text before the first
  `::` for pytest, or before the first ` > ` for Vitest. It is resolved to a
  repository path by the leaf's test root: `cli/visualiser/frontend/` for
  `test:unit:frontend`, and the repository root otherwise. That mapping
  lives beside the rule as a named table, and a leaf missing from it is the
  repository root. The resolved path must equal a path in the commit's
  first-parent diff.
- A single function, `verdict_of(broken: BrokenRule | None, origin)`, maps
  the rule and the origin to a verdict:

| Broken rule | `FromArgument` | `FromRecord` |
|---|---|---|
| none | accepted | accepted |
| held beyond the counted runs (the checkout lacks the commit but holds every counted run's head) | rejected | not applied |
| held by the checkout (the checkout lacks the commit and some counted run's head) | rejected | rejected |
| after the baseline | rejected | rejected |
| reached by a counted run (both branches) | rejected, as today | not applied |
| no CI change | rejected | rejected |
| changes the test file | n/a | rejected |

**`NamedCommitJudgement`.** It becomes `(named, verdict, broken:
BrokenRule | None)`, and `reason` is derived from `broken`.

**Wording.**

- A not-applied judgement words its reason without a remedy: "no counted
  run contains the recorded commit yet".
- A rejected one keeps today's remedy text.
- The verb stays "rejected", so "refusal" keeps its README meaning of a
  refused invocation.

Tests, each red first:

1. A record at an ordinary commit that changes the reference's test file,
   in a counted run, is accepted.
2. A record at an ordinary commit that does not change the reference's test
   file is rejected under `CHANGES_THE_TEST_FILE`, naming the file.
3. A record at a CI change is rejected, naming the CI paths.
4. A record the baseline contains is rejected.
5. A record the checkout lacks is not applied when every counted head is
   held, and rejected otherwise.
6. A record that no counted run contains is not applied. This is
   parametrised over both branches: no run in the set reaches it, and only
   runs that do not count reach it.
7. An argument in each of those situations is rejected, as today. The
   argument is not held to `CHANGES_THE_TEST_FILE`.
8. The file part, parametrised over:
   - a pytest identity;
   - a Vitest identity resolved through the frontend root;
   - a same-named file in another directory, which does not match;
   - an identity whose parametrisation holds `::` or ` > `.
9. A commit that moves the test file satisfies the rule in both jj and git.
   If jj's name-only diff omits the source path, `changed_paths` lists both
   sides of a move, which is tested first in the history adapters.

#### 2. Merging arguments with the ledger's records

**File**: `tasks/shared/baseline_coverage/coverage.py`.
**Tests**: `test_coverage.py`, written first.

`judge_coverage(inventory, ledger: ExperimentLedger, arguments:
Sequence[NamedCommit], records, unread, history)` does the following:

- it sets `Coverage.malformed` to `ledger.malformed`;
- it merges with `named_commits_of(arguments, ledger.recorded_commits())`,
  which lives in `named_commits.py` and takes two `Sequence[NamedCommit]`,
  so no import cycle arises:
  - an argument equal to a record (the same claim) is kept and the record
    dropped, so it counts once and keeps the argument's stricter verdict;
  - an argument naming a recorded reference with a different commit or kind
    refuses with `UnreadableNamedCommitError`, naming the record's heading
    (read from its `FromRecord` origin);
  - arguments that conflict only with each other keep D26's rule.

**References and lane counts.**

- `references.py`: `_named_by_reference` ignores `NOT_APPLIED`.
- `lane_counts.py`: only `ACCEPTED` removals are subtracted.

Tests, each red first:

1. A recorded removal that is accepted accounts as `removed by a named
   commit`, and its lane's expected count falls by one.
2. A recorded rename that is accepted leaves the expected count.
3. A recorded removal that is not applied accounts as `still runs`, and
   leaves the lane's expected count at its baseline value.
4. A recorded removal that is rejected leaves the reference missing, and
   leaves the expected count at its baseline value.
5. A recorded ubuntu removal accounts for the ubuntu reference only. The
   macOS reference stays missing, and only the ubuntu lane's expected count
   falls.
6. A CI change that removes a baseline reference, with no gate change entry
   and no record, leaves it missing.
7. A malformed ledger entry from either section fails `holds`.
8. An argument equal to a record appears once in the named commits, with
   origin `FromArgument`. When no counted run reaches its commit, it is
   rejected.
9. `named_commits_of` (in `test_named_commits.py`):
   - a different commit refuses, naming the heading;
   - a different kind refuses, naming the heading;
   - two conflicting arguments with no record keep D26's rule.

#### 3. Wiring the task

**Files**: `tasks/measure.py` (`check_coverage`) and `mise.toml`.

**Changes**:

- `check_coverage` calls `read_experiment_ledger` in place of
  `read_gate_changes`, and passes the ledger and the arguments to
  `judge_coverage`. The task only reads and prints.
- `read_gate_changes` and its reader tests are deleted, since nothing else
  calls it.
- The help for `--removed`, `--renamed` and `--ledger`, and the
  `measure:check-coverage` description in `mise.toml` (line 541), say that
  the ledger's ordinary change records also apply.

**Tests**: `test_check_coverage_task.py`, written first, over `saved_sets.py`.

- `ledger_text` gains the section, and `SavedSet.write_ledger` takes
  records.
- A recorded removal at `History.removing` accounts for its reference with
  no argument.
- A malformed record exits 1, and the report lists it under "Malformed
  ledger entries".
- An argument that conflicts with a record exits 1, naming the record.

#### 4. Report and document

**Files**: `coverage_report.py` and `coverage_document.py`.
**Tests**: `test_coverage_report.py`, `test_coverage_document.py`, the
fixtures `coverages.py`, `report-every-finding.txt` and
`report-every-accounting-with-mapping.txt`. All written or updated first.

**Text report.**

- Each "Named commits" line reads `<kind> <reference> at <commit>:
  <verdict>[, <reason>] (argument | recorded in <heading>)`.
- `--mapping` adds `recorded in: <heading>` under `named commit:`.
- The heading "Malformed gate-change entries" becomes "Malformed ledger
  entries", and each line names its section.

**JSON document** (`schema_version` 2):

- `NamedCommitEntry` replaces `accepted` with `verdict` and adds `origin`:
  `{"kind": "argument"}` or `{"kind": "record", "entry": "<heading>"}`.
- `MalformedGateChange` becomes `MalformedLedgerEntry`, with `section`.
- `parse_coverage_document` reads version 2 only.

**Existing tests that change meaning:**

- `test_a_removal_at_a_commit_not_held_is_missing_as_not_held` keeps
  `rejected, …`.
- `test_json_prints_the_versioned_document` and the document tests assert
  `schema_version == 2`.
- `test_another_schema_version_is_refused` refuses both 1 and 3.

#### 5. The experiment ledger and its tests

**Files**: `meta/measurements/PP-1014-experiment-ledger.md` and
`tests/unit/tasks/test_experiment_ledger.py` (tests first).

**The test file.**

- `FIELDS_BY_KIND` gains `"Ordinary removal or rename": ["Commit",
  "Baseline references removed", "Baseline references renamed"]` after
  `"Gate change"`.
- `RECORD_SECTIONS` gains `"Ordinary removals and renames"` after
  `"Gate changes"`.
- The opening-paragraph tuple gains `"ordinary removal or rename"`.
- The new template's example items parse as reference text.
- A record-shape test checks every record of the section against the
  template, and runs over the template's example while the section is
  empty.
- **The real-ledger guard.** `parse_experiment_ledger` over the committed
  ledger and the committed inventory has no malformed entry. This test runs
  offline and from now on guards every edit to either file.

**The ledger.**

- A `### Ordinary removal or rename` template, after `### Gate change`.
- An empty `## Ordinary removals and renames` section, after
  `## Gate changes`.
- The opening paragraph's conventions say that:
  - the item rules ("one sub-bullet each on a single line, … or `none`")
    apply to both kinds;
  - a record names an ordinary commit, in its `Commit` field and as the
    prefix of its heading, together with the references it removed or
    renamed;
  - a Gate change entry recorded after its commit merged is headed `<leaf>
    at <12-character commit>: <commit subject>`, carries one dated note
    above its fields, and scopes its items to every pipeline the reference
    ran in.

#### 6. Documentation

**Files**: `tasks/README.md` (`##### Coverage against the baseline
inventory`, 1811-1913) and
`tests/unit/tasks/test_measure.py::TestMeasureNamespaceDocs::test_the_coverage_check_is_documented`
(the test first).

**The pinned strings.**

- New pins: `## Ordinary removals and renames`, `not applied` and
  "`schema_version` 2".
- These must survive the rewrite: `--removed
  '<leaf>|<os>|<identity>=<commit>'`, "A removal also lowers its lane's
  expected count; a rename does not", and "nothing checks that the new name
  runs".

**The prose.**

- The "It reads four things" sentence names both of the ledger's sections.
- The **Ordinary removals and renames.** paragraph does the following:
  - it points at the ledger's "Ordinary removal or rename" template for the
    item syntax, as the Gate changes paragraph does;
  - it says that records are per OS and apply with no argument;
  - it says that a record is judged by the four rules plus "changes the
    test file";
  - it says that a record no counted run reaches, or one the checkout lacks
    while holding every counted head, is not applied;
  - it explains that an argument equal to a record counts once, as the
    argument, and that an argument conflicting with a record is refused;
  - it says that a reference whose every baseline pipeline a gate change
    entry accounts for cannot also be recorded;
  - it says that a gate change's author records, in the same change, any
    ordinary drop the check lists, and records CI-change drops as gate
    change entries.
- **The report.** names the verdicts, the origin, "Malformed ledger
  entries" and `schema_version` 2. The exit sentence adds two points: an
  argument that conflicts with a record is refused, and a not-applied
  record alone leaves the exit status at 0.
- Every invocation is written as `mise run measure:check-coverage -- --run
  …`.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "baseline_coverage or experiment_ledger or measure"` passes.
- [x] `mise run build-system:check` passes.
- [x] `mise run measure:check-coverage -- --run 52288254054/1 --run
      52295065038/3 --run 52339719958/1` still reports `missing references
      312` and no malformed entry.
- [x] `mise run` exits 0.

#### Manual Verification:

- [x] The README paragraph reads correctly against the ledger template.

#### Deviations, as implemented:

- The ledger's opening conventions do not yet say that a Gate change entry
  recorded after its commit merged carries a dated note. That widens a
  convention the user accepted, and it rests on Q1, which the user has not
  answered. It lands with Phase 4's entries, or not at all if the user
  declines the note.
- A record whose commit the checkout lacks is always not applied, never
  rejected: a counted run's head is always held, so the "held by the
  checkout" branch is reached only when the standings and the judge read
  different histories (D14). The work item's criterion that such a record
  "is refused with its reason" therefore holds only for arguments.
- A reference's test file is found by its leaf's layout (D13), so a record
  for a Rust or Playwright leaf is always rejected under "changes the test
  file".
- jj's `changed_paths` now names both sides of a move (D11); jj's
  name-only diff omitted the source.
- The document's malformed entry is `MalformedEntry` (D19), and the
  report's "Gate-change ledger:" line keeps its name.

---

## Phase 3: Record the misread identity in the inventory's recorded choices

### Overview

Add a recorded choice for an identity the runner's log damaged. The
generator applies it to the source run's records before any view is
derived. The choices format goes from 2 to 3, and the index format from 2
to 3. The inventory JSON stays at format 2. The committed inventory is
regenerated, and its diff is bounded.

### Changes Required:

#### 1. The misread identity choice

**File**: `tasks/shared/baseline_inventory/choices.py`.
**Tests**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py` and
`recorded_choices.py`, written first.

```python
class MisreadIdentity(RecordModel):
    run: AttemptId
    lane: LaneKey
    as_read: str
    as_ran: str
    cause: str
```

`RecordedChoices` gains `misread_identities: tuple[MisreadIdentity, ...]`,
and `CHOICES_FORMAT_VERSION` becomes 3 (`Literal[3]`).

The validators refuse each of the following, naming the remedy, and each
has its own test:

- a misread identity whose run is in no list (added to `_named_runs`);
- an `as_read` with no U+FFFD;
- an `as_ran` that differs from `as_read` outside its U+FFFD runs;
- an `as_ran` that does not replace each U+FFFD run with exactly one
  character whose UTF-8 encoding is no longer than the run;
- an `as_ran` that is empty where a run stood;
- two corrections of one `as_read` in one run and lane;
- a format-2 choices file, refused as another format version.

#### 2. Applying the correction at the run-record boundary

**Files**:

- `tasks/shared/baseline_inventory/copied_runs.py`;
- a new `tasks/shared/baseline_inventory/misread_identities.py`
  (`records_as_they_ran(records, misread_identities)`).

**Changes**: `CopiedRuns.read` applies `records_as_they_ran` to `records`
once, before `the_set` is taken and before `derive_runs` is called
(`copied_runs.py:98-100`). So every consumer sees the corrected records:

- `DerivedRuns` and `lane_sources`;
- `baseline_tests`, `baseline_lanes`, `one_os_identities` and
  `identities_in_some_legs`;
- `runner_labels.py` and `window.py`;
- `_NamedRuns.of`, `pipeline_lanes` and `lane_counts_by_run`.

`assembly.py` changes only to hand the misread identities to the index.

`index_document.py` renders an "Identities misread on the runner" table
(run, lane, as read, as ran, cause).

**Tests**, written first, at the `copied_runs` and `derived_runs` boundary:

- A run whose ubuntu lane reports the damaged identity, while macOS reports
  the true one, yields one baseline test with the true identity on both
  OSes. It leaves no one-OS row for either spelling.
- A correction whose `as_read` the run's lane does not report is refused,
  naming the run and the lane.
- A correction whose `as_ran` the lane already reports is refused.
- An `index_document` test covers the new table, and the table's
  nothing-to-list paragraph.
- **The index format.**
  - `INDEX_FORMAT_VERSION` becomes 3, and the pinned tuple in
    `test_baseline_inventory_task.py:533` becomes `(2, 3)`.
  - Version 3's probe digest is added to
    `tests/unit/tasks/fixtures/baseline-inventory/format-digests.toml`, and
    version 2's digest is kept unedited.
- **The regeneration fixture**, refreshed by the documented procedure:
  - update `inventory_fixture.py` to give a damaged identity and its
    correction;
  - run `uv run python -m tests.unit.tasks.shared.baseline_inventory.inventory_fixture`;
  - then regenerate `expected/` with `measure:baseline-inventory` over the
    fixture's copies and choices.

#### 3. Documentation and the committed records

**Tests**:
`test_measure.py::TestMeasureNamespaceDocs::test_the_baseline_inventory_choices_format_is_documented`
is changed first, to pin "`format_version` 3" and `misread_identities`.

**Files**:

- `tasks/README.md`:
  - the recorded choices paragraph (about 1615-1628) says `format_version`
    3, names `misread_identities`, and explains why the field exists;
  - the index description (about 1769) lists the misread identities;
  - the index format version is given as 3.
- `meta/measurements/PP-1014-baseline-inventory-choices.json`: gains
  `format_version: 3` and one misread identity for run 50716900970/1, lane
  `test:unit:frontend|ubuntu`. Its cause reads "invoke decoded the task's
  output in 1000-byte chunks on the runner, so `→` split across two chunks
  was read as three U+FFFD".
- **The committed inventory**, regenerated in this order:
  1. Before any change, confirm `mise run measure:baseline-inventory --
     --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check`
     exits 0.
  2. After the change, regenerate with the same `--copies` and no
     `--check`.
  3. Confirm that `jj --config snapshot.max-new-file-size=32MiB diff
     --stat meta/measurements/` touches only these: the choices file; the
     inventory JSON (its `test:unit:frontend` digest); the frontend test
     file; and the index `.md`. Stop if anything else changed.
  4. Commit with `jj --config snapshot.max-new-file-size=32MiB`, as must
     every jj command that snapshots the regenerated files.

#### 4. The follow-up work item

Raise a work item with `/accelerator:create-work-item`: stop invoke's
per-chunk decode from damaging task output in CI. It relates to PP-1095,
and is not implemented here.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "baseline_inventory or choices or measure"` passes.
- [x] `mise run measure:baseline-inventory -- --copies ~/.local/share/accelerator/pp-1014-baseline/copies --check` exits 0.
- [x] `! grep -q $'\uFFFD' 'meta/measurements/PP-1014-baseline-inventory/tests/test%3Aunit%3Afrontend.json'` exits 0.
- [x] `mise run measure:check-coverage -- --run 52288254054/1 --run
      52295065038/3 --run 52339719958/1` reports `missing references 311`,
      and the frontend reference is not among them.
- [x] `mise run` exits 0.

#### Manual Verification:

- [x] The frontend test file holds one entry for the identity, on both
      OSes. The index lists the correction with its cause.

#### Deviations, as implemented:

- The follow-up work item for invoke's per-chunk decode is not raised
  here: on the user's decision of 2026-12-29 another agent handles the root
  cause as a separate item.
- A correction is refused when the leg that misread the identity also
  reports the identity it stands for, not when any leg of the lane does
  (D23).
- The index lists the misread identities in the Runs section, after the
  contract bugs (D25), and the index format probe now includes one, so
  version 3's digest covers the table's rendering.
- A misread identity whose `as_ran` still holds U+FFFD is refused too
  (D21).
- The README states the index format version, which it did not before, and
  its docs test pins it.
- `format-1-references.toml`'s `[real]` pin is pinned again, as its failure
  message says to for an inventory recorded again: the count stays 45555,
  and the digest changes with the one corrected reference.

**If the user chooses Q2 option B instead**, replace this phase with a
coverage-side rule, tested first in `observations.py` and `references.py`.
An inventory identity holding U+FFFD is sighted by a run identity that
equals it outside its U+FFFD runs, each run standing for exactly one
character no longer in UTF-8 than the run. The inventory is left alone,
and the work item's AC7 is reworded with the user's approval.

---

## Phase 4: Record the dropped references in the ledger

### Overview

Write the 3 ordinary change records and the 16 retrospective gate change
entries. Then confirm that the coverage check holds over the three runs,
and record the verification. This phase lands only after the user has
approved the entries (Q1, Q3 and Requirement 5).

### Changes Required:

#### 1. Deriving each commit's references

Start from the research appendix's dropped references per commit. For each
commit, collect pytest ids at the commit, at its first parent and at
`d66ee540`, in a scratch jj workspace, as the research did. Then classify
each dropped id:

- **Replaced or renamed:** the commit renamed or split the id, and at least
  one successor is collected at `d66ee540`. The replacements, or for a
  record the rename, are the surviving successors only, followed through
  later renames to their id at `d66ee540`.
- **Removed:** no successor survives to `d66ee540`.

Every reference is written once per OS.

#### 2. Ordinary change records

**File**: `meta/measurements/PP-1014-experiment-ledger.md`,
`## Ordinary removals and renames`.

Three records:

- `e94535710672` (4 references, per Q3's default);
- `f62118f57738` (2);
- `fbbaf691b962` (1).

Each record is headed `#### <12-character commit>: <commit subject>`, with
its full SHA in `Commit`. Its references are listed as removed or renamed,
by the derivation above.

#### 3. Retrospective gate change entries

**File**: the same ledger, `## Gate changes`, after PR #358's entry.

There are 16 entries, one per CI-change commit in the research table, each
headed `#### <leaf> at <12-character commit>: <commit subject>`.

Directly under the heading, above the first field, each entry carries this
dated note: "Recorded on <date> (UTC), after the merge, on the user's
decision in PP-1095 to account for the baseline references this CI change
removed or renamed with a gate change entry, rather than narrow the
CI-change definition".

Its fields:

- **Gate**: the unit tests the commit changed, e.g. "`test:unit:tasks`'s
  tests of the CI experiment harness, both OSes, on pull requests and
  `main`".
- **Replaced by**: "the renamed tests listed below", or "none".
- **Baseline references removed** and **Baseline references replaced**,
  from the derivation. Each item is scoped `everywhere`.
- **Lanes removed from a pipeline**, **Baseline checks removed** and
  **Baseline checks moved**: `none`.

#### 4. The PP-1014 experiment ledger's iteration notes

Add one dated bullet to `release-guard-canary-ubuntu`'s notes, after
"Post-merge, `measure:check-coverage`". It records:

- the re-run result;
- that the 312 are accounted for by these records, these entries and the
  inventory correction;
- a correction of the earlier claim that all 312 were ordinary;
- the verification's summary for each entry: its commit, whether it
  touches a CI path, and the expected and listed reference counts.

### Success Criteria:

#### Automated Verification:

- [x] `mise run test:unit:tasks --filter "experiment_ledger"` passes,
      including the real-ledger guard and the record-shape test over the
      three records.
- [x] `mise run measure:check-coverage -- --run 52288254054/1 --run
      52295065038/3 --run 52339719958/1` exits 0 and prints `Coverage:
      holds`. Its named commits list 7 accepted, each recorded in its
      record.
- [x] The same with `--mapping` shows no `missing` reference. Each of the
      304 lists an `entry:` heading that names its commit, and each of the
      7 lists `recorded in:`.
- [x] `mise run` exits 0.

#### Manual Verification:

- [x] The scratch-workspace check confirms each entry and record. Its
      summary is recorded in the iteration note.
  - The commit's first-parent diff touches a CI path for each entry, and
    none for each record.
  - The listed references equal the baseline references collected at the
    first parent but not at the commit.
  - Every replacement and every renamed reference's successor is
    collected at `d66ee540`.
- [x] No reference appears in two entries, or in both a record and an
      entry.
- [x] The user has approved the 16 entries and Q3. The dated notes give
      that decision.

#### Deviations, as implemented:

- The entries and records were generated from pytest collections in a
  scratch jj workspace: at each of the 19 commits, at its first parent and
  at `d66ee540`, over every test file the commit touches and every file a
  missing reference names. A dropped test's successor was read from the
  commit's diff (D26). Of the 304 references the 16 entries account for,
  62 are removed and 242 replaced; `20ff4f86fc5d`'s 76 split tests are
  each replaced by their `[per speed class]` and `[pooled]` ids.
- Every one of the 7 ordinary references is a rename, so the 3 records
  list no removal.
- The retrospective entries' convention is widened in the ledger's
  opening paragraph, which also gives their heading and scope (D27).
- The user's approval of the entries' content is given in the pull
  request, so that item stays open here; the dated notes give the
  decisions of Q1 and Q3.

---

## Testing Strategy

### Unit Tests:

- **The shared grammar:** the refactor, with the section named on
  malformed entries.
- **The record parser:**
  - whole-record and item problems;
  - heading and commit agreement;
  - duplicates;
  - reference text forms;
  - the template's example.
- **The experiment ledger:** one read, the scoped overlap with gate
  changes, and file refusals.
- **The verdict:** every rule and origin, against real jj and git
  histories.
- **Accounting and lane counts:** accepted, rejected and not-applied
  records; per-OS isolation; merging with arguments.
- **The report, the mapping and the JSON document** (schema 2), with the
  renamed malformed entries.
- **The ledger:** its structure, the template examples, the record shape,
  and the real-ledger guard.
- **The misread identity:** its validators, its application at the
  run-record boundary, the index table and format 3, and the regeneration
  fixture.
- **The README pins** for both README sections.

### Integration Tests:

- `test_check_coverage_task.py` covers the task end to end, over saved sets
  and real jj and git histories.
- `measure:baseline-inventory --check` runs against the committed
  inventory with the sealed copies.

### Manual Testing Steps:

1. After Phase 2, the coverage check over the three runs is unchanged at
   312.
2. After Phase 3, it reports 311.
3. After Phase 4, it holds, and `--mapping` names every commit.

## Performance Considerations

The ledger is read once, as it is today. Judging the records adds history
queries for three commits, including one first-parent diff each. That cost
is negligible.

## Migration Notes

- **Coverage documents.** They move to `schema_version` 2. No committed
  document depends on version 1, since only fixtures are parsed.
- **Recorded choices.** They move to format 3. The index moves to format 3,
  with version 2's digest kept. The inventory JSON stays at format 2.
- **Older ledgers.** A ledger without the new section is refused with a
  remedy, as a ledger without `## Gate changes` is.

## References

- Work item: `meta/work/PP-1095-account-for-the-baseline-references-ordinary-commits.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline.md`
- Plan review: `meta/reviews/plans/2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline-review-1.md`
- Plan PP-1049: `meta/plans/2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory.md`
  (D6, D8, D19-D21, D26, D28).
- Work item PP-1051: `meta/work/PP-1051-build-the-baseline-inventory-model-and-generator.md`
  (the regeneration and format rules).
- Experiment ledger: `meta/measurements/PP-1014-experiment-ledger.md`.
- Similar implementation: `tasks/shared/baseline_coverage/gate_changes.py:401-567`.

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

- 2026-12-29 (UTC): the user decided Q1, option A. PP-1049's CI-change
  definition stays. Each of the 16 CI-change commits gets a retrospective
  gate change entry carrying a dated note of the user's decision, and the 7
  ordinary references go in the new record section. The ledger's
  convention widens so that a gate change entry recorded after its commit
  merged may carry the dated note, as one amended after its merge may. The
  entries land in Phase 4, and the user approves them in the pull request.
- 2026-12-29 (UTC): the user decided Q2, option A. A recorded correction in
  the inventory's choices names the damaged identity, the identity it
  stands for and the reason, and the generator applies it. The choices
  format is bumped, and the inventory format only if its output shape
  changes. Every file the generator writes is regenerated and committed,
  and `measure:baseline-inventory --check` stays exact. The root cause,
  invoke's per-chunk decode, is a separate item, not fixed here.
- 2026-12-29 (UTC): the user decided Q3, option A. `e94535710672`'s 4
  references are recorded as ordinary, in a record of their own, by
  PP-1049's per-commit rule, though its pull request #322 also holds the
  CI change `5129bdca62b4`.
- 2026-12-29 (UTC): the user decided the criterion's wording (decision 15,
  option A). The work item's criterion is reworded so that a ledger record
  whose commit the checkout lacks is reported "not applied" with its
  reason, and a `--removed` or `--renamed` argument naming such a commit
  is refused with its reason, as D14 implements.
- 2026-12-29 (UTC): the user decided the baseline-move criterion, option
  A. The work item's "If the baseline moves…" criterion is marked not
  applicable, its text unchanged: the baseline did not move. The
  references were recorded instead, by the user's decision 6 (option A of
  Q1). The condition did not arise.
- 2026-12-29 (UTC): the coordinator decided, within the intent of D21 and
  the user's Q2 decision, that the misread check's UTF-8 width comparison
  was inverted, as the first review of PR #370 found. Each U+FFFD stands
  for at least one damaged byte, so the character in place of a span must
  be at least as long in UTF-8 as the span: `→` split after its second
  byte, as 2 U+FFFD, is accepted, and one byte in place of 3 U+FFFD is
  refused. D29 supersedes D21.
- 2026-12-29 (UTC): the user approved the 16 retrospective gate change
  entries as they are (option A), including the D26 judgement calls:
  `1a9b6e5a68dc`'s queued in-flight case and `8b0b6d6ddd99`'s 4
  re-parametrised cases recorded as removed.
- 2026-12-29 (UTC): the user decided the first review's D13 finding,
  option A. PR #370 merges as it is, with D13's limit kept: a leaf other
  than `test:unit:frontend` is read as pytest, so a record for a Rust or
  Playwright test is always refused. A separate follow-up item fixes it:
  the rule learns the nextest and Playwright identity layouts and refuses
  an unknown layout with an "unknown test layout" reason.

### D1: One entry grammar, shared by every ledger section

- **Decided in**: plan
- **Status**: active
- **Alternatives**: copy the gate change grammar into the record parser
- **Why**: both sections follow the same field and item rules, so a fix to
  one must reach the other.
- **Cost**: `gate_changes.py` now reads its entries through a generic
  `EntryReading[H]`, a little less direct than before.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/ledger_entries.py` — `class EntryReading[H]:`
  - `tasks/shared/baseline_coverage/gate_changes.py` — `class GateChangeHoldings:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_a_malformed_field_is_named_and_the_others_still_parse`

### D2: A malformed ledger entry names its section first

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: add `section` as the last field, as a plain append
- **Why**: a malformed entry reads from the outside in: section, entry,
  field, problem.
- **Cost**: every positional constructor of the entry changed.
- **Enforced at**: `tasks/shared/baseline_coverage/ledger_entries.py` — `class MalformedLedgerEntry:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_a_missing_fields_problem_is_that_it_is_missing`

### D3: The grammar's line patterns stay private to the shared module

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: publish `FIELD_LINE`, `ITEM_LINE`, `ENTRY_HEADING`,
  `TOP_LEVEL_BULLET`, `NONE` and `is_unindented`, as the plan's table names
  them
- **Why**: only `entry_lines`, `shape_problem` and `entries_of` use them, so
  no other module needs them. The reference reader is named
  `reference_written_as` rather than `test_reference`, so a test module that
  imports it is not collected as a test.
- **Cost**: none beyond departing from the plan's table.
- **Enforced at**: `tasks/shared/baseline_coverage/ledger_entries.py` — `def reference_written_as(text: str) -> TestReference:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_gate_changes.py::test_every_malformed_item_is_quoted`

### D4: The gate change ledger keeps its malformed entries until the coverage judge takes the experiment ledger

- **Decided in**: implementation
- **Status**: superseded by D17
- **Alternatives**: drop `GateChangeLedger.malformed` now, as the plan's
  Phase 1 says, and give `judge_coverage` and `read_gate_changes` a
  separate malformed argument for one phase
- **Why**: `judge_coverage` still reads `ledger.malformed` from the gate
  change ledger until Phase 2 hands it the experiment ledger, and the real
  ledger has no ordinary records section to read until then. Dropping the
  field now would change every test that builds a `GateChangeLedger` twice,
  once now and once in Phase 2.
- **Cost**: for one phase, `ExperimentLedger.malformed` repeats the gate
  change ledger's malformed entries. Phase 2 removes the field.
- **Enforced at**: `tasks/shared/baseline_coverage/gate_changes.py` — `    malformed: tuple[MalformedLedgerEntry, ...]`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage.py::test_a_malformed_entry_and_a_run_not_read_are_carried_and_lose_coverage`

### D5: A named commit's origin does not take part in its equality

- **Decided in**: plan
- **Status**: active
- **Alternatives**: compare the origin too, and match claims by a separate
  key
- **Why**: an argument and a record that make the same claim are the same
  claim, and every existing constructor keeps working through the
  argument default.
- **Cost**: two named commits can be equal while saying different things
  about where they came from.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `origin: NamedCommitOrigin = field(default=FromArgument(), compare=False)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commits.py::test_named_commits_making_the_same_claim_are_equal_whatever_their_origin`

### D6: A record whose commit cannot be trusted names no commit at all

- **Decided in**: plan
- **Status**: active
- **Alternatives**: apply the record's well-formed items whatever its
  commit, as an item problem does
- **Why**: every item of a record claims the same commit, so a missing,
  short or mismatched commit leaves none of its claims worth judging.
- **Cost**: one mistyped commit hides all of a record's references until it
  is fixed, though the record is listed as malformed.
- **Enforced at**: `tasks/shared/baseline_coverage/ordinary_change_records.py` — `        if commit is None:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_ordinary_change_records.py::test_a_record_whose_commit_cannot_be_trusted_names_no_commit`

### D7: A record's heading begins with at least 12 characters of its commit

- **Decided in**: plan
- **Status**: active
- **Alternatives**: take the commit from the heading alone; leave the
  heading free
- **Why**: a reader scanning the headings sees each commit, and a heading
  that names another commit is caught rather than trusted.
- **Cost**: a heading cannot open with words before the commit.
- **Enforced at**: `tasks/shared/baseline_coverage/ordinary_change_records.py` — `if len(prefix) < _SHORTEST_HEADING_PREFIX or not commit.startswith(prefix):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_ordinary_change_records.py::test_a_heading_beginning_with_fewer_than_twelve_characters_is_malformed`

### D8: A reference recorded again is malformed where it repeats

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse the whole ledger; keep the later recording
- **Why**: the first recording is the one a reader meets first, and the
  rest of the section still applies.
- **Cost**: which recording counts depends on the section's order.
- **Enforced at**: `tasks/shared/baseline_coverage/ordinary_change_records.py` — `is already recorded in {earlier!r}; "`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_ordinary_change_records.py::test_a_reference_recorded_in_two_records_is_malformed_where_it_repeats`

### D9: The experiment ledger, not either section, rules on a reference recorded in both

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the record parser read the gate changes; leave the
  overlap to the coverage judge
- **Why**: the rule spans both sections, so it belongs to the one reading
  that holds them, and neither section parser needs to know of the other.
- **Cost**: a reference recorded in both is caught only when the whole
  ledger is read.
- **Enforced at**: `tasks/shared/baseline_coverage/experiment_ledger.py` — `class ExperimentLedger:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_imports.py::test_a_ledger_section_reads_through_the_shared_grammar_alone`

### D10: A record clashes with a gate change only where the gate change covers every pipeline the reference ran in

- **Decided in**: plan
- **Status**: active
- **Alternatives**: any gate change item naming the reference makes the
  record malformed
- **Why**: a gate change scoped to some pipelines leaves the reference to
  be judged by runs, or by a record, in the others.
- **Cost**: a reference can be named both by a scoped gate change and by a
  record, and a reader must check the scope to see why that is allowed.
- **Enforced at**: `tasks/shared/baseline_coverage/experiment_ledger.py` — `if not items or not ran_in <= covered:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_experiment_ledger_reading.py::test_a_gate_change_in_only_some_of_a_references_pipelines_leaves_it`

### D11: jj names both sides of a move, as git does

- **Decided in**: plan
- **Status**: active
- **Alternatives**: parse `jj diff --summary`'s brace form for renames;
  accept that jj omits a move's source path
- **Why**: jj's `--name-only` detects the rename and names only the
  target, so a move would hide the source from the CI-change rule and the
  "changes the test file" rule in jj but not in git. A diff template names
  each entry's source and target without parsing.
- **Cost**: every jj `changed_paths` call lists a path twice before it is
  deduplicated.
- **Enforced at**: `tasks/shared/build_measurement/history.py` — `'source.path() ++ "\\n" ++ target.path() ++ "\\n"',`
- **Pinned by**: `tests/unit/tasks/shared/build_measurement/test_history.py::test_a_committed_move_names_both_the_source_and_the_target`

### D12: A recorded commit must change the reference's test file; an argument need not

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hold arguments to the rule too; hold neither
- **Why**: a record stays in the repository and applies to every later
  check, so a mistyped commit must not quietly account for a test it never
  touched. An argument is passed by hand for one check, and PP-1049's
  rules for it stay as they are.
- **Cost**: a record whose commit removed the test by changing another
  file, such as a shared fixture, is rejected and must be passed as an
  argument instead.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `if isinstance(named.origin, FromRecord) and test_file not in changed:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_record_at_a_commit_not_changing_its_test_file_is_rejected`

### D13: A reference's test file is read by its leaf's layout, pytest at the repository root unless the leaf is listed

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: choose the separator by which of `::` and ` > ` comes
  first in the identity; list a layout for every leaf
- **Why**: an identity's parametrisation or title can hold either
  separator, so only the leaf says which runner named it. Only
  `test:unit:frontend` runs Vitest under a root of its own; every other
  leaf with a file part is pytest at the root.
- **Cost**: a record for a leaf whose identities name no file, such as the
  Rust and Playwright leaves, is always rejected under "changes the test
  file", so those removals are passed as arguments.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `def test_file_of(reference: TestReference) -> str:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_the_test_file_is_the_identitys_file_part_under_its_leafs_root`

### D14: A record no counted run reaches yet is not applied, rather than rejected

- **Decided in**: plan
- **Status**: active
- **Alternatives**: reject it, as an argument is; skip it silently
- **Why**: a record is committed once and outlives the runs it was first
  checked against, so a check over older runs, or from a checkout that has
  not fetched the record's commit, meets it before any counted run does.
  Rejecting it there would lose coverage for a record that is right.
- **Cost**: the counted runs' heads are always held by the checkout, so a
  record whose commit the checkout lacks is never rejected for it, only
  not applied; the work item's criterion that such a record "is refused
  with its reason" holds only for arguments.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `and broken.rule in _BROKEN_UNTIL_A_COUNTED_RUN_REACHES_IT`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_record_the_checkout_does_not_hold_is_not_applied`

### D15: A test reads the committed ledger against the committed inventory

- **Decided in**: plan
- **Status**: active
- **Alternatives**: rely on `measure:check-coverage` runs to catch a
  malformed entry
- **Why**: the coverage check needs saved runs and a checkout's history,
  so it is run by hand; an offline test catches a malformed entry, or an
  inventory change that strands one, in every lane run.
- **Cost**: an edit to either file can fail an unrelated change's unit
  tests until the ledger is put right.
- **Enforced at**: `tests/unit/tasks/test_experiment_ledger.py` — `def test_the_committed_ledger_reads_with_no_malformed_entry():`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_the_committed_ledger_reads_with_no_malformed_entry`

### D16: An argument making a recorded claim counts once, as the argument; one contradicting a record is refused

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the record win; judge both and keep the accepted
  one, as two arguments are
- **Why**: an operator who passes the claim a record already makes has
  asked for the argument's stricter judgement, and an operator who passes
  another commit or kind for a recorded reference has found the record
  wrong, which the ledger should be corrected for rather than outvoted.
- **Cost**: an argument cannot override a wrong record for one run; the
  record must be fixed first.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` — `def named_commits_of(`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commits.py::test_an_argument_conflicting_with_a_record_is_refused_naming_it`

### D17: Only the experiment ledger holds malformed entries

- **Decided in**: plan
- **Status**: active
- **Supersedes**: D4
- **Alternatives**: keep `GateChangeLedger.malformed` beside the
  experiment ledger's
- **Why**: the coverage judge now takes the experiment ledger, which
  gathers both sections' malformed entries and its own overlap findings,
  so a second copy on the gate change ledger could only drift from it.
- **Cost**: `parse_gate_changes` returns a pair, which its tests
  destructure.
- **Enforced at**: `tasks/shared/baseline_coverage/gate_changes.py` — `) -> tuple[GateChangeLedger, tuple[MalformedLedgerEntry, ...]]:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage.py::test_a_malformed_record_loses_coverage`

### D18: The coverage document moves to schema 2, naming each commit's verdict and origin

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `accepted` and add `not_applied` beside it, as
  schema 1; read both versions
- **Why**: a third verdict does not fit a flag, and a reader of the
  document needs to know which record a commit came from to correct it.
  No committed document depends on schema 1.
- **Cost**: a saved schema-1 document no longer parses.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage_document.py` — `schema_version: Literal[2] = 2`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py::test_another_schema_version_is_refused`

### D19: The document's malformed entry is `MalformedEntry`, not `MalformedLedgerEntry`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: name it `MalformedLedgerEntry`, as the plan says
- **Why**: the parsed entry already has that name in `ledger_entries.py`,
  and the document module imports it to convert from, so the two would
  collide in one module.
- **Cost**: none beyond departing from the plan's name.
- **Enforced at**: `tasks/shared/baseline_coverage/coverage_document.py` — `class MalformedEntry(RecordModel):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_coverage_document.py::test_each_section_holds_the_text_reports_items`

### D20: A misread identity is corrected by a recorded choice, not by editing the inventory

- **Decided in**: plan (the user's decision of 2026-12-29, Q2 option A)
- **Status**: active
- **Alternatives**:
  - match a damaged inventory identity in the coverage check (Q2 B)
  - account for it in the ledger as a misread entry (Q2 C)
- **Why**: the saved copies are sealed and the inventory must regenerate
  from them byte for byte, so only a recorded choice can put the name
  right, and every later consumer of the inventory then reads the identity
  that ran.
- **Cost**: the recorded choices move to format 3, and a correction is one
  more fact the operator must record by hand.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` — `class MisreadIdentity(RecordModel):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAMisreadIdentity::test_it_is_read_with_the_identity_that_ran`

### D21: A correction may change only the damaged spans, each to one character no longer in UTF-8 than its span

- **Decided in**: plan
- **Status**: superseded by D29
- **Alternatives**: accept any `as_ran` the operator records
- **Why**: each U+FFFD stands for at least one byte the decoder could not
  read, so a correction that changes more than the damage, or puts back a
  character too wide for its span, names a test the log never showed. An
  `as_ran` still holding U+FFFD is refused too, since it names no test that
  ran.
- **Cost**: damage the decoder collapsed below a character's width cannot
  be corrected this way.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` — `def differs_only_where_the_log_was_damaged(self) -> Self:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAMisreadIdentity::test_a_character_longer_in_utf_8_than_its_span_is_refused`

### D22: The correction is applied to the run records before anything is derived from them

- **Decided in**: plan
- **Status**: active
- **Alternatives**: correct the inventory's tests after assembly
- **Why**: the lanes, the one-OS identities, the leg differences and the
  lane counts are all derived from the records, so a correction at that
  one boundary reaches every view, and none can show the damaged name.
- **Cost**: `CopiedRuns.records` no longer equals what the saved copy
  reads as for a corrected run.
- **Enforced at**: `tasks/shared/baseline_inventory/copied_runs.py` — `records = records_as_they_ran(records, choices.misread_identities)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_copied_runs.py::test_the_runs_are_derived_from_the_records_as_they_ran`

### D23: A correction is refused when the leg that misread the identity also reports the identity it stands for

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: refuse it when any leg of the lane reports that
  identity, as the plan words it
- **Why**: another leg of the same lane, such as an arm leg, may report the
  identity intact, and the correction is then what makes the legs agree.
  Only a leg holding both spellings would lose a test to the correction.
- **Cost**: none beyond departing from the plan's wording.
- **Enforced at**: `tasks/shared/baseline_inventory/misread_identities.py` — `if misread.as_ran in names:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_copied_runs.py::test_a_misread_identity_whose_leg_reports_what_ran_is_refused`

### D24: The index moves to format 3, and the inventory JSON stays at format 2

- **Decided in**: plan
- **Status**: active
- **Alternatives**: bump the inventory format too
- **Why**: the correction changes what the inventory holds, not its shape,
  so the inventory's schema digest is unchanged; the index gains a table,
  which changes how it renders.
- **Cost**: none; version 2's index digest is kept.
- **Enforced at**: `tasks/shared/baseline_inventory/index_document.py` — `INDEX_FORMAT_VERSION: Final = 3`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_baseline_inventory_task.py::TestTheFormatDigests::test_the_format_versions_are_pinned`

### D25: The index lists the misread identities among the recorded choices, after the contract bugs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: list them in the Lanes section, beside the identities
  found on one OS
- **Why**: a misread identity is a fact the operator recorded, as a
  contract bug is, and the Runs section lists the recorded choices.
- **Cost**: a reader of the one-OS table finds the correction in another
  section.
- **Enforced at**: `tasks/shared/baseline_inventory/index_document.py` — `    _misread_identities(document, choices)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::TestTheIndexLayout::test_the_runs_section_lists_the_recorded_choices_in_order`

### D26: A dropped test's successor is the test its commit rewrote it into, followed to `d66ee540`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - count any test at `d66ee540` with a similar name as a successor
  - record every dropped reference as removed
  - map a rewritten test to every test its commit added to the file
- **Why**: a successor is the same test under a new name or new
  parameter ids, which only the commit's diff shows: a test whose def or
  parameter the diff rewrites in place, its body kept or adapted, has a
  successor, followed through later in-place rewrites to its id at
  `d66ee540`; a test the diff deletes, or whose cases it replaces with new
  data, has none and is removed.
- **Cost**: the reading is a judgement per test, made once and recorded
  in the entries; a test whose function survives with wholly new cases,
  such as `8b0b6d6ddd99`'s 4, counts as removed.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_limits_clear_at_utc_midnight[runs] by`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_the_committed_ledger_reads_with_no_malformed_entry`

### D27: A gate change entry recorded after its commit merged carries a dated note, names its commit in its heading and scopes its items everywhere

- **Decided in**: plan (the user's decision of 2026-12-29, Q1 option A)
- **Status**: active
- **Alternatives**:
  - narrow the CI-change definition (Q1 B)
  - one entry per pull request (Q1 C)
  - record the entries with no note, leaving the decision to the plan
- **Why**: the CI-change definition stays, so each CI change that dropped
  a baseline reference needs its own gate change entry, and a reader of
  an entry written after the merge must see when and on whose decision it
  was written, as for an entry amended after its merge.
- **Cost**: 16 entries for build-tooling commits that changed no gate,
  and a widened convention.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `request merged, or recorded after its commit merged, carries one dated`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_the_committed_ledger_reads_with_no_malformed_entry`

### D28: An ordinary commit inside a CI-change pull request is recorded as ordinary

- **Decided in**: plan (the user's decision of 2026-12-29, Q3 option A)
- **Status**: active
- **Alternatives**:
  - list its references in its pull request's CI-change entry (Q3 B)
  - flag a record whose commit shares a pull request with a CI change (Q3 C)
- **Why**: PP-1049 judges commit by commit, and an entry may list only the
  references its own commit dropped.
- **Cost**: `e94535710672`'s removals of the gate guard's tests are
  judged as ordinary renames, though their pull request #322 changed a
  gate.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` — `#### e94535710672: Guard the gate's tools step against removal and reordering`
- **Pinned by**: `tests/unit/tasks/test_experiment_ledger.py::test_the_committed_ledger_reads_with_no_malformed_entry`

### D29: A correction puts in place of each damaged span one character at least as long in UTF-8 as the span

- **Decided in**: the coordinator's decision of 2026-12-29, after the first review of PR #370
- **Status**: active
- **Alternatives**: D21's "no longer in UTF-8 than its span"
- **Why**: each U+FFFD stands for at least one byte the decoder could not
  read, so a span of N U+FFFD stands for a character of at least N bytes:
  `→` split after its second byte reads as 2 U+FFFD, and one byte cannot
  read as 3.
- **Cost**: a span shorter than its character's width is accepted, as a
  split character leaves one.
- **Enforced at**: `tasks/shared/baseline_inventory/choices.py` — `if width < len(span):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py::TestAMisreadIdentity::test_a_character_shorter_in_utf_8_than_its_span_is_refused`
