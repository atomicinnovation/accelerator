---
type: "plan"
id: "2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline"
title: "Account for the Baseline References Dropped Since the Baseline Implementation Plan"
date: "2026-12-29T14:42:54+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1095"
parent: "work-item:PP-1095"
derived_from: ["codebase-research:2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline"]
relates_to: ["plan:2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory"]
tags: ["build-system", "baseline-coverage", "experiment-ledger", "baseline-inventory", "measure"]
revision: "54ffd674590da2638945b204436d9b33792b3ebb"
repository: "accelerator"
last_updated: "2026-12-29T14:42:54+00:00"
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
  it exactly as it judges `--removed` and `--renamed`.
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
- Changing the inventory's format version. Its JSON shape does not change.
  Only the recorded choices change format.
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
only once the user has approved the retrospective gate change entries.

Domain names follow the ledger's language:

- an **ordinary change record** is one `####` entry of
  `## Ordinary removals and renames`;
- the **origin** of a named commit is the argument or the record it came
  from;
- a **misread identity** is an identity the runner's log damaged, together
  with the identity that actually ran.

No new code carries a comment.

Assumptions (the pass-back defaults, pending the user):

- Q1 option A: 16 retrospective gate change entries, one per CI-change
  commit, each with a dated note giving the user's decision.
- Q2 option A: a recorded correction of the misread identity in the
  choices. If the user picks Q2 option B instead, Phase 3 is replaced as
  described at its end, and Phases 1, 2 and 4 are unchanged.

---

## Phase 1: Share the ledger entry grammar and read ordinary change records

### Overview

Move the entry grammar out of `gate_changes.py` into a module of its own,
without changing behaviour. Then add a parser for
`## Ordinary removals and renames` that yields ordinary change records and
malformed entries. Nothing calls the parser yet.

### Changes Required:

#### 1. Ledger entry grammar (refactor under green tests)

**File**: `tasks/shared/baseline_coverage/ledger_entries.py` (new).

**Changes**: move these out of `gate_changes.py` unchanged:

- `_FIELD_LINE`, `_ITEM_LINE`, `_ENTRY_HEADING`;
- `_ItemLines`, `_FieldLines`, `_EntryLines`, `_lines_of`;
- `_shape_problem`;
- the item-reading half of `_EntryReading`;
- `MalformedEntry`.

The section slicing becomes `ledger_section(text, heading, source)`,
returning the section body or raising `UnreadableLedgerError` with the
existing message shape. `entries_of(section)` yields `(heading, body)`
pairs.

`gate_changes.py` imports these. `MalformedEntry` stays importable from
`gate_changes` through a re-export only if a caller outside the package
imports it from there; otherwise its callers' imports are updated.

The existing `test_gate_changes.py` stays green, unchanged, and is the
safety net. Add `tests/unit/tasks/shared/baseline_coverage/test_imports.py`
entries if that test lists the package's modules.

#### 2. Ordinary change records

**File**: `tasks/shared/baseline_coverage/ordinary_changes.py` (new).
**Tests**: `tests/unit/tasks/shared/baseline_coverage/test_ordinary_change_records.py`
(new), written first.

**The section.**

```markdown
## Ordinary removals and renames

#### e94535710672: guard the gate's tools step against removal and reordering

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


@dataclass(frozen=True, slots=True)
class OrdinaryChangeRecords:
    records: tuple[OrdinaryChangeRecord, ...]
    malformed: tuple[MalformedEntry, ...]

    def named_commits(self) -> tuple[NamedCommit, ...]: ...


def parse_ordinary_change_records(
    text: str,
    inventory: BaselineInventory,
    gate_changes: GateChangeLedger,
    *,
    source: Path,
) -> OrdinaryChangeRecords: ...
```

**`NamedCommit` gains an origin** (`named_commits.py`). The origin is
`FromArgument` (`--removed` or `--renamed`) or `FromRecord(entry)`.
`named_commit()` gives `FromArgument`, and
`OrdinaryChangeRecord.named_commits()` gives `FromRecord(self.entry)`.

Tests, each red first:

1. A record with a commit and removed and renamed items yields one
   `NamedCommit` per item, of the matching kind, with origin
   `FromRecord(<heading>)`.
2. A section with no entries yields no records and nothing malformed.
3. A missing section refuses with `UnreadableLedgerError`. The message
   names `## Ordinary removals and renames` and says to restore the section
   or name the ledger with `--ledger`.
4. Each of the following is a `MalformedEntry`, and the record's other
   items still apply. The problems name the remedy, as the gate change
   problems do.
   - a missing `Commit` field;
   - a commit that is not a full 40-character lower-case SHA;
   - a reference the inventory does not hold;
   - an item continued onto a second line;
   - text after the fields;
   - a field that is neither `none` nor items.
5. A reference named in two records, or twice in one, is malformed on its
   later appearance, whether the commits are the same or differ. The
   problem names the earlier heading.
6. A reference that a gate change entry removes or replaces is malformed in
   the record. The problem names the gate change entry, since a gate change
   already accounts for it.
7. A record for one OS's reference yields no `NamedCommit` for the other
   OS's reference.
8. Reference text uses PP-1051's text form. An identity holding `|`, `=` or
   an escaped newline round-trips.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "baseline_coverage"` passes.
- [ ] `mise run build-system:check` passes.

#### Manual Verification:

- [ ] `gate_changes.py` holds only gate-change-specific parsing, and
      `jj diff` review shows no behaviour change in
      `test_gate_changes.py`.

---

## Phase 2: Apply the ledger's ordinary change records in the coverage check

### Overview

`check_coverage` reads the records and merges them with the arguments. A
record's commit that no counted run contains is "not applied", not refused.
The report and the JSON document show each named commit's origin. The real
ledger gets its template and an empty section, and `tasks/README.md`
documents the record.

### Changes Required:

#### 1. Merging arguments with records

**File**: `tasks/shared/baseline_coverage/named_commits.py`.
**Tests**: `test_named_commits.py` and `test_coverage.py`, written first.

Add `named_commits_of(arguments, records)`:

- An argument identical to a record (same kind, reference and commit) is
  dropped, so it counts once.
- An argument naming a recorded reference with a different commit or kind
  refuses with `UnreadableNamedCommitError`. The message names the
  record's heading and says to remove the argument or correct the record.
- Arguments that conflict only with each other keep D26's rule.

#### 2. A verdict that separates "not applied" from "refused"

**File**: `named_commits.py`.

`NamedCommitJudgement` keeps `named` and `reason`. Its `accepted: bool`
becomes a verdict:

```python
@unique
class NamedCommitVerdict(StrEnum):
    ACCEPTED = "accepted"
    REFUSED = "refused"
    NOT_APPLIED = "not applied"
```

The verdict depends on the origin:

| Rule that fails | `FromArgument` | `FromRecord` |
|---|---|---|
| checkout does not hold the commit | refused | refused |
| baseline contains the commit | refused | refused |
| no counted run contains the commit | refused, as today | not applied, with the existing reason text |
| the commit is a CI change | refused | refused |

**File**: `references.py`. `_named_by_reference` ignores a `NOT_APPLIED`
judgement, so its reference is judged by the runs. `lane_counts.py`
subtracts only `ACCEPTED` removals, as today.

Tests, each red first:

1. A recorded removal at an ordinary commit that a counted run contains is
   accepted. Its reference accounts as `removed by a named commit`, and
   its lane's expected count falls by one.
2. A recorded rename is accepted, and the lane's expected count stays.
3. A recorded entry whose commit is a CI change is refused, naming the CI
   paths. Its reference stays missing.
4. A recorded entry the checkout does not hold, or one the baseline
   contains, is refused with its reason. Its reference stays missing.
5. A recorded entry that no counted run contains is not applied. Its
   reference still runs in those runs and accounts as `still runs`.
6. An argument that no counted run contains is still refused, as today.
7. A CI change that removes a baseline reference, with no gate change entry
   and no record for it, leaves the reference missing.
8. The same reference and commit, both recorded and passed as an argument,
   appears once in the named commits.

Tests 3 and 4 run against the real jj and git repositories in
`test_named_commit_judgement.py`.

#### 3. Wiring the task

**File**: `tasks/measure.py` (`check_coverage`).

**Changes**:

- After `read_gate_changes`, read the records with
  `read_ordinary_change_records(path, inventory, gate_changes)`.
- Pass `named_commits_of(arguments, records)` to `judge_coverage`.
- Add the records' malformed entries to the coverage's malformed entries,
  so that any malformed record fails `holds`.
- The help text for `--removed`, `--renamed` and `--ledger` says that the
  ledger's records also apply.

**Tests**: `test_check_coverage_task.py`, written first, using `saved_sets.py`.

- `ledger_text` gains the new section, and `SavedSet.write_ledger` takes
  ordinary change records.
- A recorded removal at `History.removing` accounts for its reference with
  no argument.
- A malformed record exits 1, and the report lists it under the malformed
  entries.
- An argument that conflicts with a record exits 1, naming the record.

#### 4. Report and document

**Files**: `coverage_report.py`, `coverage_document.py`.
**Tests**: `test_coverage_report.py`, `test_coverage_document.py` and the
golden report fixtures, written first.

**Text report.**

- Each "Named commits" line reads `<kind> <reference> at <commit>:
  accepted|refused, <reason>|not applied, <reason>`.
- The line then gives the origin: `(argument)` or `(recorded in <heading>)`.
- `--mapping` adds `recorded in: <heading>` under
  `named commit: <kind> at <commit>`.

**JSON document.**

- `NamedCommitEntry` replaces `accepted: bool` with `verdict` and adds
  `recorded_in: str | None`.
- `schema_version` becomes 2, since the document's shape changes.
- `parse_coverage_document` reads version 2 only.
- The fixtures `coverages.py`, `report-every-finding.txt` and
  `report-every-accounting-with-mapping.txt` are updated.

#### 5. The experiment ledger and its test

**Files**: `meta/measurements/PP-1014-experiment-ledger.md` and
`tests/unit/tasks/test_experiment_ledger.py` (test first).

**The test.**

- `FIELDS_BY_KIND` gains `"Ordinary removal or rename": ["Commit",
  "Baseline references removed", "Baseline references renamed"]` after
  `"Gate change"`.
- `RECORD_SECTIONS` gains `"Ordinary removals and renames"` after
  `"Gate changes"`.
- The opening-paragraph tuple gains `"ordinary removal or rename"`.
- A new test checks every record of the section against its template's
  fields, following the pattern of the classifying measure search
  (245-263).

**The ledger.**

- Add a `### Ordinary removal or rename` template after `### Gate change`,
  with one example item per list field.
- Add an empty `## Ordinary removals and renames` section after
  `## Gate changes`.
- Extend the opening paragraph's list of kinds and its conventions. A
  record names an ordinary commit and the references it removed or
  renamed. A Gate change entry *recorded* after its commit merged carries
  the same dated note as an amended one.

#### 6. Documentation

**File**: `tasks/README.md`, `##### Coverage against the baseline inventory`
(1811-1913).

**Changes**:

- The "It reads four things" sentence names both of the ledger's sections.
- The **Ordinary removals and renames.** paragraph covers:
  - the section's name and its record format;
  - that records are per OS;
  - that a record applies with no argument;
  - that a record is judged by the same four rules, except that a record
    no counted run reaches is not applied;
  - how arguments combine with records (identical counts once; a conflict
    is refused);
  - that a reference a gate change entry accounts for cannot also be
    recorded;
  - that a gate change's author records, in the same change, any ordinary
    removals and renames the check lists, and records CI-change drops as
    gate change entries.
- **The report.** documents the verdicts, the origin, and
  `schema_version` 2.

The `--removed '<leaf>|<os>|<identity>=<commit>'` string stays.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "baseline_coverage or experiment_ledger or measure"` passes.
- [ ] `mise run build-system:check` passes.
- [ ] Over the three runs, `mise run measure:check-coverage --run
      52288254054/1 --run 52295065038/3 --run 52339719958/1` still reports
      `missing references 312` and no malformed entry. The empty section
      changes nothing.
- [ ] `mise run` exits 0.

#### Manual Verification:

- [ ] The README paragraph reads correctly against the ledger template.

---

## Phase 3: Record the misread identity in the inventory's recorded choices

### Overview

Add a recorded choice for an identity that the runner's log damaged. The
generator applies it to the run and lane it names. The choices format goes
from 2 to 3. The committed inventory is then regenerated, so the ubuntu
entry reads `→`.

### Changes Required:

#### 1. The misread identity choice

**File**: `tasks/shared/baseline_inventory/choices.py`.
**Tests**: `tests/unit/tasks/shared/baseline_inventory/test_choices.py` and
the builders in `recorded_choices.py`, written first.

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

The validators refuse:

- a misread identity whose run is in no list (via `_named_runs`);
- an `as_read` holding no U+FFFD;
- an `as_ran` that does not equal `as_read` with each run of U+FFFD
  replaced by some non-empty text, so a correction cannot rename a test;
- two corrections of the same `as_read` in the same run and lane.

Each refusal names its remedy.

#### 2. Applying the correction

**Files**:

- `tasks/shared/baseline_inventory/tests_and_lanes.py`, where executed
  tests become baseline tests;
- `assembly.py`, which passes `choices.misread_identities` as it passes
  `contract_bugs` (`:302`);
- `index_document.py`, which adds a table "Identities misread on the
  runner" (run, lane, as read, as ran, cause).

**Tests**, written first:

- `tests/unit/tasks/shared/baseline_inventory/`: a run whose lane reports
  the damaged identity yields a baseline test under the identity that ran,
  on that OS only.
- A correction whose `as_read` the run's lane does not report is refused,
  naming the run and the lane.
- The regeneration fixture (`tests/unit/tasks/fixtures/baseline-inventory/`)
  gains a damaged identity and its correction.

#### 3. Documentation and the committed records

**Files**:

- `tasks/README.md` (the recorded choices paragraph, about 1615-1628): says
  `format_version` 3, and names the misread identities field and why it
  exists.
- `meta/measurements/PP-1014-baseline-inventory-choices.json`: gains
  `format_version: 3` and one misread identity for run 50716900970/1,
  lane `test:unit:frontend|ubuntu`. The cause it records is "invoke
  decoded the task's output in 1000-byte chunks on the runner, so `→` split
  across two chunks was read as three U+FFFD".
- The inventory, regenerated with
  `mise run measure:baseline-inventory -- --copies
  ~/.local/share/accelerator/pp-1014-baseline/copies`. Every file it writes
  is committed: the frontend test file, `test_files`' digest for
  `test:unit:frontend`, and the index `.md`, including its
  one-OS-identities table.

#### 4. The follow-up work item

Raise a work item with `/accelerator:create-work-item`: stop invoke's
per-chunk decode from damaging task output in CI. It relates to PP-1095,
and is not implemented here.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "baseline_inventory or choices"` passes.
- [ ] `mise run measure:baseline-inventory -- --check` exits 0.
- [ ] `grep -c $'�' meta/measurements/PP-1014-baseline-inventory/tests/test%3Aunit%3Afrontend.json` prints 0.
- [ ] Over the three runs, the coverage check reports `missing references
      311`, and the frontend reference is no longer missing.
- [ ] `mise run` exits 0.

#### Manual Verification:

- [ ] The ubuntu and macOS frontend entries name the same identity, and the
      index lists the correction with its cause.

**If the user chooses Q2 option B instead**, replace this phase with a
coverage-side rule, tested first in `observations.py`/`references.py`. An
inventory identity holding U+FFFD is sighted by a run identity equal to it
outside its U+FFFD runs, each run standing for non-empty text. The
inventory is left alone, and the work item's AC7 is reworded with the
user's approval.

---

## Phase 4: Record the dropped references in the ledger

### Overview

Write the 3 ordinary change records and the 16 retrospective gate change
entries. Then confirm that the coverage check holds over the three runs.
This phase lands only after the user has approved the entries (Q1 and
Requirement 5).

### Changes Required:

#### 1. Deriving each commit's references

Use the research appendix for the dropped references of each commit. For
each CI-change commit, work out which references it removed and which it
replaced:

- Collect pytest ids at the commit and at its first parent, as the research
  did.
- A dropped id that the commit renamed or split is replaced. Its
  replacement is the id at `d66ee540` that the renamed test became. Follow
  later commits that renamed it again.
- A dropped id with no successor is removed.

Every reference is per OS, so each identity is written once for ubuntu and
once for macOS.

#### 2. Ordinary change records

**File**: `meta/measurements/PP-1014-experiment-ledger.md`,
`## Ordinary removals and renames`.

Three records:

- `e94535710672` (4 references);
- `f62118f57738` (2);
- `fbbaf691b962` (1).

Each record is headed `#### <12-character commit>: <commit subject>`, and
lists its references as removed or renamed by the derivation above.

#### 3. Retrospective gate change entries

**File**: the same ledger, `## Gate changes`, after PR #358's entry.

There are 16 entries, one per CI-change commit in the research table, each
headed `#### <leaf> at <12-character commit>: <commit subject>`. Each entry
carries:

- the dated note: "Recorded on <date> (UTC), after the merge, on the user's
  decision (option A of PP-1095's Q1): `measure:check-coverage` refuses
  this commit's removals and renames as ordinary, since it is a CI change";
- **Gate**: the unit tests the commit changed, e.g. "`test:unit:tasks`'s
  tests of the CI experiment harness, both OSes, on pull requests and
  `main`";
- **Replaced by**: "the renamed tests listed below", or "none";
- **Baseline references removed** and **Baseline references replaced**,
  from the derivation;
- **Lanes removed from a pipeline**, **Baseline checks removed** and
  **Baseline checks moved**: `none`.

#### 4. The PP-1014 experiment ledger's iteration notes

Add one dated bullet to `release-guard-canary-ubuntu`'s notes, after
"Post-merge, `measure:check-coverage`". It records:

- the re-run result;
- that the 312 are accounted for by these records and entries;
- a correction of the earlier claim that all 312 were ordinary.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run test:unit:tasks --filter "experiment_ledger"` passes.
- [ ] `mise run measure:check-coverage --run 52288254054/1 --run
      52295065038/3 --run 52339719958/1` exits 0 and prints `Coverage:
      holds`. Its named commits list 7 accepted, each recorded in its
      record.
- [ ] The same with `--mapping` shows no `missing` reference. Each of the
      304 lists an `entry:` heading that names its commit, and each of the
      7 lists `recorded in:`.
- [ ] `mise run` exits 0.

#### Manual Verification:

- [ ] For each retrospective entry, a script check confirms two things:
      its commit's first-parent diff touches a CI path, and its listed
      references equal the baseline references that are collected at the
      commit's first parent but not at the commit. This uses the research
      method, run in a scratch jj workspace, and is not committed.
- [ ] No reference appears in two entries, or in both a record and an
      entry.
- [ ] The user has approved the 16 entries, and the dated notes name that
      decision.

---

## Testing Strategy

### Unit Tests:

- The record parser: shape, malformed cases, duplicates, overlap with gate
  changes, per-OS references and reference text forms.
- Merging arguments with records, and each verdict for each origin and
  rule.
- Accounting and lane counts for accepted, refused and not-applied records.
- The report, the mapping and the JSON document (schema 2).
- The ledger's structure test: the new template, the new section, and every
  record against its template.
- The misread identity choice: its validators, its application in the
  generator, and the regeneration fixture.

### Integration Tests:

- `test_check_coverage_task.py` covers the task end to end, over saved sets
  and real jj and git histories. It covers a recorded removal, a malformed
  record and a conflicting argument.
- `measure:baseline-inventory --check` against the committed inventory.

### Manual Testing Steps:

1. After Phase 2, the coverage check over the three runs is unchanged at
   312.
2. After Phase 3, it reports 311.
3. After Phase 4, it holds, and `--mapping` names every commit.

## Performance Considerations

The record parser runs once per invocation over the ledger, the same order
of cost as the gate change parser. Judging records adds history queries
per record commit (three today). That cost is negligible.

## Migration Notes

- **Coverage documents.** They move to `schema_version` 2. No committed
  document depends on version 1, since only fixtures are parsed.
- **Recorded choices.** They move to format 3. The one committed choices
  file and the test fixtures are updated in Phase 3.
- **Older ledgers.** A ledger without the new section is refused with a
  remedy, as a ledger without `## Gate changes` is.

## References

- Work item: `meta/work/PP-1095-account-for-the-baseline-references-ordinary-commits.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline.md`
- Plan PP-1049: `meta/plans/2026-12-21-PP-1049-check-coverage-against-the-baseline-inventory.md`
  (D6, D8, D19-D21, D26, D28).
- Work item PP-1051: `meta/work/PP-1051-build-the-baseline-inventory-model-and-generator.md`
  (the regeneration and format rules).
- Experiment ledger: `meta/measurements/PP-1014-experiment-ledger.md`.
- Similar implementation: `tasks/shared/baseline_coverage/gate_changes.py:401-567`.
