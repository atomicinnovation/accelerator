import re
from pathlib import Path

import pytest

from tasks.shared.build_measurement.comparison import (
    ChangeFromIdle,
    FigureOnOneSide,
    MeasuredChange,
    Noise,
    compare_records,
)
from tasks.shared.build_measurement.comparison_report import (
    comparison_report,
)
from tasks.shared.build_measurement.measured_build import (
    CommitMatch,
    HostSettings,
)
from tasks.shared.build_measurement.record_model import NoReading
from tasks.shared.build_measurement.tracked_processes import (
    DEFAULT_TRACKED_PROCESSES,
    with_ide_patterns,
)
from tests.support.measured_effect import (
    NOISE_VERDICTS,
    Citation,
    MeasuredEffect,
    UncitableChangeError,
    faster_local_builds_in,
    subject_changes,
)
from tests.unit.tasks.shared.build_measurement.compared_records import (
    cpu_records,
    processes,
    record,
)
from tests.unit.tasks.shared.build_measurement.doubles import REFERENCE_HOST

FASTER_LOCAL_BUILDS = (
    "## Faster local builds on macOS\n\nExempt the terminal.\n"
)
CITED_RECORDS = (
    "- `none`: `meta/measurements/build_none.json`\n"
    "- `devtools`: `meta/measurements/build_devtools.json`\n"
    "- `devtools+ide-exclusion`: `meta/measurements/build_exclusion.json`\n"
)
CHANGE_TABLE = (
    "| Step | Subject | Change |\n"
    "| --- | --- | --- |\n"
    "| none → devtools | wall-clock | 309.4 s → 262.0 s, -47.4 s (×0.847) |\n"
)
INDISTINGUISHABLE = "not distinguishable from noise on the reference host"
PROSE = (
    "Measured at commit `d55cad6d` on engywook, an Apple M4 Max on macOS\n"
    "26.3. The IDE exclusion was measured on top of the exemption. The\n"
    "seconds may not carry over to other Macs.\n"
)

WALL_CLOCK_BEYOND_NOISE = MeasuredChange(
    "wall-clock", 309.4, 262.0, Noise.BEYOND
)
SYSPOLICYD_FROM_IDLE = ChangeFromIdle("syspolicyd", 3.2, Noise.BEYOND)


def condition_record(settings, wall_clocks, cpu, **overrides):
    return record(
        wall_clocks=wall_clocks,
        process_cpu=[processes(*each) for each in cpu],
        host_settings=settings,
        run_id=f"build_{settings}",
        **overrides,
    )


NONE_RECORD = condition_record(
    HostSettings.NONE,
    (303.3, 309.4, 317.0),
    [(49.0, 295.0, 12.0), (51.3, 301.0, 12.4), (53.0, 305.0, 12.9)],
)
DEVTOOLS_RECORD = condition_record(
    HostSettings.DEVTOOLS,
    (258.0, 262.0, 266.0),
    [(11.0, 294.0, 11.8), (12.0, 296.4, 12.1), (13.0, 299.0, 12.5)],
)
EXCLUSION_RECORD = condition_record(
    HostSettings.DEVTOOLS_AND_IDE_EXCLUSION,
    (259.0, 261.0, 270.0),
    [(11.5, 250.0, 0.0), (12.5, 255.0, 0.0), (12.0, 260.0, 0.0)],
)
CONDITION_RECORDS = {
    HostSettings.NONE: NONE_RECORD,
    HostSettings.DEVTOOLS: DEVTOOLS_RECORD,
    HostSettings.DEVTOOLS_AND_IDE_EXCLUSION: EXCLUSION_RECORD,
}
FIRST_STEP = compare_records(NONE_RECORD, DEVTOOLS_RECORD)
SECOND_STEP = compare_records(DEVTOOLS_RECORD, EXCLUSION_RECORD)
WAKING_SYSPOLICYD = condition_record(
    HostSettings.DEVTOOLS,
    (303.3, 309.4, 317.0),
    [(3.0, 100.0, 5.0), (3.2, 100.0, 5.0), (3.4, 100.0, 5.0)],
)
FROM_IDLE_BEYOND_NOISE = compare_records(
    condition_record(
        HostSettings.NONE, (303.3, 309.4, 317.0), [(0.0, 100.0, 5.0)] * 3
    ),
    WAKING_SYSPOLICYD,
)
FROM_IDLE_WITHIN_NOISE = compare_records(
    condition_record(
        HostSettings.NONE,
        (303.3, 309.4, 317.0),
        [(0.0, 100.0, 5.0), (0.0, 100.0, 5.0), (4.0, 100.0, 5.0)],
    ),
    WAKING_SYSPOLICYD,
)


def citation(comparison, subject):
    [change] = [
        each for each in subject_changes(comparison) if each.name == subject
    ]
    return Citation.of(change, comparison_report(comparison))


MEASURED_BEYOND_NOISE = (FIRST_STEP, "wall-clock")
MEASURED_WITHIN_NOISE = (FIRST_STEP, "ide")
IDLE_BEYOND_NOISE = (FROM_IDLE_BEYOND_NOISE, "syspolicyd")
IDLE_WITHIN_NOISE = (FROM_IDLE_WITHIN_NOISE, "syspolicyd")
IN_PRESENCE = (FIRST_STEP, "XprotectService")

FIRST = "none → devtools"
SECOND = "devtools → devtools+ide-exclusion"


def row(step: str, subject: str, change: str) -> str:
    return f"| {step} | {subject} | {change} |"


FIRST_STEP_ROWS = (
    row(FIRST, "wall-clock", "309.4 s → 262.0 s, -47.4 s (×0.847)"),
    row(FIRST, "syspolicyd", "51.3 s → 12.0 s, -39.3 s (×0.234)"),
    row(
        FIRST,
        "XprotectService",
        "did not run in any 'none' or 'devtools' run",
    ),
    row(
        FIRST, "ide", f"301.0 s → 296.4 s, -4.6 s (×0.985) {INDISTINGUISHABLE}"
    ),
    row(
        FIRST,
        "fsnotifier",
        f"12.4 s → 12.1 s, -0.3 s (×0.976) {INDISTINGUISHABLE}",
    ),
)
SECOND_STEP_ROWS = (
    row(
        SECOND,
        "wall-clock",
        f"262.0 s → 261.0 s, -1.0 s (×0.996) {INDISTINGUISHABLE}",
    ),
    row(
        SECOND,
        "syspolicyd",
        f"12.0 s → 12.0 s, +0.0 s (×1.000) {INDISTINGUISHABLE}",
    ),
    row(
        SECOND,
        "XprotectService",
        "did not run in any 'devtools' or 'devtools+ide-exclusion' run",
    ),
    row(SECOND, "ide", "296.4 s → 255.0 s, -41.4 s (×0.860)"),
    row(SECOND, "fsnotifier", "12.1 s → 0.0 s, -12.1 s (×0.000)"),
)
BOTH_STEPS = (FIRST_STEP, SECOND_STEP)


def table(*rows: str, header="| Step | Subject | Change |") -> str:
    return "".join(
        f"{line}\n" for line in (header, "| --- | --- | --- |", *rows)
    )


def subsection(
    *, records=CITED_RECORDS, table=CHANGE_TABLE, prose=PROSE
) -> str:
    return f"### Measured effect\n\n{prose}\n{records}\n{table}"


def contributing(measured_effect: str) -> str:
    return (
        "# Contributing\n\n## Local development\n\nRun mise.\n\n"
        f"{FASTER_LOCAL_BUILDS}\n{measured_effect}\n## Releasing\n\nTag it.\n"
    )


def effect(*rows: str, records=CITED_RECORDS, prose=PROSE) -> MeasuredEffect:
    return MeasuredEffect.of(
        contributing(
            subsection(records=records, table=table(*rows), prose=prose)
        )
    )


def without(rows, unwanted):
    return tuple(each for each in rows if each != unwanted)


class TestFindingTheSection:
    def test_the_faster_local_builds_section_runs_to_the_next_h2_or_the_end(
        self,
    ):
        assert (
            faster_local_builds_in(
                f"## Local development\n\nRun mise.\n\n{FASTER_LOCAL_BUILDS}"
                "\n## Releasing\n\nTag it.\n"
            )
            == FASTER_LOCAL_BUILDS
        )
        assert (
            faster_local_builds_in(
                f"## Local development\n\n{FASTER_LOCAL_BUILDS}"
            )
            == FASTER_LOCAL_BUILDS
        )

    def test_it_reads_the_subsection_from_its_heading_to_the_next_heading(
        self,
    ):
        assert (
            MeasuredEffect.of(
                contributing(f"{subsection()}\n### Measuring another Mac\n")
            ).text
            == subsection()
        )

    def test_it_fails_when_the_subsection_is_missing(self):
        with pytest.raises(
            AssertionError, match="expected one '### Measured effect', found 0"
        ):
            MeasuredEffect.of(contributing(""))

    def test_it_fails_when_the_subsection_appears_twice(self):
        with pytest.raises(
            AssertionError, match="expected one '### Measured effect', found 2"
        ):
            MeasuredEffect.of(contributing(f"{subsection()}\n{subsection()}"))

    def test_a_deeper_heading_with_the_same_words_is_not_the_subsection(
        self,
    ):
        deeper = f"{subsection()}\n#### Measured effect of the exclusion\n"
        assert MeasuredEffect.of(contributing(deeper)).text == subsection()

    def test_it_fails_when_the_subsection_is_outside_faster_local_builds(
        self,
    ):
        with pytest.raises(
            AssertionError,
            match="'### Measured effect' is not under "
            "'## Faster local builds on macOS'",
        ):
            MeasuredEffect.of(
                f"{contributing('')}\n## Elsewhere\n\n{subsection()}"
            )


class TestReadingTheCitedRecords:
    def test_it_reads_each_label_and_path_item(self):
        assert MeasuredEffect.of(contributing(subsection())).records == {
            HostSettings.NONE: Path("meta/measurements/build_none.json"),
            HostSettings.DEVTOOLS: Path(
                "meta/measurements/build_devtools.json"
            ),
            HostSettings.DEVTOOLS_AND_IDE_EXCLUSION: Path(
                "meta/measurements/build_exclusion.json"
            ),
        }

    def test_it_fails_on_a_label_cited_twice(self):
        records = f"{CITED_RECORDS}- `none`: `meta/measurements/again.json`\n"
        with pytest.raises(AssertionError, match="'none' is cited twice"):
            MeasuredEffect.of(contributing(subsection(records=records)))

    def test_it_fails_on_a_label_that_is_not_a_host_setting(self):
        records = f"{CITED_RECORDS}- `devtool`: `meta/measurements/typo.json`\n"
        with pytest.raises(AssertionError) as failure:
            MeasuredEffect.of(contributing(subsection(records=records)))
        assert str(failure.value) == (
            "'- `devtool`: `meta/measurements/typo.json`' cites 'devtool', "
            "not one of: unspecified, none, devtools, devtools+ide-exclusion"
        )


class TestReadingTheChangeTable:
    def test_it_reads_each_rows_step_subject_and_change(self):
        rows = table(
            "| none → devtools | wall-clock | 309.4 s → 262.0 s |",
            "| none → devtools | syspolicyd | 51.3 s → 12.0 s |",
        )
        assert MeasuredEffect.of(
            contributing(subsection(table=rows))
        ).changes == {
            ("none → devtools", "wall-clock"): "309.4 s → 262.0 s",
            ("none → devtools", "syspolicyd"): "51.3 s → 12.0 s",
        }

    def test_it_strips_the_padding_from_each_cell(self):
        rows = table(
            "|  none → devtools  |   wall-clock |  309.4 s → 262.0 s   |",
            header="|  Step | Subject   |   Change |",
        )
        assert MeasuredEffect.of(
            contributing(subsection(table=rows))
        ).changes == {("none → devtools", "wall-clock"): "309.4 s → 262.0 s"}

    def test_it_fails_when_the_header_is_not_step_subject_change(self):
        rows = table(
            "| none → devtools | wall-clock | 309.4 s → 262.0 s |",
            header="| Step | Process | Change |",
        )
        with pytest.raises(
            AssertionError,
            match=r"the change table's header is \('Step', 'Process', "
            r"'Change'\), not \('Step', 'Subject', 'Change'\)",
        ):
            MeasuredEffect.of(contributing(subsection(table=rows)))

    def test_it_fails_on_a_row_without_three_cells(self):
        rows = table("| none → devtools | 309.4 s → 262.0 s |")
        with pytest.raises(
            AssertionError,
            match=re.escape(
                "'| none → devtools | 309.4 s → 262.0 s |' has 2 cells, not 3"
            ),
        ):
            MeasuredEffect.of(contributing(subsection(table=rows)))

    @pytest.mark.parametrize(
        ("tables", "found"),
        [("", 0), (f"{CHANGE_TABLE}\n{CHANGE_TABLE}", 2)],
        ids=["none", "two"],
    )
    def test_it_fails_without_exactly_one_change_table(self, tables, found):
        with pytest.raises(
            AssertionError, match=f"expected one change table, found {found}"
        ):
            MeasuredEffect.of(contributing(subsection(table=tables)))

    def test_it_fails_on_a_step_and_subject_in_two_rows(self):
        rows = table(
            "| none → devtools | wall-clock | 309.4 s → 262.0 s |",
            "| none → devtools | wall-clock | 309.4 s → 263.0 s |",
        )
        with pytest.raises(
            AssertionError,
            match="'none → devtools' has two rows for 'wall-clock'",
        ):
            MeasuredEffect.of(contributing(subsection(table=rows)))


class TestFindingASubjectsReportLine:
    def test_a_subject_with_no_report_line_is_uncitable(self):
        with pytest.raises(
            UncitableChangeError,
            match="wall-clock: expected one report line, found 0",
        ):
            Citation.of(WALL_CLOCK_BEYOND_NOISE, "conditions match\n")

    def test_a_subject_with_two_report_lines_is_uncitable(self):
        line = "wall-clock: 309.4 s → 262.0 s, -47.4 s (×0.847), beyond noise"
        with pytest.raises(
            UncitableChangeError,
            match="wall-clock: expected one report line, found 2",
        ):
            Citation.of(WALL_CLOCK_BEYOND_NOISE, f"{line}\n{line}\n")

    def test_a_report_line_without_its_noise_verdict_is_uncitable(self):
        line = "wall-clock: 309.4 s → 262.0 s, -47.4 s (×0.847); beyond noise"
        with pytest.raises(UncitableChangeError) as failure:
            Citation.of(WALL_CLOCK_BEYOND_NOISE, f"{line}\n")
        assert str(failure.value) == (
            "wall-clock: '309.4 s → 262.0 s, -47.4 s (×0.847); beyond noise' "
            "does not end with ', beyond noise'; comparison_report's format "
            "has changed"
        )

    def test_a_change_from_idle_without_no_ratio_from_zero_is_uncitable(
        self,
    ):
        line = "syspolicyd: 0.0 s → 3.2 s, +3.2 s (no ratio), beyond noise"
        with pytest.raises(UncitableChangeError) as failure:
            Citation.of(SYSPOLICYD_FROM_IDLE, f"{line}\n")
        assert str(failure.value) == (
            "syspolicyd: '0.0 s → 3.2 s, +3.2 s (no ratio)' does not end with "
            "' (no ratio from zero)'; comparison_report's format has changed"
        )


class TestJudgingACell:
    def test_a_measured_change_is_cited_from_the_first_median_through_the_ratio(
        self,
    ):
        cited = citation(*MEASURED_BEYOND_NOISE)
        assert cited.expected_cell == "309.4 s → 262.0 s, -47.4 s (×0.847)"
        assert cited.miscitations("309.4 s → 262.0 s, -47.4 s (×0.847)") == []

    def test_a_measured_change_with_a_different_figure_is_miscited(self):
        cell = "309.4 s → 263.0 s, -46.4 s (×0.850)"
        assert citation(*MEASURED_BEYOND_NOISE).miscitations(cell) == [
            "wall-clock: expected the cell to start with "
            "'309.4 s → 262.0 s, -47.4 s (×0.847)', found "
            "'309.4 s → 263.0 s, -46.4 s (×0.850)'"
        ]

    def test_a_cell_whose_figure_does_not_start_it_is_miscited(self):
        cell = "10.0 s → 3.2 s, +3.2 s from idle"
        assert citation(*IDLE_BEYOND_NOISE).miscitations(cell) == [
            "syspolicyd: expected the cell to start with "
            "'0.0 s → 3.2 s, +3.2 s', found '10.0 s → 3.2 s, +3.2 s from idle'"
        ]

    def test_a_measured_change_beyond_noise_carries_no_noise_words(self):
        cell = "309.4 s → 262.0 s, -47.4 s (×0.847), beyond noise"
        assert citation(*MEASURED_BEYOND_NOISE).miscitations(cell) == [
            "wall-clock: 'beyond noise' is not allowed in this cell"
        ]

    @pytest.mark.parametrize(
        ("change", "cell"),
        [
            (
                MEASURED_BEYOND_NOISE,
                "309.4 s → 262.0 s, -47.4 s (×0.847) not distinguishable "
                "from noise on the reference host",
            ),
            (
                IDLE_BEYOND_NOISE,
                "0.0 s → 3.2 s, +3.2 s from idle not distinguishable from "
                "noise on the reference host",
            ),
        ],
        ids=["measured", "from-idle"],
    )
    def test_a_change_beyond_noise_saying_not_distinguishable_is_miscited(
        self, change, cell
    ):
        subject = change[1]
        assert citation(*change).miscitations(cell) == [
            f"{subject}: 'not distinguishable from noise' is not allowed in "
            "this cell"
        ]

    @pytest.mark.parametrize(
        ("change", "cell"),
        [
            (
                MEASURED_WITHIN_NOISE,
                "301.0 s → 296.4 s, -4.6 s (×0.985) not distinguishable from "
                "noise on the reference host",
            ),
            (
                IDLE_WITHIN_NOISE,
                "0.0 s → 3.2 s, +3.2 s from idle not distinguishable from "
                "noise on the reference host",
            ),
        ],
        ids=["measured", "from-idle"],
    )
    def test_a_change_within_noise_says_it_is_not_distinguishable(
        self, change, cell
    ):
        cited = citation(*change)
        assert cited.expected_cell == cell
        assert cited.miscitations(cell) == []

    @pytest.mark.parametrize(
        ("change", "cell"),
        [
            (MEASURED_WITHIN_NOISE, "301.0 s → 296.4 s, -4.6 s (×0.985)"),
            (IDLE_WITHIN_NOISE, "0.0 s → 3.2 s, +3.2 s from idle"),
        ],
        ids=["measured", "from-idle"],
    )
    def test_a_change_within_noise_without_the_phrase_is_miscited(
        self, change, cell
    ):
        subject = change[1]
        assert citation(*change).miscitations(cell) == [
            f"{subject}: missing '{INDISTINGUISHABLE}'"
        ]

    @pytest.mark.parametrize("verdict", NOISE_VERDICTS)
    def test_a_change_within_noise_with_another_noise_verdict_is_miscited(
        self, verdict
    ):
        cited = citation(*MEASURED_WITHIN_NOISE)
        assert cited.miscitations(f"{cited.expected_cell}, {verdict}") == [
            f"ide: '{verdict}' is not allowed in this cell"
        ]

    def test_a_change_from_idle_is_cited_through_the_signed_seconds_from_idle(
        self,
    ):
        cited = citation(*IDLE_BEYOND_NOISE)
        assert cited.expected_cell == "0.0 s → 3.2 s, +3.2 s from idle"
        assert cited.miscitations("0.0 s → 3.2 s, +3.2 s from idle") == []

    def test_a_change_from_idle_without_from_idle_is_miscited(self):
        assert citation(*IDLE_BEYOND_NOISE).miscitations(
            "0.0 s → 3.2 s, +3.2 s"
        ) == ["syspolicyd: missing 'from idle'"]

    def test_a_change_from_idle_with_a_different_figure_is_miscited(self):
        cell = "0.0 s → 3.4 s, +3.4 s from idle"
        assert citation(*IDLE_BEYOND_NOISE).miscitations(cell) == [
            "syspolicyd: expected the cell to start with "
            f"'0.0 s → 3.2 s, +3.2 s', found '{cell}'"
        ]

    def test_a_change_from_idle_with_a_ratio_mark_is_miscited(self):
        cell = "0.0 s → 3.2 s, +3.2 s from idle (×∞)"
        assert citation(*IDLE_BEYOND_NOISE).miscitations(cell) == [
            "syspolicyd: '×' is not allowed in this cell"
        ]

    def test_a_change_in_presence_is_cited_with_the_reports_words(self):
        cited = citation(*IN_PRESENCE)
        assert cited.expected_cell == (
            "did not run in any 'none' or 'devtools' run"
        )
        assert cited.miscitations(cited.expected_cell) == []

    def test_a_change_in_presence_with_a_different_figure_is_miscited(self):
        assert citation(*IN_PRESENCE).miscitations("did not run") == [
            "XprotectService: expected the cell to start with "
            "'did not run in any 'none' or 'devtools' run', found 'did not run'"
        ]

    def test_a_change_in_presence_with_a_ratio_mark_is_miscited(self):
        cell = "did not run in any 'none' or 'devtools' run (×1.000)"
        assert citation(*IN_PRESENCE).miscitations(cell) == [
            "XprotectService: '×' is not allowed in this cell"
        ]

    @pytest.mark.parametrize(
        ("words", "forbidden"),
        [
            ("within noise", "within noise"),
            ("beyond noise", "beyond noise"),
            (
                "not distinguishable from noise",
                "not distinguishable from noise",
            ),
            (INDISTINGUISHABLE, "not distinguishable from noise"),
        ],
    )
    def test_a_change_in_presence_with_noise_words_is_miscited(
        self, words, forbidden
    ):
        cited = citation(*IN_PRESENCE)
        assert cited.miscitations(f"{cited.expected_cell}, {words}") == [
            f"XprotectService: '{forbidden}' is not allowed in this cell"
        ]

    @pytest.mark.parametrize(
        ("previous", "subject"),
        [
            (record(wall_clocks=(309.4,)), "wall-clock"),
            (
                record(
                    wall_clocks=(309.4,),
                    process_cpu=[processes(0.0, 100.0, 5.0)],
                ),
                "syspolicyd",
            ),
        ],
        ids=["measured", "from-idle"],
    )
    def test_an_unjudged_change_is_uncitable_naming_its_subject(
        self, previous, subject
    ):
        with pytest.raises(
            UncitableChangeError, match=f"^{subject}: noise is unjudged$"
        ):
            citation(compare_records(previous, WAKING_SYSPOLICYD), subject)

    def test_a_process_tracked_differently_is_uncitable_naming_it(self):
        previous, current = cpu_records(
            [(10.0, 100.0, 5.0)] * 3,
            [(10.0, 100.0, 5.0)] * 3,
            tracked=with_ide_patterns(
                DEFAULT_TRACKED_PROCESSES, ["/MacOS/clion"]
            ),
        )
        with pytest.raises(
            UncitableChangeError,
            match=r"^ide: no citation for TrackedDifferently$",
        ):
            citation(compare_records(previous, current), "ide")

    def test_an_unhandled_kind_of_change_is_uncitable_naming_it(self):
        with pytest.raises(
            UncitableChangeError,
            match=r"^build:cli: no citation for FigureOnOneSide$",
        ):
            Citation.of(FigureOnOneSide("build:cli", 2.0, None), "")

    @pytest.mark.parametrize(
        "change",
        [
            MEASURED_WITHIN_NOISE,
            MEASURED_BEYOND_NOISE,
            IDLE_WITHIN_NOISE,
            IDLE_BEYOND_NOISE,
            IN_PRESENCE,
        ],
        ids=[
            "measured-within-noise",
            "measured-beyond-noise",
            "from-idle-within-noise",
            "from-idle-beyond-noise",
            "in-presence",
        ],
    )
    def test_the_expected_cell_is_itself_a_valid_citation(self, change):
        cited = citation(*change)
        assert cited.miscitations(cited.expected_cell) == []


class TestJudgingTheSteps:
    def test_fully_cited_steps_have_no_miscitations(self):
        assert (
            effect(*FIRST_STEP_ROWS, *SECOND_STEP_ROWS).miscitations(BOTH_STEPS)
            == []
        )

    def test_each_step_is_judged_by_its_own_rows(self):
        second_step_with_first_figures = tuple(
            each.replace(FIRST, SECOND) for each in FIRST_STEP_ROWS
        )
        miscitations = effect(
            *FIRST_STEP_ROWS, *second_step_with_first_figures
        ).miscitations(BOTH_STEPS)
        assert miscitations
        assert all(each.startswith(f"{SECOND} | ") for each in miscitations)
        assert {
            each.removeprefix(f"{SECOND} | ").split(":")[0]
            for each in miscitations
        } == {
            "wall-clock",
            "syspolicyd",
            "XprotectService",
            "ide",
            "fsnotifier",
        }

    def test_a_subject_with_no_row_is_a_miscitation_offering_the_row(self):
        ide = FIRST_STEP_ROWS[3]
        rows = (*without(FIRST_STEP_ROWS, ide), *SECOND_STEP_ROWS)
        miscitations = effect(*rows).miscitations(BOTH_STEPS)
        assert miscitations == [f"{FIRST} | ide: no row; add {ide}"]
        assert effect(*rows, ide).miscitations(BOTH_STEPS) == []

    def test_a_row_for_a_subject_the_comparison_lacks_is_a_miscitation(self):
        extra = row(FIRST, "mds_stores", "1.0 s → 2.0 s, +1.0 s (×2.000)")
        assert effect(*FIRST_STEP_ROWS, *SECOND_STEP_ROWS, extra).miscitations(
            BOTH_STEPS
        ) == [f"{FIRST} | mds_stores: not a subject of the comparison"]

    def test_a_row_under_a_step_no_comparison_covers_is_a_miscitation(self):
        stray = row("none -> devtools", "wall-clock", "309.4 s → 262.0 s")
        assert effect(*FIRST_STEP_ROWS, *SECOND_STEP_ROWS, stray).miscitations(
            BOTH_STEPS
        ) == ["none -> devtools | wall-clock: no comparison covers this step"]

    def test_every_steps_miscitations_are_reported_together(self):
        ide = FIRST_STEP_ROWS[3]
        cell = f"262.0 s → 260.0 s, -2.0 s (×0.992) {INDISTINGUISHABLE}"
        miscitations = effect(
            *without(FIRST_STEP_ROWS, ide),
            *without(SECOND_STEP_ROWS, SECOND_STEP_ROWS[0]),
            row(SECOND, "wall-clock", cell),
        ).miscitations(BOTH_STEPS)
        assert miscitations == [
            f"{FIRST} | ide: no row; add {ide}",
            f"{SECOND} | wall-clock: expected the cell to start with "
            f"'262.0 s → 261.0 s, -1.0 s (×0.996)', found '{cell}'",
        ]

    def test_each_miscitation_names_its_step_and_subject(self):
        miscitations = effect(
            *without(FIRST_STEP_ROWS, FIRST_STEP_ROWS[1]),
            row(FIRST, "syspolicyd", "51.3 s → 13.0 s, -38.3 s (×0.253)"),
            *without(SECOND_STEP_ROWS, SECOND_STEP_ROWS[4]),
            row(
                SECOND,
                "fsnotifier",
                "12.1 s → 0.0 s, -12.1 s (×0.000), beyond noise",
            ),
        ).miscitations(BOTH_STEPS)
        assert [each.split(":")[0] for each in miscitations] == [
            f"{FIRST} | syspolicyd",
            f"{SECOND} | fsnotifier",
        ]

    def test_a_miscited_figure_names_the_expected_figure_and_the_cell(self):
        cell = f"262.0 s → 260.0 s, -2.0 s (×0.992) {INDISTINGUISHABLE}"
        miscitations = effect(
            *FIRST_STEP_ROWS,
            *without(SECOND_STEP_ROWS, SECOND_STEP_ROWS[0]),
            row(SECOND, "wall-clock", cell),
        ).miscitations(BOTH_STEPS)
        assert miscitations == [
            f"{SECOND} | wall-clock: expected the cell to start with "
            f"'262.0 s → 261.0 s, -1.0 s (×0.996)', found '{cell}'"
        ]

    def test_an_uncitable_subject_is_reported_beside_other_miscitations(
        self,
    ):
        previous, current = cpu_records(
            [(10.0, 100.0, 5.0)] * 3,
            [(10.0, 100.0, 5.0)] * 3,
            tracked=with_ide_patterns(
                DEFAULT_TRACKED_PROCESSES, ["/MacOS/clion"]
            ),
        )
        miscited = f"309.4 s → 300.0 s {INDISTINGUISHABLE}"
        rows = (
            row(FIRST, "wall-clock", miscited),
            row(
                FIRST,
                "syspolicyd",
                f"10.0 s → 10.0 s, +0.0 s (×1.000) {INDISTINGUISHABLE}",
            ),
            row(
                FIRST,
                "XprotectService",
                "did not run in any 'none' or 'devtools' run",
            ),
            row(
                FIRST,
                "fsnotifier",
                f"5.0 s → 5.0 s, +0.0 s (×1.000) {INDISTINGUISHABLE}",
            ),
        )
        assert effect(*rows).miscitations(
            [compare_records(previous, current)]
        ) == [
            f"{FIRST} | wall-clock: expected the cell to start with "
            f"'309.4 s → 309.4 s, +0.0 s (×1.000)', found '{miscited}'",
            f"{FIRST} | ide: no citation for TrackedDifferently",
        ]

    def test_the_regeneration_hint_names_each_steps_cited_records(self):
        hint = effect(*FIRST_STEP_ROWS).regeneration_hint
        assert (
            "mise run measure:compare-builds -- "
            "meta/measurements/build_none.json "
            "meta/measurements/build_devtools.json"
        ) in hint
        assert (
            "mise run measure:compare-builds -- "
            "meta/measurements/build_devtools.json "
            "meta/measurements/build_exclusion.json"
        ) in hint

    def test_the_regeneration_hint_leaves_out_a_step_missing_a_record(self):
        records = CITED_RECORDS.replace(
            "- `none`: `meta/measurements/build_none.json`\n", ""
        )
        hint = effect(*FIRST_STEP_ROWS, records=records).regeneration_hint
        assert "build_none.json" not in hint
        assert "meta/measurements/build_exclusion.json" in hint


class TestJudgingTheCitedRecords:
    def test_three_agreeing_condition_records_have_no_miscitations(self):
        assert (
            effect(*FIRST_STEP_ROWS).record_miscitations(CONDITION_RECORDS)
            == []
        )

    @pytest.mark.parametrize(
        ("records", "builds", "cited"),
        [
            (
                CITED_RECORDS.replace(
                    "- `devtools+ide-exclusion`: "
                    "`meta/measurements/build_exclusion.json`\n",
                    "",
                ),
                {
                    HostSettings.NONE: NONE_RECORD,
                    HostSettings.DEVTOOLS: DEVTOOLS_RECORD,
                },
                "none, devtools",
            ),
            (
                f"{CITED_RECORDS}- `unspecified`: "
                "`meta/measurements/build_unspecified.json`\n",
                {
                    **CONDITION_RECORDS,
                    HostSettings.UNSPECIFIED: record(
                        host_settings=HostSettings.UNSPECIFIED
                    ),
                },
                "none, devtools, devtools+ide-exclusion, unspecified",
            ),
        ],
        ids=["missing", "extra"],
    )
    def test_a_missing_or_extra_condition_label_is_a_miscitation(
        self, records, builds, cited
    ):
        assert effect(*FIRST_STEP_ROWS, records=records).record_miscitations(
            builds
        ) == [
            f"the section cites {cited}, not none, devtools, "
            "devtools+ide-exclusion"
        ]

    def test_the_condition_labels_may_be_cited_in_any_order(self):
        first, second, third = CITED_RECORDS.splitlines(keepends=True)
        records = f"{third}{first}{second}"
        assert (
            effect(*FIRST_STEP_ROWS, records=records).record_miscitations(
                CONDITION_RECORDS
            )
            == []
        )

    def test_a_path_outside_the_measurements_folder_is_a_miscitation(self):
        records = CITED_RECORDS.replace(
            "meta/measurements/build_none.json", "meta/build_none.json"
        )
        assert effect(*FIRST_STEP_ROWS, records=records).record_miscitations(
            CONDITION_RECORDS
        ) == ["'none' cites meta/build_none.json, outside meta/measurements"]

    def test_a_record_whose_host_settings_differ_from_its_label_is_miscited(
        self,
    ):
        records = {**CONDITION_RECORDS, HostSettings.NONE: DEVTOOLS_RECORD}
        assert effect(*FIRST_STEP_ROWS).record_miscitations(records) == [
            "'none' cites a record measured with 'devtools'"
        ]

    def test_records_at_different_commits_are_a_miscitation(self):
        elsewhere = condition_record(
            HostSettings.DEVTOOLS_AND_IDE_EXCLUSION,
            (259.0, 261.0, 270.0),
            [(11.5, 250.0, 0.0), (12.5, 255.0, 0.0), (12.0, 260.0, 0.0)],
            commit=CommitMatch.of("0123456789", at_start=True, at_end=True),
        )
        records = {
            **CONDITION_RECORDS,
            HostSettings.DEVTOOLS_AND_IDE_EXCLUSION: elsewhere,
        }
        assert effect(*FIRST_STEP_ROWS).record_miscitations(records) == [
            "the cited records are at different commits: d55cad6d85, 0123456789"
        ]

    def test_a_section_missing_the_commit_prefix_is_a_miscitation(self):
        prose = PROSE.replace("`d55cad6d`", "the measured commit")
        assert effect(*FIRST_STEP_ROWS, prose=prose).record_miscitations(
            CONDITION_RECORDS
        ) == ["the section does not name commit 'd55cad6d'"]

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("hostname", "engywook"),
            ("chip", "Apple M4 Max"),
            ("os_version", "26.3"),
        ],
    )
    def test_a_section_missing_a_host_field_is_a_miscitation(
        self, field, value
    ):
        prose = PROSE.replace(value, "an unnamed one")
        assert effect(*FIRST_STEP_ROWS, prose=prose).record_miscitations(
            CONDITION_RECORDS
        ) == [f"the section does not name the host's {field} '{value}'"]

    def test_a_host_field_with_no_reading_is_a_miscitation_naming_it(self):
        unread_chip = REFERENCE_HOST.model_copy(
            update={"chip": NoReading(argv=("sysctl", "-n", "chip"))}
        )
        unread = condition_record(
            HostSettings.DEVTOOLS,
            (258.0, 262.0, 266.0),
            [(11.0, 294.0, 11.8), (12.0, 296.4, 12.1), (13.0, 299.0, 12.5)],
            host=unread_chip,
        )
        records = {**CONDITION_RECORDS, HostSettings.DEVTOOLS: unread}
        assert effect(*FIRST_STEP_ROWS).record_miscitations(records) == [
            "'devtools' has no reading of the host's chip"
        ]


class TestCheckingTheProse:
    def test_a_section_with_every_required_phrase_misses_none(self):
        assert effect(*FIRST_STEP_ROWS).missing_phrases() == []

    @pytest.mark.parametrize(
        "phrase", ["on top of the exemption", "carry over to other Macs"]
    )
    def test_a_section_missing_a_required_phrase_reports_it(self, phrase):
        prose = PROSE.replace(phrase, "elsewhere")
        assert effect(*FIRST_STEP_ROWS, prose=prose).missing_phrases() == [
            phrase
        ]

    def test_a_required_phrase_wrapped_across_lines_is_found(self):
        prose = (
            "Measured at commit `d55cad6d` on engywook, an Apple M4 Max on\n"
            "macOS 26.3, the IDE exclusion on top of\nthe exemption. The "
            "seconds may not carry\nover to other Macs.\n"
        )
        assert effect(*FIRST_STEP_ROWS, prose=prose).missing_phrases() == []
