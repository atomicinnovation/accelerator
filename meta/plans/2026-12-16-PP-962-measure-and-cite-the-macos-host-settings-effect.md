---
type: "plan"
id: "2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect"
title: "Measure and Cite the macOS Host Settings' Effect, and Run 0361's Closing Comparison Implementation Plan"
date: "2026-12-16T01:20:14+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-962"
parent: "work-item:PP-962"
derived_from: ["codebase-research:2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect"]
relates_to: ["plan:2026-10-30-PP-960-build-performance-measurement-harness"]
tags: ["build-system", "performance", "documentation", "macos", "measurement"]
revision: "a1b0338d1d907611c6597b0b9e92976e69100910"
repository: "accelerator"
last_updated: "2026-12-16T16:46:34+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Measure and Cite the macOS Host Settings' Effect, and Run 0361's Closing Comparison Implementation Plan

## Overview

PP-962 (0370) takes three warm no-op `measure:build` condition records on
`engywook` (`none`, `devtools`, `devtools+ide-exclusion`), cites the measured
changes under a new `### Measured effect` in `CONTRIBUTING.md`, and pins that
citation with three tests. Its `devtools` record is also 0361 (PP-953)'s
closing record, so the item finishes by running 0361's closing comparison
against 0368 (PP-960)'s baseline and writing it into 0361's Technical Notes.

The tooling is complete. The work is a test-support module that checks a
citation against a comparison (built test-first against synthetic records),
four operator phases that need a human at the machine, the committed records,
the `CONTRIBUTING.md` subsection with its three tests, and the closing
comparison.

## Current State Analysis

- `measure:build` (`tasks/measure.py:3705-3772`) and `measure:compare-builds`
  (`tasks/measure.py:3775-3811`) exist and are tested. `--host-settings` is a
  closed enum (`HostSettings`, `tasks/shared/build_measurement/measured_build.py:38-43`).
- `compare_records` (`tasks/shared/build_measurement/comparison.py:311-342`)
  sorts each process change in the order the work item names
  (`comparison.py:197-223`): `TrackedDifferently`, then `ChangeInPresence`,
  then `ChangeFromIdle` (previous median exactly 0.0), then `MeasuredChange`.
  The wall-clock always goes through `spread_change` (`comparison.py:328-332`),
  so it is a `MeasuredChange` or a `ChangeFromIdle`.
- `comparison_report` (`tasks/shared/build_measurement/comparison_report.py:260-270`)
  renders one `<subject>: <figure>` line per subject. A measured change reads
  `315.1 s → 267.7 s, -47.4 s (×0.850), beyond noise`
  (`comparison_report.py:162-167`); a change from idle reads
  `0.0 s → 3.2 s, +3.2 s (no ratio from zero), within noise`
  (`comparison_report.py:168-173`); a change in presence names each side by
  its quoted label when the labels differ (`comparison_report.py:117-145`).
- `tests/unit/tasks/test_contributing.py` holds five tests over a flattened
  slice of `## Faster local builds on macOS` (lines 7-11). A `###` subsection
  inside the H2 stays inside that slice, so they keep passing, but the
  flattened prose cannot be used to check table rows.
- `tests/unit/tasks/shared/build_measurement/compared_records.py` builds
  synthetic `none` → `devtools` record pairs (`record`, `processes`,
  `cpu_records`), and `test_comparison.py:96-100, 236-265` shows how to reach
  an unjudged verdict and a process tracked differently.
- `test_record.py:593-597` parses every committed `build_*.json`, so the new
  records are checked for readability without new code.
- A record's `commit.id` is the first commit of
  `first_ancestors(first_parent(@))` whose diff touches anything outside
  `meta/measurements/` (`tasks/shared/build_measurement/provenance.py:23-34`),
  and `commit.matched` needs `@` to be clean outside `meta/measurements/` at
  the start and the end of the session (`measured_build.py:115-132`).
- `@` today sits on three unmerged commits (`d99b639927` "Close PP-1011 …",
  `02582ead32` "Revise PP-962 through its second review", and `@` holding the
  research document and this plan). A session started from there would record
  a commit that is not on `main`.
- 0361 (`meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`)
  has `## Technical Notes` naming the baseline and saying "0370 adds the
  comparison to these notes under 'Closing comparison'". That heading does not
  exist yet.

## Desired End State

- Three clean condition records under `meta/measurements/`, at one commit on
  `main`, committed in a change whose parent is that commit.
- `CONTRIBUTING.md` has `### Measured effect` under "Faster local builds on
  macOS", holding everything the work item's Requirement 7 lists.
- `tests/unit/tasks/test_contributing.py` holds
  `test_the_measured_effect_cites_three_condition_records`,
  `test_every_cited_change_matches_the_comparison` and
  `test_the_measured_effect_points_at_measure_build`, built on a tested
  support module, `tests/support/measured_effect.py`.
- 0361's Technical Notes has `### Closing comparison` with the baseline and
  `devtools` paths, the `devtools` median wall-clock, the median wall-clock
  change, and the work item and merge commit behind each task added to or
  removed from the `default` task set. In the stop case it instead holds the
  cause and failing output of both baseline attempts, and 0361 records its
  owner's decision.
- The pull request description holds Requirement 2's list, the exempt set
  and one capture per committed record.
- `mise run` exits 0.

### Key Discoveries:

- The report's per-subject line is `f"{name}: {figure}"`
  (`comparison_report.py:184-199`), so every expected cell can be cut from
  `comparison_report`'s output rather than restating its format.
- `measured_commit` skips commits that touch only `meta/measurements/`, so all
  three kept records can collect in one working-copy change without moving
  `commit.id` (`provenance.py:23-34`).
- Anything written into the workspace outside `meta/measurements/` during a
  session voids `commit.matched`. That includes plan checkboxes, capture files
  and screenshots. `.idea` and `*.iml` are gitignored (`.gitignore:7, 17`), so
  IntelliJ IDEA's own exclusion edits are safe.
- `git` is blocked in this workspace. The jj forms that replace the work
  item's `git log -S` and `git merge-base --is-ancestor` were checked in the
  research: `diff_lines` matches added or removed lines, so it behaves like
  `git log -G` and returns more candidates, each of which must be confirmed.
- `tests/support/guard_commands.py`, tested by
  `tests/unit/tasks/test_guard_commands.py`, sets the precedent for an
  importable test-support module that holds logic and has its own tests
  (`from tests.support… import …`). The doubles and record builders under
  `tests/unit/tasks/` hold no logic.
- The record's `conditions.hostname` comes from `scutil --get
  LocalHostName` (`tasks/shared/build_measurement/host.py:8`), which can
  differ from the work item's `hostname -s`. The preflight uses the
  harness's command, so it decides on the value the comparison will see.
- `measure:build` writes a record even when a measured task failed, and the
  record lists them in `failed_tasks` (`measured_build.py:255`). The work
  item's record bar checks that it is empty, as `tasks/README.md`'s retake
  list does not.

## What We're NOT Doing

- No change to `measure:build`, `measure:compare-builds`, `compare_records`,
  `comparison_report` or the record schema.
- No 2×2 grid of settings: the IDE exclusion is measured only on top of the
  exemption.
- Not judging whether the median is under 200 s. That is 0361's verdict.
- Not amending the work item's text to replace its `git` commands; the plan
  uses the jj equivalents.
- No committed capture script. The captures are operator commands whose output
  lives outside the workspace and goes into the pull request description.
- No change to `tasks/README.md`; its "Taking a baseline or condition record"
  stays the one statement of the retake conditions. The steps this item adds
  for measuring another Mac (a reboot after each settings change, the
  detached Cargo project, the comparison) go in the new subsection's pointer
  instead.
- No removal of PP-962's `blocked_by` edges to done children.

## Implementation Approach

The citation is tied to the comparison report by deriving every expected cell
from `comparison_report`. The logic that does this (finding the subsection,
reading its records list and table, and judging each cell against its kind of
change) goes in a test-support module with its own tests over synthetic
records, so the failure paths the committed records never reach are still
driven test-first. The three tests in `test_contributing.py` then become thin
assertions over the real records.

Code that does not depend on the records comes first. The operator then takes
the records from a fresh `jj new <main commit>`, so nothing of this item is in
the measured ancestry. Afterwards the records change becomes the base of the
item's stack: the unmerged planning commits, the support module, the
`CONTRIBUTING.md` change and the closing comparison are rebased on top of it.
The final commit order in the pull request is:

1. records (`R`), parent the chosen `main` commit;
2. the planning commits (`d99b639927`, `02582ead32`, research and plan),
   unless they have merged by then;
3. Phase 1 (the support module), and any Requirement 2 dependency edits;
4. Phase 6 (`CONTRIBUTING.md` and its three tests);
5. Phase 7 (0361's closing comparison).

Each phase is green on its own: Phase 1 adds tested test-support code, the
records commit adds parseable records, and Phases 6 and 7 add documentation
with its tests.

Phases marked **OPERATOR — requires the user** cannot be done by the
implementing agent. They need reboots, System Settings changes, IntelliJ IDEA
changes, screenshots, Linear and owner decisions. The agent stops at the start
of each such phase, hands over, and resumes from the plan after the user
reports back. A reboot ends the agent's session, so the agent resumes in a new
session at Phase 5.

All operator evidence is kept in `~/pp-962-evidence/`, outside the workspace,
because files written into the workspace during the sessions would void
`commit.matched`. The scratchpad is not used, as a reboot can clear it. The
folder is kept until the pull request merges.

State that a resuming agent needs is kept in `~/pp-962-evidence/handover.md`,
with these fields:
- planning tip;
- Phase 1 change;
- dependency-edit change;
- chosen commit;
- records change;
- baseline run id and record path;
- the kept run id for each label, with its record bar result;
- whether Phase 3 ran, and the baseline's change id if it did;
- whether this is the stop case.

The agent fills in the change ids at the end of Phase 2 and at Phase 4,
step 1. The operator adds each run id and result after each session. The
operator ticks progress in `~/pp-962-evidence/plan.md`, never in the
workspace, and Phase 5 carries the ticks over. To resume, the operator
starts a new agent session with: "Resume PP-962 at Phase 5. The plan is at
`~/pp-962-evidence/plan.md` and the state is in
`~/pp-962-evidence/handover.md`."

An agent session may help with Phase 2 and with Phase 4, step 1, and it
ends before the next reboot. Once Phase 4, step 1 is done, no agent session
is started in the workspace until all three records have passed the gate in
Phase 4, step 4. Anything such a session wrote would land in the records
change or void `commit.matched`.

---

## Phase 1: The citation checker (code, test-first)

### Overview

Add `tests/support/measured_effect.py`. It reads a `### Measured effect`
subsection, judges its table against the two steps' `RecordComparison`s,
judges its cited records against each other, and checks its required
phrases. Add `tests/unit/tasks/test_measured_effect.py`
too, which drives every path through the module with synthetic records.
Nothing here reads `CONTRIBUTING.md` or the committed records yet.

The module goes in `tests/support/` because it holds logic with its own
tests. `tests/support/guard_commands.py`, tested by
`tests/unit/tasks/test_guard_commands.py`, is the precedent. The record
builders and doubles under `tests/unit/tasks/` hold no logic and have no
tests.

Work in a new change on top of the planning commits (`jj new @` once `@` is
described as "Research and plan PP-962"). This change is not in the
measurement sessions' ancestry.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/test_measured_effect.py`
**Changes**: New. Build sections as literal Markdown strings and comparisons
with `record`, `processes` and `cpu_records` from
`tests/unit/tasks/shared/build_measurement/compared_records.py`, and
`with_ide_patterns` from `tasks/shared/build_measurement/tracked_processes.py`.
Write each test red, then make it pass, one at a time, in this order.

Every failure test pins its reason. Use `pytest.raises(UncitableChangeError,
match=<subject>)` or `pytest.raises(AssertionError, match=<reason>)`, or
assert on the exact miscitation message rather than on a non-empty list. A
test cannot then pass because a different failure fired.

Finding the section (`faster_local_builds_in`) and the subsection
(`MeasuredEffect.of`):

- `test_the_faster_local_builds_section_runs_to_the_next_h2_or_the_end`
- `test_it_reads_the_subsection_from_its_heading_to_the_next_heading`
- `test_it_fails_when_the_subsection_is_missing`
- `test_it_fails_when_the_subsection_appears_twice`
- `test_it_fails_when_the_subsection_is_outside_faster_local_builds`

Reading the cited records:

- `test_it_reads_each_label_and_path_item`, for lines of the form
  `` - `<label>`: `<path>` ``
- `test_it_fails_on_a_label_cited_twice`
- `test_it_fails_on_a_label_that_is_not_a_host_setting`, naming the line
  and the valid labels

Reading the change table:

- `test_it_reads_each_rows_step_subject_and_change`
- `test_it_strips_the_padding_from_each_cell`
- `test_it_fails_when_the_header_is_not_step_subject_change`
- `test_it_fails_on_a_row_without_three_cells`
- `test_it_fails_without_exactly_one_change_table`, for none and for two
- `test_it_fails_on_a_step_and_subject_in_two_rows`

Finding a subject's report line:

- `test_a_subject_with_no_report_line_is_uncitable`
- `test_a_subject_with_two_report_lines_is_uncitable`
- `test_a_report_line_without_its_noise_verdict_is_uncitable`, which names
  the subject and says the report's format has changed
- `test_a_change_from_idle_without_no_ratio_from_zero_is_uncitable`

Judging one subject's cell (`Citation.of(change, report).miscitations(cell)`):

- `test_a_measured_change_is_cited_from_the_first_median_through_the_ratio`
- `test_a_measured_change_with_a_different_figure_is_miscited`
- `test_a_cell_whose_figure_does_not_start_it_is_miscited`, with an extra
  leading digit on the first median (`10.0 s → …` for `0.0 s → …`)
- `test_a_measured_change_beyond_noise_carries_no_noise_words`
- `test_a_change_beyond_noise_saying_not_distinguishable_is_miscited`,
  parametrised over a measured change and a change from idle
- `test_a_change_within_noise_says_it_is_not_distinguishable`, parametrised
  the same way
- `test_a_change_within_noise_without_the_phrase_is_miscited`, parametrised
  the same way
- `test_a_change_within_noise_with_another_noise_verdict_is_miscited`,
  parametrised over each of `NOISE_VERDICTS`
- `test_a_change_from_idle_is_cited_through_the_signed_seconds_from_idle`
- `test_a_change_from_idle_without_from_idle_is_miscited`
- `test_a_change_from_idle_with_a_different_figure_is_miscited`
- `test_a_change_from_idle_with_a_ratio_mark_is_miscited`
- `test_a_change_in_presence_is_cited_with_the_reports_words`
- `test_a_change_in_presence_with_a_different_figure_is_miscited`
- `test_a_change_in_presence_with_a_ratio_mark_is_miscited`
- `test_a_change_in_presence_with_noise_words_is_miscited`, parametrised over
  each of `NOISE_WORDS` and `INDISTINGUISHABLE_FROM_NOISE`
- `test_an_unjudged_change_is_uncitable_naming_its_subject`, parametrised
  over a one-run measured change (as in `test_comparison.py:96-100`) and a
  one-run change from idle (an idle previous record with one run)
- `test_a_process_tracked_differently_is_uncitable_naming_it`, as in
  `test_comparison.py:236-248`
- `test_an_unhandled_kind_of_change_is_uncitable_naming_it`, with a
  `FigureOnOneSide` passed directly and a report with no line for it
- `test_the_expected_cell_is_itself_a_valid_citation`, parametrised over a
  measured change and a change from idle, each within and beyond noise,
  and a change in presence

Judging the steps (`MeasuredEffect.miscitations(comparisons)`). Each
section holds the rows of both steps, so a test shows which step's rows
were read:

- `test_fully_cited_steps_have_no_miscitations`
- `test_each_step_is_judged_by_its_own_rows`, where the other step's rows
  for the same subjects carry different figures
- `test_a_subject_with_no_row_is_a_miscitation_offering_the_row`, and the
  offered row is the subject's expected cell
- `test_a_row_for_a_subject_the_comparison_lacks_is_a_miscitation`
- `test_a_row_under_a_step_no_comparison_covers_is_a_miscitation`, for
  example `none -> devtools`
- `test_every_steps_miscitations_are_reported_together`
- `test_each_miscitation_names_its_step_and_subject`
- `test_a_miscited_figure_names_the_expected_figure_and_the_cell`
- `test_an_uncitable_subject_is_reported_beside_the_steps_other_miscitations`
- `test_the_regeneration_hint_names_each_steps_cited_records`

Judging the cited records (`MeasuredEffect.record_miscitations(records)`,
with `records` mapping each cited label to its `MeasuredBuild`):

- `test_three_agreeing_condition_records_have_no_miscitations`
- `test_a_missing_or_extra_condition_label_is_a_miscitation`
- `test_a_path_outside_the_measurements_folder_is_a_miscitation`
- `test_a_record_whose_host_settings_differ_from_its_label_is_a_miscitation`
- `test_records_at_different_commits_are_a_miscitation`
- `test_a_section_missing_the_commit_prefix_is_a_miscitation`
- `test_a_section_missing_a_host_field_is_a_miscitation`, parametrised over
  `hostname`, `chip` and `os_version`
- `test_a_host_field_with_no_reading_is_a_miscitation_naming_it`

Checking the prose (`MeasuredEffect.missing_phrases()`):

- `test_a_section_with_every_required_phrase_misses_none`
- `test_a_section_missing_a_required_phrase_reports_it`, parametrised over
  "on top of the exemption" and "carry over to other Macs"
- `test_a_required_phrase_wrapped_across_lines_is_found`

Expected cells are written out as literals in the tests (for example
`"309.4 s → 309.4 s, +0.0 s (×1.000) not distinguishable from noise on the
reference host"`), worked out from the synthetic records, so each test reads
as an example of the citation rule.

#### 2. The support module

**File**: `tests/support/measured_effect.py`
**Changes**: New. The shape the tests drive towards:

```python
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from tasks.shared.build_measurement.comparison import (
    ChangeFromIdle,
    ChangeInPresence,
    MeasuredChange,
    Noise,
    ProcessChange,
    RecordComparison,
)
from tasks.shared.build_measurement.comparison_report import (
    comparison_report,
)
from tasks.shared.build_measurement.measured_build import (
    HostSettings,
    MeasuredBuild,
)
from tasks.shared.paths import MEASUREMENTS_RELATIVE

FASTER_LOCAL_BUILDS = "## Faster local builds on macOS"
MEASURED_EFFECT = "### Measured effect"
CHANGE_TABLE_HEADER = ("Step", "Subject", "Change")
INDISTINGUISHABLE_FROM_NOISE = (
    "not distinguishable from noise on the reference host"
)
NOISE_VERDICTS = tuple(
    f"{noise} noise" for noise in (Noise.WITHIN, Noise.BEYOND)
)
NOISE_WORDS = (*NOISE_VERDICTS, "not distinguishable from noise")
FROM_IDLE = "from idle"
RATIO_MARK = "×"
NO_RATIO_FROM_ZERO = " (no ratio from zero)"
REQUIRED_PHRASES = ("on top of the exemption", "carry over to other Macs")
_CITED_RECORD = re.compile(r"^- `(?P<label>[^`]+)`: `(?P<path>[^`]+)`$")


def faster_local_builds_in(contributing: str) -> str: ...


class UncitableChangeError(AssertionError):
    pass


@dataclass(frozen=True, slots=True)
class ConditionStep:
    previous: HostSettings
    current: HostSettings

    @classmethod
    def of(cls, comparison: RecordComparison) -> Self: ...

    def __str__(self) -> str:
        return f"{self.previous} → {self.current}"


CONDITION_STEPS = (
    ConditionStep(HostSettings.NONE, HostSettings.DEVTOOLS),
    ConditionStep(
        HostSettings.DEVTOOLS, HostSettings.DEVTOOLS_AND_IDE_EXCLUSION
    ),
)


def subject_changes(
    comparison: RecordComparison,
) -> tuple[ProcessChange, ...]:
    return (comparison.wall_clock, *comparison.processes)


@dataclass(frozen=True, slots=True)
class Citation:
    subject: str
    figure: str
    required_phrases: tuple[str, ...] = ()
    forbidden_phrases: tuple[str, ...] = NOISE_WORDS

    @classmethod
    def of(cls, change: ProcessChange, report: str) -> Self:
        match change:
            case MeasuredChange(noise=Noise.UNJUDGED) | ChangeFromIdle(
                noise=Noise.UNJUDGED
            ):
                raise UncitableChangeError(
                    f"{change.name}: noise is unjudged"
                )
            case MeasuredChange():
                required, forbidden = _noise_rule(change.noise)
                return cls(
                    change.name,
                    _without_verdict(report, change),
                    required_phrases=required,
                    forbidden_phrases=forbidden,
                )
            case ChangeFromIdle():
                required, forbidden = _noise_rule(change.noise)
                return cls(
                    change.name,
                    _without_no_ratio(
                        _without_verdict(report, change), change
                    ),
                    required_phrases=(FROM_IDLE, *required),
                    forbidden_phrases=(RATIO_MARK, *forbidden),
                )
            case ChangeInPresence():
                return cls(
                    change.name,
                    _reported(report, change.name),
                    forbidden_phrases=(RATIO_MARK, *NOISE_WORDS),
                )
            case _:
                raise UncitableChangeError(
                    f"{change.name}: no citation for "
                    f"{type(change).__name__}"
                )

    @property
    def expected_cell(self) -> str:
        return " ".join((self.figure, *self.required_phrases))

    def miscitations(self, cell: str) -> list[str]: ...
```

- `faster_local_builds_in(contributing)` returns the text from
  `FASTER_LOCAL_BUILDS` to the next `\n## `, or to the end. It is the one
  statement of where the section ends; `test_contributing.py`'s
  `_host_settings_prose` is rebuilt on it in Phase 6.

- `_reported(report, subject)` returns the text after `f"{subject}: "` on
  the one report line that starts with it. It raises `UncitableChangeError`,
  naming the subject, when there is not exactly one such line.
- `_without_verdict(report, change)` takes the subject's line and requires
  it to end with `f", {change.noise} noise"`, then removes that ending. If
  the ending is missing, it raises `UncitableChangeError`, naming the
  subject, the line, and the fact that `comparison_report`'s format has
  changed. A format drift cannot then give an empty figure that every cell
  contains.
- `_without_no_ratio(figure, change)` requires `NO_RATIO_FROM_ZERO` at the
  end of the figure and removes it, failing the same way.
- `_noise_rule(noise)` gives `((INDISTINGUISHABLE_FROM_NOISE,), NOISE_WORDS)`
  within noise and `((), NOISE_WORDS)` beyond it.
- `miscitations(cell)` is the same check for every kind:
  - the cell does not start with the figure, so a miscopied leading digit
    cannot hide the expected text inside a wrong one;
  - any required phrase is not in the cell;
  - any forbidden phrase is still in the cell once the required phrases
    are removed.

  Because `INDISTINGUISHABLE_FROM_NOISE` contains "not distinguishable from
  noise", the phrase is allowed only where it is required. That is exactly
  the changes within noise.
- Each message names the subject, and a missing figure also names the
  expected figure and the cell found.
- `expected_cell` is the figure followed by the required phrases, for
  example `0.0 s → 3.2 s, +3.2 s from idle not distinguishable from noise
  on the reference host`. It is the row offered for a missing subject, so
  pasting it passes `miscitations`.
- The `match` decides the kind before the report is read, so an uncitable
  kind fails with its subject even when the report has no line for it.
- `TrackedDifferently` reaches the catch-all arm, whose message names the
  kind. A dedicated arm is added only if the test for it asks for different
  words.

```python
@dataclass(frozen=True, slots=True)
class MeasuredEffect:
    text: str
    records: Mapping[HostSettings, Path]
    changes: Mapping[tuple[str, str], str]

    @classmethod
    def of(cls, contributing: str) -> Self: ...

    @property
    def prose(self) -> str: ...

    @property
    def regeneration_hint(self) -> str: ...

    def miscitations(
        self, comparisons: Sequence[RecordComparison]
    ) -> list[str]: ...

    def record_miscitations(
        self, records: Mapping[HostSettings, MeasuredBuild]
    ) -> list[str]: ...

    def missing_phrases(self) -> list[str]: ...
```

- `of` is the composition of three helpers, each failing with a plain
  `assert …, "<reason, quoting what was found>"`, as
  `tests/support/guard_commands.py` does:
  - `_measured_effect_in(contributing)`: requires `MEASURED_EFFECT` to
    occur exactly once in the whole document and inside
    `faster_local_builds_in(contributing)`, and takes the subsection up to
    the next `\n#`;
  - `_cited_records_in(subsection)`: parses `records` from
    `_CITED_RECORD` lines, keyed by `HostSettings(label)`. It first
    asserts the label is a `HostSettings` value, quoting the line and the
    valid labels, so a typo does not surface as the enum's `ValueError`;
  - `_change_table_in(subsection)`: parses `changes` from the one Markdown
    table. Its header must equal `CHANGE_TABLE_HEADER`, the delimiter row
    is skipped, every other row must have exactly three cells, and each
    cell is stripped of padding.
- `miscitations(comparisons)` judges every step in one pass. For each
  comparison it renders `comparison_report(comparison)` once, and reports:
  - each subject of `subject_changes(comparison)` that has no row under
    `str(ConditionStep.of(comparison))`, offering the row
    `| <step> | <subject> | <expected cell> |` to paste;
  - each row under that step whose subject is not one of them;
  - every `Citation.of(...).miscitations(cell)` message.

  It also reports each row under a step that no comparison covers. An
  `UncitableChangeError` from `Citation.of` becomes one more message, so
  every problem in every step is reported together. Every message starts
  with `<step> | <subject>:`, and the list holds nothing else.
- `regeneration_hint` names the command that regenerates each step's rows,
  `mise run measure:compare-builds -- <previous path> <current path>`,
  filled from `records`. Phase 6 uses it as the assertion message, so it
  is shown only when something is miscited.
- `record_miscitations(records)` checks the cited records against each other
  and against the section:
  - the labels are exactly those of `CONDITION_STEPS`;
  - each cited path's parent is `MEASUREMENTS_RELATIVE`;
  - each record's `conditions.host_settings` is its label;
  - the records share one `commit.id`, and its first 8 characters appear in
    the section;
  - each record's `host.hostname`, `host.chip` and `host.os_version` is a
    reading (not `NoReading`) and appears in the section.
- `missing_phrases()` returns each `REQUIRED_PHRASES` entry the section
  lacks. It depends on no record, so it is kept apart from
  `record_miscitations`.

  The phrase and host-field checks run over the `prose` property,
  `" ".join(text.split())`, so re-wrapping the prose does not break them.
  The table and the records list are parsed from the raw text.

### Success Criteria:

#### Automated Verification:

- [x] The new tests pass: `mise run test:unit:tasks --filter measured_effect`
- [x] The build-system checks pass: `mise run build-system:check`
- [x] The existing contributing tests still pass: `mise run test:unit:tasks --filter contributing`

#### Manual Verification:

- [x] Every test was seen to fail before the code that passes it was written.
- [x] No comments in the new module or its tests.

#### Implementation notes:

- The tests were driven red in small groups, one group per heading of
  §1, each seen failing for its own reason before the code was written.
- Two test names were shortened to fit the 80-column limit inside their
  test classes:
  `test_an_uncitable_subject_is_reported_beside_other_miscitations` and
  `test_a_record_whose_host_settings_differ_from_its_label_is_miscited`.
- Three tests were added beyond §1's list:
  `test_a_deeper_heading_with_the_same_words_is_not_the_subsection` (D8),
  `test_the_condition_labels_may_be_cited_in_any_order` (D6) and
  `test_the_regeneration_hint_leaves_out_a_step_missing_a_record` (D7).
- `_noise_rule` became `_noise_phrases`, returning only the required
  phrases (D5). `_without_verdict` and `_without_no_ratio` share one
  `_without_ending`. The host-field and commit checks also gained the
  constants `CITED_HOST_FIELDS` and `COMMIT_PREFIX_LENGTH`, and the
  labels of `CONDITION_STEPS` are named `CONDITION_LABELS`.

---

## Phase 2: Preflight and the build-changing work list (OPERATOR — requires the user)

### Overview

Settle the conditions the sessions depend on, build Requirement 2's list,
and capture the exempt set before any reboot. The agent may run the
read-only commands and draft the list; every judgement on the list and every
host change is the user's.

### Changes Required:

#### 1. Evidence folder and plan copy (agent or user)

```sh
mkdir -p ~/pp-962-evidence
jj file show -r <planning tip> \
  meta/plans/2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect.md \
  > ~/pp-962-evidence/plan.md
```

During Phases 3 and 4 the plan is not in the working copy, so read it from
that copy, and tick progress there. Do not tick checkboxes in the workspace
until Phase 5. If the plan is revised before Phase 4, export it again.
Create `~/pp-962-evidence/handover.md` with the fields the Implementation
Approach lists, and fill in the planning tip and the Phase 1 change.

#### 2. Host conditions (agent may run; repeat on the day of the sessions)

```sh
scutil --get LocalHostName; sysctl -n hw.model; sw_vers -productVersion; mise settings get jobs
```

Compare with `engywook`, `Mac16,5`, `26.3`, `8`, and save the output with
`date -u` to `~/pp-962-evidence/host-conditions.txt`. If any value differs,
Phase 3 runs; otherwise it is skipped.

#### 3. Requirement 2's list (user; agent may draft)

Write `~/pp-962-evidence/build-changing-work.md` with two parts, each with
the time it was taken and the query that produced it:

- **0361's children**: every child, marked build-changing or not with a
  one-line reason, and its status. The research's table (merge commits
  `65db177eda`, `a0d7750472`, `e1f83907bc`…`c953c272b5`, `a635bb892d` /
  `a89415bf1e` / `ef01bc7bcd`, `55faf52b12`, `cc223ea9b9`, `4c04de11e6`,
  `6691e8e547`, `d543f16bed` / `b9589bc152`) is the starting point. Confirm
  that both halves of 0363 have landed, and attribute the `cut-ci-contention`
  (#240), `vitest-after-rust-unit-lanes` (#227) and `settle-cli-test-build`
  (#291) merges. Any open build-changing child is added to PP-962's
  `blocked_by` and waited for.
- **Open build-changing work outside 0361**: open Linear issues tagged
  `build-system` that are not children of 0361 (the
  `accelerator:search-linear-issues` skill), and open pull requests touching
  `mise.toml` or `tasks/` (for example
  `gh pr list --state open --json number,title,files` filtered on those
  paths). The local preview found PP-131, PP-804 and PP-961 (already held).
  For each build-changing entry the user decides held back or included:
  - held back: add it to PP-962's `blocks`, give its work item
    `blocked_by: work-item:PP-962`, and tell its author; a pull request with
    no work item gets a comment naming PP-962, linked from the list;
  - included: add it to PP-962's `blocked_by` and wait for it to land.

  An entry that changes `measure:compare-builds`' report or the record's
  `conditions` or `host` fields is marked so, gets a `relates_to` edge to
  PP-962, and its author is told that whichever lands second updates
  "Measured effect" and its tests.

The agent makes the agreed work-item edits (with the
`accelerator:update-work-item` skill) in their own change on top of
Phase 1's change, keeping the item's stack linear, and never in a change the
sessions will run from. It records that change's id in `handover.md`. An
emptied
`blocked_by` or `blocks` key is deleted by hand, as the validator rejects
`[]`.

#### 4. Host readiness (user)

First write `~/pp-962-evidence/host-before.txt`, recording which of the
settings below were already in force, whether `cli/` was attached as a
Cargo project in IntelliJ IDEA, and whether its automatic exclusion was
on. The restore step in Phase 5 returns the host to that state. If the
sessions are abandoned, or postponed for more than a day or so, run that
restore step at once, and repeat this step before resuming.

- Ghostty is granted Full Disk Access, so the TCC capture runs in the same
  shell that starts `measure:build`. Restart Ghostty after granting it, then
  check it with
  `sqlite3 "/Library/Application Support/com.apple.TCC/TCC.db" 'select count(*) from access'`.
  An `authorization denied` or `unable to open database file` error means the
  grant is not yet in force.
- Automatic macOS, background security, Ghostty and IntelliJ IDEA updates
  are paused, in the IDE and in JetBrains Toolbox, which manages it. The
  IDE is the release build (`com.jetbrains.intellij`), so no EAP expiry
  applies. If the build changes between condition records, every condition
  record is retaken. If the sessions are postponed, resume the updates
  (security responses first) until they can go ahead.
- The host is on AC power and nothing heavy runs in any other workspace for
  the duration.

#### 5. Exempt-set capture, before any reboot (user)

In Ghostty:

```sh
{
  echo "captured: $(date -u)"
  sqlite3 "/Library/Application Support/com.apple.TCC/TCC.db" \
    "select client, auth_value from access
     where service = 'kTCCServiceDeveloperTool' and auth_value = 2"
} | tee ~/pp-962-evidence/exempt-set.txt
```

It must include Ghostty (`com.mitchellh.ghostty`) and IntelliJ IDEA
(`com.jetbrains.intellij`). On 2026-12-16 it held 23 apps, not the four
0368 found, among them Terminal, iTerm2 and most JetBrains IDEs. `none`
removes exactly this set, every one of them, and `devtools` restores
exactly it.

### Success Criteria:

#### Automated Verification:

- [x] The work-item edits, if any, validate: `accelerator corpus frontmatter validate --file <each edited work item>`

#### Manual Verification:

- [x] `~/pp-962-evidence/host-conditions.txt` records the four values and whether Phase 3 runs.
- [x] `~/pp-962-evidence/build-changing-work.md` holds both parts with times and queries, every entry with a one-line reason, and every build-changing child landed or abandoned.
- [x] `~/pp-962-evidence/exempt-set.txt` includes Ghostty and IntelliJ IDEA, and was captured before any reboot.

#### Implementation notes:

- `gh pr list --json files` returns at most 100 files per pull request,
  which is why the research found no open pull request touching
  `mise.toml` or `tasks/`. Listing each pull request's files with
  `gh api --paginate "repos/{owner}/{repo}/pulls/<n>/files?per_page=100"`
  found three: #264, #271 and #296.
- Linear has no `build-system` label: `accelerator linear search --label
  build-system` fails with `E_SEARCH_UNKNOWN_LABEL`, and synced issues
  carry no labels. The tag lives only in `meta/work/`. The outside-work
  query is therefore the local corpus's open `build-system` items, plus
  every open Linear issue (states Backlog, Todo, In Progress and In
  Review) with no local work item, judged by its description. Of those,
  PP-806 to PP-859 are Linear duplicates of local items, matched by the
  alias in their description's heading; only PP-859, the duplicate of
  PP-804, carries `build-system` locally. The rest are not build-system
  work.
- The owner held back all five build-changing entries (D10).
- The host runs the release IntelliJ IDEA, `com.jetbrains.intellij`
  (2026.3.2), and has no EAP app, so Phase 4, step 3's capture looks up
  that bundle id instead of `com.jetbrains.intellij-EAP`, and step 4 no
  longer guards an EAP expiry. The captures name a different IDE build
  from 0368's sessions; no comparison reads the IDE version.
- The exempt set held 23 apps on 2026-12-16, not the four 0368 found. The
  owner accepted that `none` turns off all 23 and `devtools` turns all 23
  back on, as the work item's definition requires.
- `plan.md` in the evidence folder was exported from Phase 1's change, not
  the planning tip, because only that change has Phase 1 ticked and the
  Decision Log. It is exported again after every plan revision.

---

## Phase 3: Re-measured baseline, only if a host condition differs (OPERATOR — requires the user)

### Overview

Requirement 1. Skip this phase when Phase 2's host conditions all match.
Otherwise re-measure `007b2dd6` under `devtools`, following `tasks/README.md`'s
steps for re-measuring the baseline, before any condition record.

### Changes Required:

1. Check out the baseline first, so the IDE indexes it before the session:
   `jj new 007b2dd6`. Note that change's id in `handover.md` as the
   baseline change.
2. Put the host in the `devtools` state: the exempt set allowed, none of the
   three folders excluded in IntelliJ IDEA, and no Cargo project attached
   (or automatic exclusion turned off).
3. Reboot. Open Ghostty and IntelliJ IDEA on this workspace.
4. Take the capture (Phase 4, step 3) with `label=baseline`, including the
   Cargo tool window screenshot.
5. Run the session as in Phase 4, step 4, but with no `--keep`:
   `mise run measure:build -- --runs 3 --host-settings devtools`. Apply the
   record bar there to `.accelerator-measure/build/$run_id/record.json`,
   and check that `jq -r .commit.id` on it starts with `007b2dd6`.
6. Retake under the same conditions as Phase 4, step 5.
7. Once the record is clean, write its run id and the absolute path of its
   `record.json` in `handover.md`. Phase 4, step 1 moves off this change and
   copies the record into the records change.

**Stop case.** It is the stop case when two consecutive attempts at
`007b2dd6` each fail for a cause a retake cannot fix: the source answers
that the thing is gone (an HTTP 404 for the launcher release or a pinned
package), or `deny:check` names an advisory. A timeout, a connection error
or a 5xx is a fetch failure and is retaken. In the stop case, save the cause
and failing output of both attempts to `~/pp-962-evidence/stop-case.txt`;
Phase 7 records them in 0361 and waits for the owner's decision. Phases 4 to
6 continue, since the condition records do not depend on the baseline.

### Success Criteria:

#### Automated Verification:

- [x] The baseline passes the record bar and is labelled `devtools` at `007b2dd6` (checked in Phase 5). Not applicable: Phase 3 was skipped.

#### Manual Verification:

- [x] The capture's boot time is after the exempt-set capture time, and its capture time is before the record's `started_at`. Not applicable: Phase 3 was skipped.

#### Implementation notes:

- Skipped. The host conditions were checked again on the day of the
  sessions, at 2026-12-16 08:32:54 UTC, and all four matched `engywook`,
  `Mac16,5`, `26.3` and `8`.

---

## Phase 4: Choose the commit and take the three condition records (OPERATOR — requires the user)

### Overview

Requirements 3 to 5. One commit on `main`; three sessions in the order
`none`, `devtools`, `devtools+ide-exclusion`, each after a settings change,
a reboot and a capture.

### Changes Required:

#### 1. Choose the commit (user decides; agent may run the checks)

1. Run the outside-work query again, record its time in
   `build-changing-work.md`, and treat each new entry as in Phase 2.
2. Take `<commit>` as the current `main` head. For every entry marked landed
   and build-changing, confirm its merge is an ancestor:

   ```sh
   jj log -r '<merge> & ::<commit>'
   ```

   It prints the merge when it is an ancestor and nothing otherwise.
3. Start the records change from it, so no unmerged commit of this item is
   in the measured ancestry:

   ```sh
   jj new <commit>
   jj describe -m "Record the macOS host-settings condition records on engywook"
   ```

4. If Phase 3 took a baseline, check that the baseline change noted in
   `handover.md` is gone; jj abandons an empty, undescribed change once `@`
   leaves it. `jj log -r 'children(007b2dd6) & empty()'` should not show
   that change id. If it does, `jj abandon <that change id>`, never a bare
   `jj abandon`, and leave any other empty child alone. Then check that `jj log -r @` shows the described records
   change, and copy the baseline's `record.json` to
   `meta/measurements/<run id>.json`. It does not move `commit.id`.
5. Write the chosen commit and the records change's id in `handover.md`.
   If an agent session helped with this step, it ends here (see the
   Implementation Approach).

#### 2. Set the condition (user)

- `none`: in System Settings › Privacy & Security › Developer Tools, turn
  off every member of the exempt set. In IntelliJ IDEA, none of
  `cli/target`, `cli/visualiser/frontend/node_modules` and
  `docs-site/node_modules` is Excluded, and `cli/` is detached as a Cargo
  project (or automatic exclusion is turned off) so `cli/target` is indexed.
- `devtools`: turn every member of the exempt set back on. IntelliJ IDEA as
  for `none`.
- `devtools+ide-exclusion`: the exempt set on, and all three folders marked
  Excluded in IntelliJ IDEA.

Then reboot, and open Ghostty and IntelliJ IDEA on this workspace.

#### 3. Capture (user, in the Ghostty shell that will run the session)

```sh
label=none
evidence=~/pp-962-evidence/$label-capture.txt
if [ -e "$evidence" ]; then
  echo "$evidence exists: rename it as step 5 says before retaking" >&2
else
  idea_app=$(mdfind "kMDItemCFBundleIdentifier == 'com.jetbrains.intellij'" | head -1)
  {
    echo "captured: $(date -u)"
    sysctl kern.boottime
    sqlite3 "/Library/Application Support/com.apple.TCC/TCC.db" \
      "select client, auth_value from access
       where service = 'kTCCServiceDeveloperTool'"
    find . \( -path ./cli/target -o -path ./.jj -o -name node_modules \) -prune \
      -o -name '*.iml' -print | xargs grep -h excludeFolder
    echo "ghostty: $(defaults read /Applications/Ghostty.app/Contents/Info CFBundleShortVersionString)"
    echo "intellij: $(defaults read "$idea_app/Contents/Info" CFBundleVersion)"
    echo "TERM_PROGRAM=$TERM_PROGRAM"
  } | tee "$evidence"
fi
```

Set `label` to `devtools` or `devtools+ide-exclusion` for the later
sessions. The capture refuses to run if `$label-capture.txt` already exists,
so a voided capture cannot be overwritten (see step 5). Keep this shell
open: steps 4 and 5 use its `$label`, `$evidence` and `$run_id`.

Save to `~/pp-962-evidence/` a screenshot of IntelliJ IDEA's Project
Structure showing the three folders, as `<label>-project-structure.png`.
For `none` and `devtools`, also save one of the Cargo tool window with no
project attached, or of the setting that turns off automatic exclusion, as
`<label>-cargo.png`. Cmd-Shift-5 › Options can set the save location to the
evidence folder. Never save into the workspace.

#### 4. Run the session (user)

```sh
if [ ! -e "$evidence" ] || grep -q '^run id:' "$evidence"; then
  echo "no unused capture at $evidence: take step 3 first" >&2
else
  mise run measure:build -- --runs 3 --keep --host-settings "$label" &&
    run_id=$(command ls .accelerator-measure/build | grep '^build_' | sort | tail -1) &&
    echo "run id: $run_id" >> "$evidence"
fi
```

About 15 minutes. Leave the host alone while it runs. The session refuses
to start without a capture this boot has not yet used. Run ids begin with a
UTC timestamp, so sorting by name finds the newest. The `&&` stops a refused
session from appending an earlier run's id. Check that `$run_id` matches
the kept path the session's summary prints. If the shell was lost, take
the id from the capture's `run id:` line.

**Gate, after every session and before the next condition's step 2.** Go
on only if all of these pass, and write the run id and the result in
`handover.md`:
- the record bar (step 5) on `$run_id`;
- `jq -r .host.power.source meta/measurements/$run_id.json` prints
  `AC Power`;
- for `devtools` and `devtools+ide-exclusion`, the first line of
  `mise run measure:compare-builds -- meta/measurements/<previous condition's run id>.json meta/measurements/$run_id.json`
  is `conditions differ: host_settings (<previous> → <current>)`;
- after the first session only, the commit is on `main`:

  ```sh
  jj log -r "$(jq -r .commit.id meta/measurements/$run_id.json) & ::main"
  ```

  prints the commit.

If any check fails, retake this condition now, before the next one, so the
`started_at` order holds.

#### 5. Retake when needed (user)

Retake at the same commit, after a fresh reboot and capture, under any
retake condition in `tasks/README.md`'s "Taking a baseline or condition
record", or when the record is not clean:

```sh
jq -e '.fetch_failures == [] and .failed_tasks == [] and .commit.matched
  and (.runs | length) == 3
  and .conditions.cache_state == "warm-no-op" and .conditions.mode == "full"
  and ([.summary.processes | to_entries[]
        | select(.key != "XprotectService") | .value.presence.standing]
       | all(. == "measured"))' ".accelerator-measure/build/$run_id/record.json"
```

This is the work item's record bar. Its `failed_tasks` clause retakes a
session in which a measured task failed: `measure:build` keeps such a
record, but its medians come from a partial build. It reads the run
directory's `record.json`, which exists even when a fetch failure stopped
the record from being kept. When it prints `false`, this shows which
clause failed:

```sh
jq '{fetch_failures, failed_tasks, matched: .commit.matched,
     runs: (.runs | length), cache: .conditions.cache_state,
     mode: .conditions.mode,
     processes: (.summary.processes | map_values(.presence.standing))}' \
  ".accelerator-measure/build/$run_id/record.json"
```

A retake goes in this order:
1. Rename the voided capture and its screenshots with a `-void-<n>` suffix
   (`<label>-capture-void-<n>.txt`, and so on).
2. Delete the voided session's kept record, if there is one, by its exact
   run id: `rm "meta/measurements/$run_id.json"`. A record with fetch
   failures is never kept, so only its run directory remains. A record
   deleted by mistake can be copied back from its run directory.
3. Reboot, capture, run and gate as above.

### Success Criteria:

#### Automated Verification:

- [x] Each of the three kept records passes the record bar above.
- [x] `jq -r .commit.id` gives the same id for all three, and `jj log -r '<id> & ::main'` prints it.

#### Manual Verification:

- [x] Every capture shows the TCC rows, excluded folders, Cargo state and `TERM_PROGRAM=ghostty` its condition requires.
- [x] The three condition captures give one Ghostty version and one IntelliJ IDEA version.

#### Implementation notes:

- The chosen commit is `f693fb1e65` ("Bump version to 1.24.0-pre.124"),
  `main` after a fetch at 2026-12-16 08:33 UTC; every landed
  build-changing merge is its ancestor. The records change is `rzplollw`.
- The kept records, each passing the record bar on AC power at
  `f693fb1e65` with `commit.matched` true:
  - `none`: `build_2026-12-16T105042Z_engywook_warm-no-op_none`;
  - `devtools`: `build_2026-12-16T130914Z_engywook_warm-no-op_devtools`;
  - `devtools+ide-exclusion`:
    `build_2026-12-16T142637Z_engywook_warm-no-op_devtools+ide-exclusion`,
    the third attempt.
- The captures all show Ghostty 1.4.0, IntelliJ IDEA IU-263.9005.22 and
  `TERM_PROGRAM=ghostty`.
- `com.jetbrains.intellij-EAP` keeps its Developer Tools grant in every
  condition, so `none` turns off 22 of the 23 exempt apps (D11).
- The first `devtools+ide-exclusion` attempt
  (`build_2026-12-16T134712Z_…`) failed `test:integration:research` in its
  third run: `cli/target/debug/accelerator-research` was missing when
  `test_no_string_the_guard_passes_smuggles_anything` started it, which
  looks like a race with a parallel task replacing the binary. The second
  (`build_2026-12-16T140812Z_…`) passed the record bar but ran in the
  same boot as the first, so it was voided too (D12). Both captures are
  kept as `devtools+ide-exclusion-capture-void-<n>.txt`, and both run
  directories stay in `.accelerator-measure/build/`.
- The Cargo screenshots for `none` and `devtools` show IntelliJ IDEA's
  View › Tool Windows menu with no Cargo entry: the IDE hides the Cargo
  tool window while no Cargo project is attached, so that menu is the
  evidence that none is.
- `devtools+ide-exclusion-project-structure.png` was not in the evidence
  folder at the end of Phase 5; the capture's `.iml` lines show the three
  excluded folders.

---

## Phase 5: Verify and commit the records

### Overview

Requirement 6 and the first acceptance criterion. The agent resumes here in a
new session, in the records change, and reads `~/pp-962-evidence/handover.md`
for the change ids and run ids.

### Changes Required:

#### 1. Check each record and the order

```sh
for run_id in <baseline run id, if any> <none run id> <devtools run id> <devtools+ide-exclusion run id>; do
  jq -r '[.run_id, .conditions.host_settings, .started_at, .commit.id,
          .host.power.source] | @tsv' \
    "meta/measurements/$run_id.json"
done
```

Take the run ids from `handover.md`, not a glob: a glob on the label also
matches every earlier committed `devtools` record.

A re-measured baseline is labelled `devtools` and its `commit.id` starts
with `007b2dd6`. Using the three new records (and the re-measured
baseline, if any):
`started_at` is in the order `none`, `devtools`, `devtools+ide-exclusion`,
all after the baseline's; every `host.power.source` is `AC Power`; all three
share one `commit.id`. Each capture's times are ordered: the previous
record's `started_at`, then its boot time, then its capture time, then its
own record's `started_at`; the first capture's boot time follows the
exempt-set capture time.

#### 2. Comparability

```sh
mise run measure:compare-builds -- <none> <devtools>
mise run measure:compare-builds -- <devtools> <devtools+ide-exclusion>
```

Each first line must be exactly
`conditions differ: host_settings (<previous> → <current>)`. Save both
reports to `~/pp-962-evidence/`.

Following `tasks/README.md`'s "before pushing" step, compare the new
`devtools` record with the latest committed warm no-op full `devtools`
record (`build_2026-12-04T121353Z_engywook_warm-no-op_devtools.json`, unless
a later one exists), and look into any change beyond noise. `none` and
`devtools+ide-exclusion` are first records of their condition and skip this.

#### 3. Restore the host (user, once steps 1 and 2 pass)

Steps 1 and 2 can still call for a retake, which needs the host as the
sessions left it, so the host is restored only now. Return it to the state
recorded in `host-before.txt`:
- resume every paused update, security responses first;
- revoke Ghostty's Full Disk Access unless it was already granted;
- re-attach the Cargo project, or turn automatic exclusion back on, if
  `host-before.txt` says it was so;
- leave the Developer Tools list and IDE exclusions as the operator prefers.

#### 4. Commit and restack

The records change already holds the kept records (and the baseline copy, if
any). Confirm `jj diff --name-only` lists only `meta/measurements/` files.

The tip of the item's stack is the dependency-edit change if Phase 2 made
one, otherwise Phase 1's change. Before rebasing, note the current
operation id from `jj op log`, so `jj op restore <id>` can undo the rebase.

First check whether a planning commit has merged to `main` since
`<commit>` was chosen:

```sh
jj log -r '(<records change>..<tip>) & ::main'
```

If that prints nothing, what moves is `(<records change>..<tip>)::`, and
the rebase is `jj rebase -b <tip> -d <records change>`. If it prints a
commit, what moves is `<first unmerged>::`, where `<first unmerged>` is the
oldest commit of `(<records change>..<tip>) ~ ::main`, and the rebase is
`jj rebase -s <first unmerged> -d <records change>`. Preview the set that
moves, with its bookmarks:

```sh
jj log -r '<the set that moves>' \
  -T 'change_id.short() ++ " " ++ bookmarks ++ " " ++ description.first_line() ++ "\n"'
```

It must list only this item's commits: the planning commits not yet
merged, Phase 1 and any dependency-edit change. If it lists anything else,
or a bookmark that is not this item's (a rebase moves it, and its next push
would carry the records), stop and ask the user. Otherwise:

```sh
<the rebase chosen above>
jj new <tip>
jj log -r '<records change>::@'
```

The last command must show the records change, then the planning commits
not yet merged, then Phase 1, then any dependency-edit change, then `@`.
Check that `@` holds the plan file, then tick the Phase 2 to 5 checkboxes,
carrying them over from `~/pp-962-evidence/plan.md`.

### Success Criteria:

#### Automated Verification:

- [x] The records parse: `mise run test:unit:tasks --filter committed_build_record`
- [x] `jj log -r '<records change>-'` is the chosen `main` commit.
- [x] `jj log -r '<records change>::@'` shows the item's stack in order, ending at `@`.

#### Manual Verification:

- [x] Both step reports name exactly `host_settings` as differing.
- [ ] The host is restored to the state in `host-before.txt`.

#### Implementation notes:

- The order holds: the exempt set was captured at 09:48:00 UTC; `none`
  booted at 09:51:14, was captured at 10:30:06 and started at 10:50:42;
  `devtools` booted at 13:00:15, was captured at 13:09:01 and started at
  13:09:14; `devtools+ide-exclusion` booted at 14:24:28, was captured at
  14:26:29 and started at 14:26:37.
- Both step reports open with the expected line, and report the task set
  and every unit count unchanged. They are saved as
  `~/pp-962-evidence/compare-none-devtools.txt` and
  `~/pp-962-evidence/compare-devtools-devtools+ide-exclusion.txt`.
- Against `build_2026-12-04T121353Z_engywook_warm-no-op_devtools`, the new
  `devtools` record reports "conditions match", wall-clock 221.1 s →
  189.6 s, `ide` 305.4 s → 167.0 s and `syspolicyd` 52.3 s → 1.7 s, all
  beyond noise, and the task set loses `build:cli:corpus:dev`,
  `build:cli:research:dev`, `build:cli:vcs:dev` and `build:cli:work:dev`.
  PP-958 (#292, `4c04de11e6`) removed those four tasks and cut the Rust
  compile cost, and PP-959 (#277) stopped rebuilding unchanged inputs; both
  landed between the two records. The `ide` and `syspolicyd` drops are
  not explained by the build: the December 4 record came from an
  unmerged commit (`b3235cda`) and nothing records its IDE or reboot
  state, while each session here followed a fresh reboot. The comparison
  is kept as
  `~/pp-962-evidence/compare-devtools-previous.txt`.
- The rebase moved only the item's five commits, with no bookmarks; the
  operation before it is `0a551ddf2253`.
- The host restore is the user's and was still to do when this phase was
  committed.

---

## Phase 6: Cite the measured effect (code, test-first)

### Overview

Requirements 7 and 8. Write the three tests in `test_contributing.py` against
the committed records, watch them fail, then write the subsection.

### Changes Required:

#### 1. Tests first

**File**: `tests/unit/tasks/test_contributing.py`
**Changes**: Add a `TestMeasuredEffect` class. Each test fails first because
the subsection does not exist. Remove the file's `HEADING`, and rebuild
`_host_settings_prose` on `faster_local_builds_in` from the support module,
so the section's heading and its end have one definition.

```python
from tasks.shared.build_measurement.comparison import compare_records
from tasks.shared.build_measurement.record import read_record
from tests.support.measured_effect import (
    CONDITION_STEPS,
    MeasuredEffect,
    faster_local_builds_in,
)


def _host_settings_prose() -> str:
    return " ".join(faster_local_builds_in(CONTRIBUTING.read_text()).split())


def _measured_effect() -> MeasuredEffect:
    return MeasuredEffect.of(CONTRIBUTING.read_text())


def _cited_records(effect: MeasuredEffect):
    return {
        label: read_record(repo_root() / path)
        for label, path in effect.records.items()
    }


class TestMeasuredEffect:
    def test_the_measured_effect_cites_three_condition_records(self):
        effect = _measured_effect()
        assert effect.record_miscitations(_cited_records(effect)) == []
        assert effect.missing_phrases() == []

    def test_every_cited_change_matches_the_comparison(self):
        effect = _measured_effect()
        records = _cited_records(effect)
        comparisons = [
            compare_records(records[step.previous], records[step.current])
            for step in CONDITION_STEPS
        ]
        assert effect.miscitations(comparisons) == [], (
            effect.regeneration_hint
        )

    def test_the_measured_effect_points_at_measure_build(self):
        assert (
            "mise run measure:build -- --host-settings"
            in _measured_effect().prose
        )
```

- `test_the_measured_effect_cites_three_condition_records`: `read_record`
  fails on a cited path that does not exist, naming the path.
  `record_miscitations` checks the labels, the folder, each label's
  `host_settings`, the shared `commit.id` and its 8-character prefix, and
  the three host fields; `missing_phrases` checks the two phrases.
- `test_every_cited_change_matches_the_comparison`: one call judges both
  steps, including rows under a step neither comparison covers, so every
  miscitation is reported together. On failure the message names the
  commands that regenerate the rows.

#### 2. The subsection

**File**: `CONTRIBUTING.md`
**Changes**: After line 61, before `## Linting, formatting, and
type-checking`, built from the two saved reports. The shape, with each
`<…>` filled from the records and reports:

```markdown
### Measured effect

Measured with `measure:build` on `engywook`, the reference host, an Apple
M4 Max on macOS <os_version>, at commit `<first 8 of commit.id>`: three
warm no-op runs of `mise run` per condition, each a full `mise run`
repeated with nothing changed. A warm no-op run relinks almost nothing, so
these figures leave out the scanning of freshly linked binaries that a
code change brings.

Each row is the change from one condition to the next: the earlier median,
the later median, the difference, and the later over the earlier as a
ratio. For `wall-clock` the median is the time of the whole run. For each
process it is the median CPU-seconds, a lower bound, since one-second
sampling misses short-lived processes: `syspolicyd` and `XprotectService`
are macOS's security scanning, `ide` is the IDE's own processes, and
`fsnotifier` is its file watcher. A change is within noise when the later
median falls inside the earlier condition's range over its three runs.

<one or two sentences giving the takeaway in words only: for each step,
whether the wall-clock went down, up or stayed within noise. The table
carries the figures.>

| Step | Subject | Change |
| --- | --- | --- |
| none → devtools | wall-clock | <figure> |
| none → devtools | syspolicyd | <figure> |
| none → devtools | XprotectService | <figure> |
| none → devtools | ide | <figure> |
| none → devtools | fsnotifier | <figure> |
| devtools → devtools+ide-exclusion | wall-clock | <figure> |
| devtools → devtools+ide-exclusion | syspolicyd | <figure> |
| devtools → devtools+ide-exclusion | XprotectService | <figure> |
| devtools → devtools+ide-exclusion | ide | <figure> |
| devtools → devtools+ide-exclusion | fsnotifier | <figure> |

The second step is the IDE exclusion's effect on top of the exemption. The
ratios should carry over to other Macs, but the absolute seconds will not.

The records:

- `none`: `meta/measurements/<run id>.json`
- `devtools`: `meta/measurements/<run id>.json`
- `devtools+ide-exclusion`: `meta/measurements/<run id>.json`

To measure another Mac, run
`mise run measure:build -- --host-settings <label> --runs 3` under each
condition, in the order `none`, `devtools`, `devtools+ide-exclusion`.
Reboot after each settings change. For `none` and `devtools`, detach `cli/`
as a Cargo project, or turn off automatic exclusion, so that `cli/target` is
indexed. Then compare each step with
`mise run measure:compare-builds -- <previous> <current>`, passing each
session's `.accelerator-measure/build/<run id>/record.json`. The rest of
the procedure is in `tasks/README.md`'s
[measure namespace](tasks/README.md#the-measure-namespace), in the list
near the end of that section that begins "Taking a baseline or condition
record".
```

The table keeps the unpadded `| --- |` delimiter. Its rows run past 80
columns, which a Markdown table cannot avoid. The parser strips cell padding,
so the layout can follow `CONTRIBUTING.md`'s other table if preferred.

Each `<figure>` follows Requirement 7: a measured change is the report's
text from the first median through the ratio; a change from idle is the
report's text through the signed seconds, then "from idle"; a change in
presence is the report's text after the subject's colon. A measured change
or change from idle within noise adds "not distinguishable from noise on the
reference host"; no other row has noise words. Expect the second step's
`XprotectService` row to be a change from idle, and several rows to be
within noise.

#### 3. Reconcile the lead-in with the figures

Once the figures are known, re-read the lead-in to "Faster local builds on
macOS". It says each setting "should help". Where a step's wall-clock change
is within noise, the lead-in and the table must not contradict each other.
The subsection's opening paragraph already says that a warm no-op run
leaves out the relinking the exemption's reason cites. If the lead-in still
contradicts the table, the user decides its wording. Keep the phrases the existing five tests pin ("Developer Tools",
"Restart", "tmux", "zellij", the three folders, "Excluded", and the security
and file-watching sentences).

### Success Criteria:

#### Automated Verification:

- [x] The contributing tests pass: `mise run test:unit:tasks --filter contributing`
- [x] The support-module tests still pass: `mise run test:unit:tasks --filter measured_effect`
- [x] Formatting and checks pass: `mise run fix && mise run check`

#### Manual Verification:

- [x] Each of the three tests was seen to fail before the subsection existed.
- [x] The subsection reads clearly to a contributor who has not seen the reports.
- [x] The takeaway sentence gives no figures, and agrees with the table's wall-clock rows.

#### Implementation notes:

- The three tests failed first, each with `expected one '### Measured
  effect', found 0`, and passed once the subsection was written.
- `test_contributing.py`'s `HEADING` gave way to the support module's
  `FASTER_LOCAL_BUILDS`, and `_host_settings_prose` is built on
  `faster_local_builds_in` (D13).
- The table follows the saved reports. The first step is beyond noise on
  every row, including `ide`, whose CPU time rose under the exemption; the
  second step's wall-clock and its `XprotectService` row, a change from
  idle, are within noise.
- The lead-in's second item now says that on a warm no-op run the IDE
  exclusions cut the IDE's own CPU time but not the run's wall-clock, and
  links to the subsection (D14). The lead-in's opening "should shorten"
  and each item's "should help" are kept: the measurement covers only warm
  no-op runs.
- The IntelliJ IDEA EAP grant `none` keeps (D11) is left to the pull
  request; the subsection does not name it.
- The full `test:unit:tasks` lane passes (6451 tests).

---

## Phase 7: Closing comparison and pull-request evidence

### Overview

Requirement 9 and the pull request's evidence. The agent writes the closing
comparison; the user supplies the screenshots and, in the stop case, the
owner's decision.

### Changes Required:

#### 1. Run the closing comparison (agent)

```sh
mise run measure:compare-builds -- \
  meta/measurements/build_2026-11-01T143523Z_engywook_warm-no-op_devtools.json \
  <devtools record>
```

Use the re-measured baseline instead, if Phase 3 took one. The first line
must be `conditions match`. Take the `devtools` record's
`summary.wall_clock_seconds.median` and the report's `wall-clock:` line.

#### 2. Attribute each added or removed task (agent)

For each task the report's `task set:` line lists:

```sh
jj log -r "<baseline commit>..<commit> & diff_lines(substring:'\"<task>\"', 'mise.toml' | 'tasks/')"
```

`diff_lines` behaves like `git log -G`, so it lists every commit whose added
or removed lines mention the task. Inspect each candidate with
`jj diff -r <candidate> -- mise.toml tasks/` and cite the one that added the
task to, or removed it from, the `default` task set (often a change to a
roll-up's `depends`). List the others, each with a one-line reason. Find the
cited commit's merge on `main` with:

```sh
jj log -r "roots(<candidate>:: & first_ancestors(main))"
```

and take the work item from the merge's branch name or the commit's
description. The research's preview (from a cold record) is a guide only;
the list comes from this report.

#### 3. Write it into 0361 (agent)

**File**: `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
**Changes**: Add `### Closing comparison` at the end of `## Technical Notes`,
before `## Drafting Notes`. It holds:
- the baseline and `devtools` paths;
- the `devtools` record's `commit.id`;
- the report's first line, `conditions match`;
- the `devtools` median wall-clock and the median wall-clock change;
- one list item per added or removed task, with its work item, merge
  commit and any other candidates.

Turn the existing sentence "0370 adds the comparison to these notes under
'Closing comparison'" into a pointer to the new subsection. If Phase 3
re-measured the baseline, also update the paragraph that names the
2026-11-01 baseline: say it was re-measured, which host condition differed,
and where the new record is. Update `last_updated` and `last_updated_by`.

In the stop case, the subsection instead records the cause and failing
output of both attempts from `~/pp-962-evidence/stop-case.txt`, and the
sentence "0370 adds the comparison …" becomes a pointer to it, saying the
owner's decision is pending. The item then waits for the owner's decision
on how the 200 s criterion is judged, recorded in 0361 by the user
(**OPERATOR — requires the user**).

#### 4. Pull-request evidence (OPERATOR — requires the user, agent drafts)

The pull request description holds Requirement 2's updated list, the exempt
set, and one capture per committed record (each with its run id and
screenshots); retaken sessions' captures are left out. The agent drafts the
text from `~/pp-962-evidence/` when the pull request is raised; the user
attaches the screenshots.

#### 5. Done

Run `mise run`, with no session running, and confirm it exits 0.

### Success Criteria:

#### Automated Verification:

- [x] 0361 still validates: `accelerator corpus frontmatter validate --file meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
- [x] The full local CI mirror passes: `mise run`

#### Manual Verification:

- [x] The closing comparison's first line is `conditions match`, and the tasks attributed in 0361 are exactly those the report lists.
- [x] 0361's Technical Notes name one baseline, consistently, and no longer describe the closing comparison as future work (in the stop case, they point to the stop-case record instead).
- [ ] The pull request description holds the list, the exempt set and the captures, ordered as the acceptance criteria require.

#### Implementation notes

- The closing comparison ran on 2026-12-16 against the 2026-11-01
  baseline (Phase 3 did not run). Its report is saved as
  `~/pp-962-evidence/compare-closing.txt`.
- The three removed `build:cli:*:dev` tasks share one cause, PP-958's
  `5b2e77f507`, so 0361 lists them as one item.
- The pull request evidence is drafted in
  `~/pp-962-evidence/pr-description-evidence.md`, outside the workspace,
  because no pull request is raised yet. By the user's decision it also
  names the IntelliJ IDEA EAP grant (D11) and the two voided
  `devtools+ide-exclusion` attempts, which `CONTRIBUTING.md` leaves out.
  The last manual check stays open until the description is posted with
  the screenshots attached.
- `mise run` exited 0 on the first attempt.

---

## Testing Strategy

### Unit Tests:

- `tests/unit/tasks/test_measured_effect.py` drives every path of
  `tests/support/measured_effect.py` over synthetic records:
  - each kind of change, within and beyond noise, with a right figure, a
    wrong one and one that does not start the cell, with a missing
    "from idle", and with noise words where they are not allowed;
  - the expected cell of each kind passing its own check;
  - the uncitable cases: an unjudged change, of both kinds; a process
    tracked differently; an unhandled kind; and a report line that is
    missing, duplicated, or in a drifted format;
  - a missing, duplicated or misplaced subsection, a duplicated or unknown
    label, a malformed or missing table, and a duplicated row;
  - both steps judged together, each by its own rows: a missing or extra
    subject, a row under an unknown step, and messages naming the step,
    the subject and the expected figure;
  - each way the cited records can disagree with each other or with the
    section, and a missing required phrase.
- `tests/unit/tasks/test_contributing.py` gains three thin tests over the
  real subsection and committed records, deriving every expected cell from
  `comparison_report`.

### Integration Tests:

- `test_record.py`'s `test_every_committed_build_record_is_readable` covers
  the new records.

### Manual Testing Steps:

1. Read both step reports beside the table and check each row by eye.
2. Check each capture against its condition's requirements.
3. Re-run `measure:compare-builds` on each step and on the closing pair and
   confirm the first lines.

## Performance Considerations

Each warm `--runs 3` session takes about 15 minutes; with a reboot per
condition, the three records take about an hour of operator time, plus one
session if the baseline is re-measured. `mise run` must not run while a
session is in progress.

## Migration Notes

None. The records are additive under schema version 1.

## References

- Work item: `meta/work/PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build.md`
- Research: `meta/research/codebase/2026-12-16-PP-962-measure-and-cite-the-macos-host-settings-effect.md`
- Superseded plan phase: `meta/plans/2026-10-30-PP-960-build-performance-measurement-harness.md` (Phase 10)
- Parent: `meta/work/PP-953-speed-up-the-full-build-without-losing-confidence.md`
- Procedure: `tasks/README.md`, "Taking a baseline or condition record"
- Report format: `tasks/shared/build_measurement/comparison_report.py:111-199`
- Synthetic records: `tests/unit/tasks/shared/build_measurement/compared_records.py`
- Test-support precedent: `tests/support/guard_commands.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Cite each change with the comparison report's own words

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - render the expected rows and check the table contains them
  - restate the report's format in the checker
- **Why**: the work item phrases its criteria as "the row holds the
  report's text", and cutting the figure from `comparison_report` keeps
  one statement of the format.
- **Cost**: a hand-written cell is judged by rules, so it may add words
  the report does not have.
- **Enforced at**: `tests/support/measured_effect.py` — `def of(cls, change: ProcessChange, report: str) -> Self:`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestJudgingACell::test_the_expected_cell_is_itself_a_valid_citation`

### D2: A cell starts with the report's figure

- **Decided in**: plan
- **Status**: active
- **Alternatives**: accept a cell that contains the figure anywhere
- **Why**: containment lets a miscopied leading digit hide the expected
  text inside a wrong one.
- **Cost**: no words may come before the figure.
- **Enforced at**: `tests/support/measured_effect.py` — `if not cell.startswith(self.figure):`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestJudgingACell::test_a_cell_whose_figure_does_not_start_it_is_miscited`

### D3: Say "not distinguishable from noise" exactly when a change is within noise

- **Decided in**: plan
- **Status**: active
- **Alternatives**: copy the report's "within noise" or "beyond noise"
- **Why**: the reader needs the meaning, not the harness's verdict, and
  the phrase must not appear on a change beyond noise or a change in
  presence.
- **Cost**: the table's words differ from the report's at that one place.
- **Enforced at**:
  - `tests/support/measured_effect.py` — `def _noise_phrases(noise: Noise) -> tuple[str, ...]:`
  - `tests/support/measured_effect.py` — `forbidden_phrases: tuple[str, ...] = NOISE_WORDS`
- **Pinned by**:
  - `tests/unit/tasks/test_measured_effect.py::TestJudgingACell::test_a_change_within_noise_says_it_is_not_distinguishable`
  - `tests/unit/tasks/test_measured_effect.py::TestJudgingACell::test_a_change_beyond_noise_saying_not_distinguishable_is_miscited`

### D4: A drift in the report's format makes a change uncitable

- **Decided in**: plan
- **Status**: active
- **Alternatives**: split the line on its last comma whatever it holds
- **Why**: a missing ending would leave an empty figure, which every cell
  starts with, so the check would pass silently.
- **Cost**: any change to `comparison_report`'s endings fails the
  citation tests until the checker follows it.
- **Enforced at**: `tests/support/measured_effect.py` — `def _without_ending(figure: str, ending: str, subject: str) -> str:`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestFindingASubjectsReportLine::test_a_report_line_without_its_noise_verdict_is_uncitable`

### D5: The noise rule gives only the required phrases

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: the plan's `_noise_rule`, returning a pair of
  required and forbidden phrases
- **Why**: every kind forbids the noise words whether the change is within
  noise or beyond it, so the pair's second half never varied; the review
  also found the pair unpacked two ways.
- **Cost**: none beyond the plan's shape.
- **Enforced at**: `tests/support/measured_effect.py` — `def _noise_phrases(noise: Noise) -> tuple[str, ...]:`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestJudgingACell::test_a_change_within_noise_with_another_noise_verdict_is_miscited`

### D6: The cited labels may be listed in any order

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: require the order of `CONDITION_STEPS`
- **Why**: the plan asks for exactly the labels of the steps; the order of
  the list says nothing about the measurement.
- **Cost**: the records list may read out of step order.
- **Enforced at**: `tests/support/measured_effect.py` — `if self.records.keys() != set(CONDITION_LABELS):`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestJudgingTheCitedRecords::test_the_condition_labels_may_be_cited_in_any_order`

### D7: The regeneration hint leaves out a step missing a cited record

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: index the records for every step and fail
- **Why**: the hint is an assertion message, so failing while building it
  would hide the miscitations it accompanies; the missing label is
  reported by `record_miscitations`.
- **Cost**: the hint can omit a step without saying so.
- **Enforced at**: `tests/support/measured_effect.py` — `if {step.previous, step.current} <= self.records.keys()`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestJudgingTheSteps::test_the_regeneration_hint_leaves_out_a_step_missing_a_record`

### D8: Count the subsection's heading as a whole line

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count occurrences of the heading text anywhere
- **Why**: a deeper heading such as `#### Measured effect of …` would
  otherwise count as a second subsection.
- **Cost**: a heading with trailing spaces is not found.
- **Enforced at**: `tests/support/measured_effect.py` — `headings = contributing.splitlines().count(MEASURED_EFFECT)`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestFindingTheSection::test_a_deeper_heading_with_the_same_words_is_not_the_subsection`

### D9: Report each unnamed host reading once

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: report it once for each cited record
- **Why**: the three records share one host, so one missing value would
  otherwise read as three problems; an unread field still names each
  record that lacks it.
- **Cost**: a value missing from the section does not say which records
  carry it.
- **Enforced at**: `tests/support/measured_effect.py` — `for reading in read:`
- **Pinned by**: `tests/unit/tasks/test_measured_effect.py::TestJudgingTheCitedRecords::test_a_section_missing_a_host_field_is_a_miscitation`

### D10: Hold back the build-changing work outside 0361

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: include some or all of it, and wait for it to land
  before the sessions
- **Why**: 0361's owner chose to measure the build the epic leaves. PP-906
  (#264), PP-994 (#271) and PP-1002 (#296) change `tasks/` and add tests or
  `public-api:check` crates; PP-131 and PP-804 would change `types:check`
  and `tasks/` and are not started.
- **Cost**: those five merge only after the closing comparison.
- **Enforced at**:
  - `meta/work/PP-962-measure-and-cite-the-macos-host-settings-effect-on-the-build.md` — `blocks: ["work-item:PP-961", "work-item:PP-906"`
  - `meta/work/PP-906-linear-push-corrupts-markdown-content.md` — `blocked_by: ["work-item:PP-880", "work-item:PP-962"]`
  - `meta/work/PP-994-generic-set-model-indexing-and-api.md` — `blocked_by: ["work-item:PP-962"]`
  - `meta/work/PP-1002-derived-set-response-for-topic-research.md` — `blocked_by: ["work-item:PP-994", "work-item:PP-962"]`
  - `meta/work/PP-131-re-evaluate-pyrefly-all-preset.md` — `blocked_by: ["work-item:PP-962"]`
  - `meta/work/PP-804-isolate-gh-calls-into-shared-python-module.md` — `blocked_by: ["work-item:PP-962"]`
- **Pinned by**: `~/pp-962-evidence/build-changing-work.md`, which goes in
  the pull request description

### D11: Let `none` keep the IntelliJ IDEA EAP grant no setting can remove

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - delete the grant from the TCC database by hand
  - stop and change the definition of `none`
- **Why**: System Settings does not list `com.jetbrains.intellij-EAP`, so
  it cannot be turned off there, and no IntelliJ IDEA EAP app is installed,
  so no process can use the grant. It is the same in all three conditions.
- **Cost**: `none` turns off 22 of the 23 exempt apps, not all of them.
- **Enforced at**: `meta/measurements/build_2026-12-16T105042Z_engywook_warm-no-op_none.json` — `"host_settings": "none"`
- **Pinned by**: `~/pp-962-evidence/none-capture.txt`, whose TCC rows show
  `com.jetbrains.intellij-EAP|2` and every other exempt app at `0`

### D12: Retake a condition after a fresh reboot, even when the record is clean

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the second `devtools+ide-exclusion` attempt,
  which passed the record bar
- **Why**: it ran in the same boot as the failed first attempt, so its
  caches were warmer than those of the other two conditions, each taken
  after its own reboot.
- **Cost**: a third session of about 15 minutes, and a reboot.
- **Enforced at**: `meta/measurements/build_2026-12-16T142637Z_engywook_warm-no-op_devtools+ide-exclusion.json` — `"run_id": "build_2026-12-16T142637Z_engywook_warm-no-op_devtools+ide-exclusion",`
- **Pinned by**: `~/pp-962-evidence/devtools+ide-exclusion-capture.txt`,
  whose boot time (14:24:28 UTC) follows the voided second attempt's
  capture (14:08:03 UTC)

### D13: One definition of where "Faster local builds on macOS" starts and ends

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep `test_contributing.py`'s own `HEADING` and slice
- **Why**: the guidance tests and the citation tests must read the same
  section, so a change to its heading or end moves both.
- **Cost**: `test_contributing.py` depends on a test-support module.
- **Enforced at**: `tests/unit/tasks/test_contributing.py` — `faster_local_builds_in(CONTRIBUTING.read_text()).split())`
- **Pinned by**: `tests/unit/tasks/test_contributing.py::TestHostSettingsGuidance::test_it_follows_local_development`

### D14: Qualify the IDE exclusions' "should help" rather than reword the lead-in

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - leave the lead-in as it was, relying on the subsection's note that a
    warm no-op run relinks almost nothing
  - withdraw "should shorten" for the IDE exclusions
- **Why**: the second step's wall-clock is within noise while `ide` CPU
  falls by almost half, so the item says what was measured; the reason it
  gives, indexing what the build writes, still holds for runs that write.
- **Cost**: the lead-in still says both settings should shorten a full
  `mise run`, which only the exemption was measured to do.
- **Enforced at**: `CONTRIBUTING.md` — `they cut the IDE's own CPU time but not the run's wall-clock (see`
- **Pinned by**: no test pins the wording; the figures it rests on are
  pinned by
  `tests/unit/tasks/test_contributing.py::TestMeasuredEffect::test_every_cited_change_matches_the_comparison`
