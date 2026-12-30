from dataclasses import replace

import pytest

from tasks.shared.baseline_inventory.assembly import (
    AssembledInventory,
    assemble,
)
from tasks.shared.baseline_inventory.figures import (
    NotReportedWall,
    OffThreeCpuRun,
    RunPath,
    figure_text,
)
from tasks.shared.baseline_inventory.index_document import (
    INDEX_FORMAT_VERSION,
    index_document,
)
from tasks.shared.baseline_inventory.job_listings import JobRunFigures
from tasks.shared.baseline_inventory.tests_and_lanes import (
    IdentityInSomeLegs,
    LeafIdentitiesOnOneOs,
)
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FORMAT_VERSION,
    BaselineLane,
    CheckKey,
    InventoryRun,
    LaneKey,
    LaneSource,
    MiseTaskCheck,
    NotRun,
    NotRunReason,
    Pipeline,
    PipelineVenue,
    StepCommandCheck,
    escaped_field,
)
from tasks.shared.ci_timing.figure_gathering import SetLeftOut
from tasks.shared.ci_timing.figures import JobFigure
from tasks.shared.ci_timing.left_out import LeftOutReason
from tasks.shared.ci_timing.record import (
    ExecutedTest,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RunEvent,
    RustCache,
    RustCacheRestore,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.baseline_inventory.assembly_runs import (
    ARM_ONLY_TEST,
    EXPERIMENT_RUN,
    GUARD_RUN,
    HARNESS_RUN,
    LATEST_ONLY_TEST,
    LEFT_OUT_PULL_REQUEST_RUN,
    LEFT_OUT_RUN,
    MACOS_ONLY_TEST,
    MAIN_HEAD,
    MAIN_RUN,
    MISREAD_TEST,
    MISREAD_TEST_AS_READ,
    OLDER_MAIN_RUN,
    PROBE_RUN,
    PULL_REQUEST_HEAD,
    PULL_REQUEST_RUN,
    PUSH_ONLY,
    SECOND_MARKER_COMMIT,
    UBUNTU_ONLY_TEST,
    digest_of,
    inventory_inputs,
    misread_on_ubuntu,
    older_main_run,
    scenario_choices,
    scenario_runs,
    with_the_older_main_run,
)
from tests.unit.tasks.shared.baseline_inventory.check_runs import LICENCES
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    MARKER_COMMIT,
    api_read,
    merged_marker,
    run_ancestry,
    unmerged_marker,
)
from tests.unit.tasks.shared.ci_timing.doubles import HEAD_SHA

UBUNTU = OperatingSystem.UBUNTU
MACOS = OperatingSystem.MACOS
UNIT_TASKS = "test:unit:tasks"
FRONTEND = "test:unit:frontend"
UBUNTU_LEG = "Run unit tests (ubuntu-latest)"
ARM_LEG = "Run unit tests (ubuntu-24.04-arm)"
MACOS_LEG = "Run unit tests (macos-latest)"
HARNESS = "Check measurement harness"


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    return inventory_inputs(
        tmp_path_factory.mktemp("copies"), scenario_choices(), scenario_runs()
    )


@pytest.fixture(scope="module")
def assembled(inputs) -> AssembledInventory:
    return assemble(inputs)


@pytest.fixture(scope="module")
def document(assembled) -> str:
    return index_document(assembled)


@pytest.fixture(scope="module")
def with_a_pull_request_only_lane(tmp_path_factory) -> AssembledInventory:
    return assemble(
        inventory_inputs(
            tmp_path_factory.mktemp("copies"),
            scenario_choices(),
            scenario_runs(frontend=True),
        )
    )


@pytest.fixture(scope="module")
def with_an_older_main_run(tmp_path_factory) -> AssembledInventory:
    return assemble(
        inventory_inputs(
            tmp_path_factory.mktemp("copies"),
            with_the_older_main_run(scenario_choices()),
            (*scenario_runs(), older_main_run()),
        )
    )


@pytest.fixture(scope="module")
def with_legs_that_differ(tmp_path_factory) -> AssembledInventory:
    return assemble(
        inventory_inputs(
            tmp_path_factory.mktemp("copies"),
            scenario_choices(),
            scenario_runs(legs_differ=True),
        )
    )


@pytest.fixture(scope="module")
def with_a_misread_identity(tmp_path_factory) -> AssembledInventory:
    return assemble(
        inventory_inputs(
            tmp_path_factory.mktemp("copies"),
            scenario_choices(misread_identities=[misread_on_ubuntu()]),
            scenario_runs(misread_on_ubuntu=True),
        )
    )


@pytest.fixture(scope="module")
def with_a_harness_on_5_cpus(tmp_path_factory) -> AssembledInventory:
    return assemble(
        inventory_inputs(
            tmp_path_factory.mktemp("copies"),
            scenario_choices(),
            scenario_runs(harness_macos_cpus=5),
        )
    )


def _table(document: str, heading: str) -> list[tuple[str, ...]]:
    lines = document.splitlines()
    position = lines.index(heading) + 1
    rows = []
    while position < len(lines) and not lines[position].startswith("#"):
        line = lines[position]
        if line.startswith("|"):
            rows.append(
                tuple(cell.strip() for cell in line.strip("|").split("|"))
            )
        position += 1
    return rows[2:]


def _headings(document: str, level: int) -> list[str]:
    marker = f"{'#' * level} "
    return [
        line.removeprefix(marker)
        for line in document.splitlines()
        if line.startswith(marker)
    ]


def _code(text: str) -> str:
    return f"`{text}`"


def _shown(text: str) -> str:
    if "|" in text or text.splitlines() != [text]:
        return _code(escaped_field(text))
    return _code(text)


def _test(name: str) -> ExecutedTest:
    return ExecutedTest(pass_label=None, name=f"test_lane.py::{name}")


def _with_index(assembled: AssembledInventory, **changes) -> str:
    return index_document(
        replace(assembled, index=replace(assembled.index, **changes))
    )


class TestTheAssembledInventory:
    def test_the_set_is_listed_in_attempt_order_with_event_and_commit(
        self, assembled
    ):
        assert assembled.inventory.runs == (
            InventoryRun(run=MAIN_RUN, event=RunEvent.PUSH, commit=MAIN_HEAD),
            InventoryRun(
                run=PULL_REQUEST_RUN,
                event=RunEvent.PULL_REQUEST,
                commit=PULL_REQUEST_HEAD,
            ),
        )

    def test_the_runtime_pin_guard_run_is_named(self, assembled):
        assert assembled.inventory.runtime_pin_guard_run == InventoryRun(
            run=GUARD_RUN, event=RunEvent.SCHEDULE, commit=HEAD_SHA
        )

    def test_the_baseline_is_the_main_run_and_its_commit(self, assembled):
        assert assembled.inventory.baseline_main_run == MAIN_RUN
        assert assembled.inventory.baseline_commit == MAIN_HEAD

    def test_each_pipeline_names_its_check_source_run(self, assembled):
        assert [
            (entry.pipeline, entry.check_source)
            for entry in assembled.inventory.pipelines
        ] == [
            (Pipeline.PULL_REQUEST, PULL_REQUEST_RUN),
            (Pipeline.MAIN, MAIN_RUN),
        ]

    def test_each_lane_has_its_baseline_count_and_source(self, assembled):
        assert assembled.inventory.lanes == (
            BaselineLane(
                lane=LaneKey(leaf=UNIT_TASKS, os=UBUNTU),
                baseline_count=3,
                source=MAIN_RUN,
            ),
            BaselineLane(
                lane=LaneKey(leaf=UNIT_TASKS, os=MACOS),
                baseline_count=3,
                source=MAIN_RUN,
            ),
        )
        assert assembled.inventory.lane_sources_beyond_baseline() == ()

    def test_a_pull_request_only_lane_comes_from_the_pull_request_run(
        self, with_a_pull_request_only_lane
    ):
        inventory = with_a_pull_request_only_lane.inventory

        assert inventory.lane_sources_beyond_baseline() == (
            LaneSource(
                run=PULL_REQUEST_RUN,
                lanes=(LaneKey(leaf=FRONTEND, os=UBUNTU),),
            ),
        )
        assert [
            (lane.lane.leaf, lane.baseline_count, lane.source)
            for lane in inventory.lanes
            if lane.lane.leaf == FRONTEND
        ] == [(FRONTEND, 2, PULL_REQUEST_RUN)]

    def test_each_lanes_tests_are_the_identities_its_source_ran(
        self, assembled, inputs
    ):
        for lane in assembled.inventory.lanes:
            record = inputs.copied_runs.records[lane.source]
            ran = {
                test
                for job in record.jobs
                if job.os == Reported(value=lane.lane.os)
                and isinstance(job.lanes, Reported)
                for leg in job.lanes.value
                if leg.leaf == lane.lane.leaf
                and isinstance(leg.identities, Reported)
                for test in leg.identities.value
            }

            assert {
                test.test for test in assembled.inventory.tests_of(lane.lane)
            } == ran

    def test_the_lane_counts_of_each_run_are_its_records(self, assembled):
        assert [
            (
                counts.run,
                counts.commit,
                [
                    (lane.lane.os, [leg.count for leg in lane.legs])
                    for lane in counts.lanes
                ],
            )
            for counts in assembled.index.lane_counts
        ] == [
            (
                MAIN_RUN,
                MAIN_HEAD,
                [(UBUNTU, [Reported(value=3)]), (MACOS, [Reported(value=3)])],
            ),
            (
                PULL_REQUEST_RUN,
                PULL_REQUEST_HEAD,
                [(UBUNTU, [Reported(value=3)]), (MACOS, [Reported(value=3)])],
            ),
        ]

    def test_identities_found_on_one_os_are_listed_per_lane(
        self, with_legs_that_differ
    ):
        assert with_legs_that_differ.index.one_os_identities == (
            LeafIdentitiesOnOneOs(
                leaf=UNIT_TASKS,
                os=UBUNTU,
                tests=(_test(UBUNTU_ONLY_TEST), _test(ARM_ONLY_TEST)),
            ),
            LeafIdentitiesOnOneOs(
                leaf=UNIT_TASKS, os=MACOS, tests=(_test(MACOS_ONLY_TEST),)
            ),
        )

    def test_a_misread_identity_is_one_baseline_test_on_both_oses(
        self, with_a_misread_identity
    ):
        oses = {
            test.test.name: test.oses
            for test in with_a_misread_identity.inventory.tests
            if test.leaf == UNIT_TASKS
        }

        assert oses[f"test_lane.py::{MISREAD_TEST}"] == (UBUNTU, MACOS)
        assert f"test_lane.py::{MISREAD_TEST_AS_READ}" not in oses
        assert with_a_misread_identity.index.one_os_identities == ()

    def test_identities_found_in_only_some_legs_name_those_legs(
        self, with_legs_that_differ
    ):
        lane = LaneKey(leaf=UNIT_TASKS, os=UBUNTU)

        assert with_legs_that_differ.index.identities_in_some_legs == (
            IdentityInSomeLegs(
                lane=lane, test=_test(LATEST_ONLY_TEST), legs=(UBUNTU_LEG,)
            ),
            IdentityInSomeLegs(
                lane=lane, test=_test(ARM_ONLY_TEST), legs=(ARM_LEG,)
            ),
        )

    def test_a_check_only_an_older_run_ran_is_from_another_run(
        self, with_an_older_main_run
    ):
        jobs = with_an_older_main_run.index.jobs[Pipeline.MAIN]

        assert [
            (check.key.text, check.runs, check.jobs)
            for check in jobs.checks_from_other_runs
        ] == [("ubuntu|task|lint:frontend", (OLDER_MAIN_RUN,), ("Check cli",))]

    def test_the_check_keys_are_those_the_jobs_hold(self, assembled):
        assert [check.key.text for check in assembled.inventory.checks] == [
            "macos|task|prerelease:prepare",
            "ubuntu|step|actions/checkout@v4",
            "ubuntu|step|echo%20approved",
            "ubuntu|step|echo%20passed",
            "ubuntu|step|mise%20run%20deny:check%20&&%20cargo%20tree",
            "ubuntu|task|deny:check",
            "ubuntu|task|deps:install:python",
            "ubuntu|task|lint:cli",
            "ubuntu|task|measure:check",
            "ubuntu|task|vendor:guard-pins",
            "ubuntu|task|vendor:open-issues",
            "ubuntu|task|vendor:report",
        ]

    def test_a_check_no_run_ran_is_not_run_with_its_reason(self, assembled):
        [approval] = [
            check
            for check in assembled.inventory.checks
            if check.key.text == "ubuntu|step|echo%20approved"
        ]

        assert approval.not_run == (
            NotRun(
                venue=PipelineVenue(pipeline=Pipeline.PULL_REQUEST),
                job="Approve release",
                step=None,
                reason=NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED,
                condition=None,
                needs=("prerelease",),
            ),
            NotRun(
                venue=PipelineVenue(pipeline=Pipeline.MAIN),
                job="Approve release",
                step=None,
                reason=NotRunReason.CONDITION_NOT_MET,
                condition=PUSH_ONLY,
                needs=(),
            ),
        )

    def test_the_run_left_out_on_5_cpus_has_its_own_section(self, assembled):
        assert list(assembled.index.off_three_cpus) == [5]
        [entry] = assembled.index.off_three_cpus[5]
        assert entry.run == LEFT_OUT_RUN

    def test_an_unjudged_macos_job_of_the_set_on_5_cpus_is_in_its_section(
        self, with_a_harness_on_5_cpus
    ):
        sections = with_a_harness_on_5_cpus.index.off_three_cpus

        assert [entry.run for entry in sections[5]] == [
            MAIN_RUN,
            LEFT_OUT_RUN,
        ]
        [in_the_set, _] = sections[5]
        assert (HARNESS, Reported(value=5)) in [
            (job.name, job.cpu_count) for job in in_the_set.jobs
        ]

    def test_an_unjudged_macos_job_of_the_set_on_5_cpus_is_in_no_3_cpu_spread(
        self, with_a_harness_on_5_cpus
    ):
        [main] = [
            figures
            for figures in with_a_harness_on_5_cpus.index.figures
            if figures.pipeline is Pipeline.MAIN
        ]
        [on_3_cpus] = [
            stratum.figures
            for stratum in main.strata
            if stratum.stratum == Stratum(os=MACOS, cpus=3)
        ]

        assert on_3_cpus.spread_of(JobFigure(HARNESS)) is None
        assert (
            SetLeftOut(
                run=MAIN_RUN,
                figure=JobFigure(HARNESS),
                job=HARNESS,
                reason=LeftOutReason.OFF_THE_STRATUMS_CPU_COUNT,
            )
            in on_3_cpus.left_out
        )


class TestTheIndexCountsMacVmJobs:
    def _document(self, assembled, *mac_vm_jobs: SetLeftOut) -> str:
        return _with_index(
            assembled,
            figures=tuple(
                replace(figures, mac_vm_jobs=mac_vm_jobs)
                if figures.pipeline is Pipeline.PULL_REQUEST
                else figures
                for figures in assembled.index.figures
            ),
        )

    def test_one_line_counts_and_names_them(self, assembled):
        in_a_mac_vm = SetLeftOut(
            run=PULL_REQUEST_RUN,
            figure=None,
            job="Run unit tests (Mac VM)",
            reason=LeftOutReason.RUNS_IN_A_MAC_VM,
        )

        assert (
            "Jobs of pull request left out of every figure because they run "
            "in a VM on the maintainer's Mac: 1 "
            f"({PULL_REQUEST_RUN} Run unit tests (Mac VM))."
        ) in self._document(assembled, in_a_mac_vm).splitlines()

    def test_an_index_without_one_says_nothing(self, assembled, document):
        assert self._document(assembled) == document
        assert "maintainer's Mac" not in document


class TestTheIndexLayout:
    def test_it_opens_with_both_format_versions_and_the_repository(
        self, document
    ):
        assert document.splitlines()[:7] == [
            "# PP-1014 baseline inventory",
            "",
            f"Inventory format version {INVENTORY_FORMAT_VERSION}, index "
            f"format version {INDEX_FORMAT_VERSION}.",
            "",
            "Generated, with the inventory file "
            "`PP-1014-baseline-inventory.json` and its per-leaf test files "
            "under `PP-1014-baseline-inventory/tests/`, by "
            "`mise run measure:baseline-inventory` from the saved copies and "
            "the recorded choices; never edit it by hand. With `--check` the "
            "task confirms that all of them still regenerate.",
            "",
            "Repository: o/r.",
        ]

    def test_its_sections_come_in_order(self, document):
        assert _headings(document, 2) == [
            "Runs",
            "Lanes",
            "Jobs and checks",
            "The scheduled workflow `runtime-pin-guard.yml`",
            "Figures",
            "macOS on 5 CPUs",
        ]

    def test_the_runs_section_lists_the_recorded_choices_in_order(
        self, document
    ):
        runs = document.split("\n## Runs\n")[1].split("\n## ")[0]

        assert _headings(runs, 3) == [
            "Runs in the set",
            "Runs left out",
            "The `runtime-pin-guard.yml` run",
            "Window",
            "Cut-off",
            "Listing slices",
            "First improvement merge",
            "Improvements checked",
            "Experiment, probe and harness runs",
            "Overlaps",
            "Pull-request evidence",
            "Improvement patterns",
            "Ancestry markers",
            "Ancestry",
            "Contract fixes",
            "Contract bugs",
            "Identities misread on the runner",
            "API reads",
            "Busiest hour",
            "Copy digests",
            "Saved evidence digests",
        ]


class TestTheIndexShowsTheInventory:
    def test_every_run_of_the_set_is_shown(self, document, assembled):
        assert _table(document, "### Runs in the set") == [
            (
                run.run,
                str(Pipeline.of(run.event)),
                _code(run.commit),
                time,
            )
            for run, time in zip(
                assembled.inventory.runs,
                ("2026-12-18T10:00:00Z", "2026-12-18T11:00:00Z"),
                strict=True,
            )
        ]

    def test_the_baseline_commit_and_main_run_are_shown(
        self, document, assembled
    ):
        inventory = assembled.inventory

        assert (
            f"Baseline commit: {_code(inventory.baseline_commit)}." in document
        )
        assert (
            f"Baseline `main` run: {inventory.baseline_main_run}." in document
        )

    def test_the_runtime_pin_guard_run_is_shown(self, document, assembled):
        run = assembled.inventory.runtime_pin_guard_run

        assert _table(document, "### The `runtime-pin-guard.yml` run") == [
            (run.run, str(run.event), _code(run.commit))
        ]

    def test_every_lane_is_shown_with_its_count_and_source(
        self, document, assembled
    ):
        inventory = assembled.inventory
        lanes = {lane.lane: lane for lane in inventory.lanes}

        for entry in inventory.pipelines:
            assert _table(document, f"### Lanes run by {entry.pipeline}") == [
                (
                    _code(pipeline_lane.lane.leaf),
                    str(pipeline_lane.lane.os),
                    str(lanes[pipeline_lane.lane].baseline_count),
                    lanes[pipeline_lane.lane].source,
                    "every run",
                )
                for pipeline_lane in entry.lanes
            ]

    def test_a_lane_only_some_runs_ran_names_them(self, with_an_older_main_run):
        rows = _table(
            index_document(with_an_older_main_run),
            f"### Lanes run by {Pipeline.MAIN}",
        )

        assert (
            _code(FRONTEND),
            "ubuntu",
            "2",
            OLDER_MAIN_RUN,
            OLDER_MAIN_RUN,
        ) in rows

    def test_a_lane_one_pipeline_alone_runs_is_named(
        self, with_a_pull_request_only_lane
    ):
        assert _table(
            index_document(with_a_pull_request_only_lane),
            "### Lanes only one pipeline runs",
        ) == [(_code(FRONTEND), "ubuntu", str(Pipeline.PULL_REQUEST))]

    def test_every_lane_source_run_beyond_the_baseline_is_shown(
        self, with_a_pull_request_only_lane
    ):
        inventory = with_a_pull_request_only_lane.inventory

        assert _table(
            index_document(with_a_pull_request_only_lane),
            "### Lane source runs",
        ) == [
            (source.run, _code(lane.leaf), str(lane.os))
            for source in inventory.lane_sources_beyond_baseline()
            for lane in source.lanes
        ]

    def test_the_baseline_is_said_to_source_every_other_lane(
        self, with_an_older_main_run
    ):
        assert (
            f"The baseline `main` run, {MAIN_RUN}, is the lane source run of "
            f"every other lane."
        ) in index_document(with_an_older_main_run)

    def test_no_lane_source_run_beyond_the_baseline_is_said(self, document):
        assert (
            "No lane source run other than the baseline `main` run." in document
        )

    def test_each_pipelines_check_source_run_is_shown(
        self, document, assembled
    ):
        for entry in assembled.inventory.pipelines:
            assert (
                f"Check source run of {entry.pipeline}: {entry.check_source}."
                in document
            )

    def test_every_baseline_check_is_shown_by_its_key(
        self, document, assembled
    ):
        def subject(key: CheckKey) -> str:
            match key.subject:
                case MiseTaskCheck(task=task):
                    return f"task {_shown(task)}"
                case StepCommandCheck(command=command):
                    return f"step {_shown(command)}"

        rows = _table(document, "### Baseline checks")

        assert [row[:5] for row in rows] == [
            (
                str(check.key.os),
                subject(check.key),
                ", ".join(check.pipelines),
                ", ".join(check.scheduled_workflows),
                ", ".join(check.jobs),
            )
            for check in assembled.inventory.checks
        ]
        assert (
            "ubuntu",
            f"step {_code(LICENCES)}",
        ) in [row[:2] for row in rows]

    def test_a_check_not_run_is_shown_with_its_reason(self, document):
        [row] = [
            row
            for row in _table(document, "### Baseline checks")
            if row[1] == f"step {_code('echo approved')}"
        ]

        assert row[5] == (
            f"{Pipeline.PULL_REQUEST}: Approve release, "
            f"{NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED} (needs prerelease); "
            f"{Pipeline.MAIN}: Approve release, "
            f"{NotRunReason.CONDITION_NOT_MET} ({_code(PUSH_ONLY)})"
        )


class TestTheIndexShowsTheRecordedChoices:
    def test_the_runs_left_out_are_shown_with_the_reason_for_each(
        self, document
    ):
        assert _table(document, "### Runs left out") == [
            (LEFT_OUT_RUN, "does-not-qualify"),
            (LEFT_OUT_PULL_REQUEST_RUN, "after-the-cut-off"),
        ]

    def test_the_window_is_shown_with_its_opening_run_and_marker(
        self, document
    ):
        assert (
            f"The window opens with run {MAIN_RUN}, the first to contain "
            f"PP-1045, at 2026-12-18T10:00:00Z." in document
        )

    def test_the_cut_off_is_shown_with_the_listing_time(self, document):
        assert (
            "The cut-off is 2026-12-18T11:00:00Z. The runs were listed at "
            "2026-12-21T09:31:30Z." in document
        )
        assert (
            "Listings read: all-runs-1, main-runs-1. Contending workflows: "
            "`ci-experiment.yml`." in document
        )

    def test_the_improvements_checked_are_shown(self, document):
        assert _table(document, "### Improvements checked") == [
            ("3", "PP-1015", "#260"),
            ("4", "PP-1029", "none"),
        ]

    def test_each_contending_run_is_shown_with_its_kind_and_span(
        self, document
    ):
        assert _table(document, "### Experiment, probe and harness runs") == [
            (
                HARNESS_RUN,
                "harness",
                "2026-12-18T10:00:10Z",
                "2026-12-18T10:00:20Z",
            ),
            (
                PROBE_RUN,
                "probe",
                "2026-12-18T11:00:00Z",
                "2026-12-18T11:05:00Z",
            ),
            (
                EXPERIMENT_RUN,
                "experiment",
                "2026-12-18T10:59:00Z",
                "2026-12-18T11:00:05Z",
            ),
        ]

    def test_a_contending_run_with_no_jobs_is_shown_without_a_span(
        self, inputs
    ):
        evidence = replace(
            inputs.evidence,
            contending_jobs={**inputs.evidence.contending_jobs, PROBE_RUN: ()},
        )

        document = index_document(assemble(replace(inputs, evidence=evidence)))

        assert (PROBE_RUN, "probe", "no jobs", "") in _table(
            document, "### Experiment, probe and harness runs"
        )

    def test_a_time_recorded_off_utc_is_shown_as_recorded(self, inputs):
        document = index_document(
            assemble(
                replace(
                    inputs,
                    choices=scenario_choices(
                        cut_off="2026-12-20T01:00:00+01:00"
                    ),
                )
            )
        )

        assert "The cut-off is 2026-12-20T01:00:00+01:00." in document

    def test_the_first_improvement_merge_is_shown(self, document):
        assert _table(document, "### First improvement merge") == [
            ("PP-1015", _code("d" * 40), "2026-12-21T09:00:00Z")
        ]
        assert (
            "Children checked at 2026-12-21T09:30:00Z: PP-1015, PP-1029."
            in document
        )

    def test_no_improvement_merged_is_shown_with_the_children_checked(
        self, inputs
    ):
        document = index_document(
            assemble(
                replace(
                    inputs,
                    choices=scenario_choices(first_improvement_merge=None),
                )
            )
        )

        assert "No improvement merged." in document
        assert (
            "Children checked at 2026-12-21T09:30:00Z: PP-1015, PP-1029."
            in document
        )

    def test_no_children_checked_is_said(self, inputs):
        document = index_document(
            assemble(
                replace(
                    inputs,
                    choices=scenario_choices(
                        children_checked={
                            "items": [],
                            "improvements": [],
                            "checked_at": "2026-12-21T09:30:00Z",
                        }
                    ),
                )
            )
        )

        assert "Children checked at 2026-12-21T09:30:00Z: none." in document

    def test_each_set_run_is_shown_with_the_runs_that_overlapped_it(
        self, document
    ):
        assert _table(document, "### Overlaps") == [
            (MAIN_RUN, f"{HARNESS_RUN} (harness)"),
            (
                PULL_REQUEST_RUN,
                f"{PROBE_RUN} (probe), {EXPERIMENT_RUN} (experiment)",
            ),
        ]

    def test_a_set_run_no_run_overlapped_is_shown_as_such(self, inputs):
        evidence = replace(
            inputs.evidence,
            contending_jobs={
                run: jobs
                for run, jobs in inputs.evidence.contending_jobs.items()
                if run != HARNESS_RUN
            },
        )
        choices = scenario_choices(
            contending_runs=[
                {"run": PROBE_RUN, "kind": "probe"},
                {"run": EXPERIMENT_RUN, "kind": "experiment"},
            ]
        )

        document = index_document(
            assemble(replace(inputs, choices=choices, evidence=evidence))
        )

        assert (MAIN_RUN, "none") in _table(document, "### Overlaps")

    def test_the_pull_request_evidence_is_shown(self, document):
        assert _table(document, "### Pull-request evidence") == [
            (PULL_REQUEST_RUN, "#250", "PR #250 merged after this run passed"),
            (
                LEFT_OUT_PULL_REQUEST_RUN,
                "#251",
                "PR #251 merged after this run",
            ),
        ]

    def test_an_unmerged_marker_is_shown_with_when_it_was_checked(self, inputs):
        choices = scenario_choices(
            ancestry_markers=[
                merged_marker("PP-1045", SECOND_MARKER_COMMIT),
                unmerged_marker("PP-1033", "2026-12-21T09:35:00Z"),
            ],
            ancestry=[
                run_ancestry(MAIN_RUN, "2026-12-21T09:40:00Z"),
                run_ancestry(PULL_REQUEST_RUN, "2026-12-21T09:41:00Z"),
            ],
            contract_fixes=[],
        )

        document = index_document(assemble(replace(inputs, choices=choices)))

        assert _table(document, "### Ancestry markers") == [
            (
                "PP-1033",
                "not merged by the cut-off, checked 2026-12-21T09:35:00Z",
                "",
                "",
            ),
            (
                "PP-1045",
                "merged",
                _code(SECOND_MARKER_COMMIT),
                "2026-12-10T12:00:00Z",
            ),
        ]

    def test_a_main_run_without_the_marker_merge_is_shown(self, document):
        assert _table(document, "### Ancestry markers") == [
            (
                "PP-1033",
                "merged",
                _code(MARKER_COMMIT),
                "2026-12-18T10:30:00Z",
            ),
            (
                "PP-1045",
                "merged",
                _code(SECOND_MARKER_COMMIT),
                "2026-12-10T12:00:00Z",
            ),
        ]
        assert _table(document, "### Ancestry") == [
            (MAIN_RUN, "2026-12-21T09:40:00Z", "PP-1033", "no"),
            (MAIN_RUN, "2026-12-21T09:40:00Z", "PP-1045", "yes"),
            (PULL_REQUEST_RUN, "2026-12-21T09:41:00Z", "PP-1033", "yes"),
            (PULL_REQUEST_RUN, "2026-12-21T09:41:00Z", "PP-1045", "yes"),
        ]

    def test_the_contract_fixes_are_shown_with_a_bar_escaped(self, document):
        assert _table(document, "### Contract fixes") == [
            (_code(MARKER_COMMIT), LEFT_OUT_RUN, "name the runner"),
            (_code(SECOND_MARKER_COMMIT), LEFT_OUT_RUN, "print the labels"),
            (
                _code(SECOND_MARKER_COMMIT),
                LEFT_OUT_PULL_REQUEST_RUN,
                "print%20the%20CPU%20count%20%7C%20before%20the%20first%20task",
            ),
        ]

    def test_a_summary_with_a_line_break_is_shown_on_one_line(self, tmp_path):
        choices = scenario_choices(
            contract_fixes=[
                {
                    "commit": SECOND_MARKER_COMMIT,
                    "caused_by": LEFT_OUT_RUN,
                    "summary": "print the labels\nbefore the first task",
                }
            ]
        )

        document = index_document(
            assemble(inventory_inputs(tmp_path, choices, scenario_runs()))
        )

        assert _table(document, "### Contract fixes") == [
            (
                _code(SECOND_MARKER_COMMIT),
                LEFT_OUT_RUN,
                "print%20the%20labels%0Abefore%20the%20first%20task",
            ),
        ]

    def test_the_contract_bugs_are_shown(self, document):
        summary = "the runner summary counts a rerun twice"

        assert _table(document, "### Contract bugs") == [
            ("PP-1062", MAIN_RUN, _code(UNIT_TASKS), "ubuntu", summary),
            ("PP-1061", PULL_REQUEST_RUN, _code(UNIT_TASKS), "ubuntu", summary),
            ("PP-1049", PULL_REQUEST_RUN, _code(UNIT_TASKS), "macos", summary),
            ("PP-1050", PULL_REQUEST_RUN, _code(UNIT_TASKS), "macos", summary),
        ]

    def test_each_misread_identity_is_shown_with_its_cause(
        self, with_a_misread_identity
    ):
        assert _table(
            index_document(with_a_misread_identity),
            "### Identities misread on the runner",
        ) == [
            (
                MAIN_RUN,
                _code(UNIT_TASKS),
                "ubuntu",
                _code(f"test_lane.py::{MISREAD_TEST_AS_READ}"),
                _code(f"test_lane.py::{MISREAD_TEST}"),
                "the log split a character across two decoded chunks",
            )
        ]

    def test_no_misread_identity_is_said(self, document):
        assert "### Identities misread on the runner\n\nNone.\n" in document

    def test_each_api_read_is_shown_with_its_span_count_and_fetch(
        self, document
    ):
        assert _table(document, "### API reads") == [
            (
                "2026-12-21T09:30:00Z",
                "2026-12-21T09:30:20Z",
                _code(
                    "listing all-runs-1 repos/atomic/accelerator/actions/runs"
                    "?created=2026-11-18..2026-12-21&per_page=100"
                ),
                "succeeded",
                "3",
                "pages",
                "",
                "",
            ),
            (
                "2026-12-21T09:31:00Z",
                "2026-12-21T09:31:30Z",
                _code(
                    "listing main-runs-1 repos/atomic/accelerator/actions/"
                    "workflows/main.yml/runs?created=2026-12-01..2026-12-21"
                    "&per_page=100"
                ),
                "succeeded",
                "2",
                "pages",
                "",
                "",
            ),
            (
                "2026-12-21T09:32:00Z",
                "2026-12-21T09:32:05Z",
                _code("measure:ci-run 103/1"),
                "failed",
                "2",
                "tool",
                "103/1",
                "HTTP 410: the logs have expired",
            ),
            (
                "2026-12-21T09:32:00Z",
                "2026-12-21T09:33:00Z",
                _code(f"measure:ci-run {MAIN_RUN}"),
                "succeeded",
                "30",
                "tool",
                MAIN_RUN,
                "",
            ),
        ]

    def test_code_holding_backticks_is_fenced_by_a_longer_run(self, inputs):
        request = "repos/atomic/accelerator/actions/runs?q=`main`"
        document = index_document(
            assemble(
                replace(
                    inputs,
                    choices=scenario_choices(api_reads=[api_read(request)]),
                )
            )
        )

        assert [row[2] for row in _table(document, "### API reads")] == [
            f"`` {request} ``"
        ]

    def test_each_listing_slice_is_shown_with_its_scope_dates_and_read(
        self, document
    ):
        assert _table(document, "### Listing slices") == [
            (
                "all-runs-1",
                "every workflow",
                "2026-11-18..2026-12-21",
                "2026-12-21T09:30:20Z",
            ),
            (
                "main-runs-1",
                _code("main.yml"),
                "2026-12-01..2026-12-21",
                "2026-12-21T09:31:30Z",
            ),
        ]

    def test_each_pull_request_run_is_shown_with_the_patterns_checked(
        self, document
    ):
        assert _table(document, "### Improvement patterns") == [
            (PULL_REQUEST_RUN, "#250", "`PP-1015`, `[3]`, `PP-1029`, `[4]`"),
        ]

    def test_the_busiest_hour_is_shown_with_its_requests(self, document):
        assert (
            "The busiest hour, from 2026-12-21T09:30:20Z, holds 37 requests "
            "of the 1,000 allowed." in document
        )

    def test_no_reads_have_no_busiest_hour(self, inputs):
        document = index_document(
            assemble(replace(inputs, choices=scenario_choices(api_reads=[])))
        )

        assert "No API reads were made." in document

    def test_each_saved_evidence_file_is_shown_with_its_digest(
        self, document, inputs
    ):
        rows = _table(document, "### Saved evidence digests")

        assert [row[0] for row in rows] == sorted(
            file.path.as_posix() for file in inputs.evidence.files
        )
        assert set(rows) == {
            (file.path.as_posix(), _code(file.digest))
            for file in inputs.evidence.files
        }

    def test_every_run_named_has_its_copy_digest(self, document):
        assert _table(document, "### Copy digests") == [
            (run, _code(digest_of(run)))
            for run in (
                MAIN_RUN,
                PULL_REQUEST_RUN,
                LEFT_OUT_RUN,
                LEFT_OUT_PULL_REQUEST_RUN,
                GUARD_RUN,
            )
        ]


class TestTheIndexShowsTheLanesInDetail:
    def test_tests_are_summarised_per_lane_without_references(
        self, document, assembled
    ):
        inventory = assembled.inventory

        assert _table(document, "### Tests per lane") == [
            (_code(lane.lane.leaf), str(lane.lane.os), str(lane.baseline_count))
            for lane in inventory.lanes
        ]
        assert not any(
            sourced.reference.text in document
            for sourced in inventory.references()
        )

    def test_each_leg_of_each_run_is_shown_with_its_count_and_bugs(
        self, document
    ):
        def leg(run, head, os, job, bugs):
            return (
                run,
                _code(head),
                _code(UNIT_TASKS),
                os,
                job,
                "3",
                "3",
                "3",
                bugs,
            )

        assert _table(document, "### Lane counts per run") == [
            leg(MAIN_RUN, MAIN_HEAD, "ubuntu", UBUNTU_LEG, "PP-1062"),
            leg(MAIN_RUN, MAIN_HEAD, "macos", MACOS_LEG, ""),
            leg(
                PULL_REQUEST_RUN,
                PULL_REQUEST_HEAD,
                "ubuntu",
                UBUNTU_LEG,
                "PP-1061",
            ),
            leg(
                PULL_REQUEST_RUN,
                PULL_REQUEST_HEAD,
                "macos",
                MACOS_LEG,
                "PP-1049, PP-1050",
            ),
        ]

    def test_a_leg_count_not_reported_shows_why(self, assembled):
        [counts, *rest] = assembled.index.lane_counts
        [lane, *lanes] = counts.lanes
        [leg] = lane.legs
        unreported = NotReported(reason=NotReportedReason.NO_RUNNER_SUMMARY)
        not_reported = replace(
            leg,
            count=unreported,
            runner_count=unreported,
            identity_count=unreported,
        )
        document = _with_index(
            assembled,
            lane_counts=(
                replace(
                    counts, lanes=(replace(lane, legs=(not_reported,)), *lanes)
                ),
                *rest,
            ),
        )

        shown = f"not reported ({NotReportedReason.NO_RUNNER_SUMMARY})"
        assert _table(document, "### Lane counts per run")[0][5:8] == (
            shown,
            shown,
            shown,
        )

    def test_identities_found_on_one_os_are_listed(self, with_legs_that_differ):
        assert _table(
            index_document(with_legs_that_differ),
            "### Identities found on one OS only",
        ) == [
            (
                _code(UNIT_TASKS),
                "ubuntu",
                _code(f"test_lane.py::{UBUNTU_ONLY_TEST}"),
            ),
            (
                _code(UNIT_TASKS),
                "ubuntu",
                _code(f"test_lane.py::{ARM_ONLY_TEST}"),
            ),
            (
                _code(UNIT_TASKS),
                "macos",
                _code(f"test_lane.py::{MACOS_ONLY_TEST}"),
            ),
        ]

    def test_identities_found_in_only_some_legs_are_listed(
        self, with_legs_that_differ
    ):
        assert _table(
            index_document(with_legs_that_differ),
            "### Identities found in only some legs",
        ) == [
            (
                _code(UNIT_TASKS),
                "ubuntu",
                _code(f"test_lane.py::{LATEST_ONLY_TEST}"),
                UBUNTU_LEG,
            ),
            (
                _code(UNIT_TASKS),
                "ubuntu",
                _code(f"test_lane.py::{ARM_ONLY_TEST}"),
                ARM_LEG,
            ),
        ]

    def test_an_identity_with_a_pass_label_shows_it(self, assembled):
        document = _with_index(
            assembled,
            one_os_identities=(
                LeafIdentitiesOnOneOs(
                    leaf=UNIT_TASKS,
                    os=UBUNTU,
                    tests=(ExecutedTest(pass_label="second", name="a test"),),
                ),
            ),
        )

        assert _table(document, "### Identities found on one OS only") == [
            (_code(UNIT_TASKS), "ubuntu", _code("[second] a test"))
        ]


class TestTheIndexShowsTheJobs:
    def test_each_job_is_shown_per_run_with_its_cpus_and_cache(self, document):
        rows = _table(document, f"#### Jobs of {Pipeline.MAIN}")

        assert (
            "Check cli",
            "ubuntu",
            MAIN_RUN,
            "4",
            "not reported (the job's log shows no rust-cache restore or save)",
        ) in rows

    def test_a_jobs_runs_are_shown_in_attempt_order(
        self, with_an_older_main_run
    ):
        rows = _table(
            index_document(with_an_older_main_run),
            f"#### Jobs of {Pipeline.MAIN}",
        )

        assert [row[2] for row in rows if row[0] == "Check cli"] == [
            OLDER_MAIN_RUN,
            MAIN_RUN,
        ]

    def test_a_jobs_rust_cache_shows_each_restore_and_the_save(self, assembled):
        jobs = assembled.index.jobs[Pipeline.MAIN]
        [check_cli, *listings] = jobs.listings
        cached = JobRunFigures(
            run=MAIN_RUN,
            cpu_count=Reported(value=4),
            rust_cache=Reported(
                value=RustCache(
                    restores=(
                        RustCacheRestore(
                            key="v0-cli", restored_from=None, full_match=False
                        ),
                        RustCacheRestore(
                            key="v0-deny",
                            restored_from="v0-deny",
                            full_match=True,
                        ),
                        RustCacheRestore(
                            key="v0-lint",
                            restored_from="v0-",
                            full_match=False,
                        ),
                    ),
                    saved=True,
                )
            ),
        )
        uncached = replace(
            cached,
            rust_cache=Reported(value=RustCache(restores=(), saved=False)),
        )
        document = _with_index(
            assembled,
            jobs={
                **assembled.index.jobs,
                Pipeline.MAIN: replace(
                    jobs,
                    listings=(
                        replace(check_cli, runs=(cached,)),
                        replace(listings[0], runs=(uncached,)),
                        *listings[1:],
                    ),
                ),
            },
        )

        rows = _table(document, f"#### Jobs of {Pipeline.MAIN}")
        assert [row[4] for row in rows[:2]] == [
            "`v0-cli` not restored; "
            "`v0-deny` restored from `v0-deny` (full match); "
            "`v0-lint` restored from `v0-` (partial match); saved",
            "not saved",
        ]

    def test_a_task_run_as_a_dependency_is_marked(self, document):
        rows = _table(document, f"#### Steps of {Pipeline.MAIN}")

        assert (
            "Check cli",
            "Run cli checks",
            _code("mise run cli:check"),
            f"{_code('deps:install:python')} (as a dependency), "
            f"{_code('lint:cli')} (as a dependency)",
            "",
        ) in rows
        assert (
            "Check cli",
            "Check licences",
            _code(LICENCES),
            _code("deny:check"),
            _code(LICENCES),
        ) in rows

    def test_a_step_with_no_command_shows_why(self, document):
        rows = _table(document, f"#### Steps of {Pipeline.MAIN}")

        assert (
            "Check cli",
            "Set up job",
            "not reported (GitHub supplies the step; the workflow has none)",
            "",
            "",
        ) in rows

    def test_each_job_not_run_is_shown_with_its_reason(self, document):
        assert _table(document, f"#### Jobs not run in {Pipeline.MAIN}") == [
            (
                "Approve release",
                str(NotRunReason.CONDITION_NOT_MET),
                _code(PUSH_ONLY),
                "",
            )
        ]

    def test_a_check_from_another_run_is_shown_with_that_run(
        self, with_an_older_main_run
    ):
        assert _table(
            index_document(with_an_older_main_run),
            f"#### Checks from other runs of {Pipeline.MAIN}",
        ) == [("ubuntu", f"task {_code('lint:frontend')}", "9/1", "Check cli")]

    def test_the_scheduled_workflow_is_shown_with_what_it_did_not_run(
        self, document
    ):
        assert (
            f"Run: {GUARD_RUN}."
            in document.split(
                "## The scheduled workflow `runtime-pin-guard.yml`"
            )[1]
        )
        assert _table(
            document,
            "### Jobs and steps not run in `runtime-pin-guard.yml`",
        ) == [
            (
                "Report",
                "",
                str(NotRunReason.CONDITION_NOT_MET),
                _code("failure()"),
                "",
            ),
            (
                "Guard vendored runtime pins",
                "Open finding issues",
                str(NotRunReason.CONDITION_NOT_MET),
                _code("steps.guard.outputs.findings != '0'"),
                "",
            ),
        ]


def _stratum_name(stratum) -> str:
    if stratum.cpus is None:
        return str(stratum.os)
    return f"{stratum.os} on {stratum.cpus} CPUs"


class TestTheIndexShowsTheFigures:
    def test_each_stratum_shows_its_spreads_and_queue(
        self, document, assembled
    ):
        for figures in assembled.index.figures:
            for stratum in figures.strata:
                where = (
                    f"{figures.pipeline}, stratum "
                    f"{_stratum_name(stratum.stratum)}"
                )

                assert _table(document, f"### {where}") == [
                    (
                        _code(str(figure)),
                        str(figure.unit),
                        figure_text(spread.median),
                        figure_text(spread.minimum),
                        figure_text(spread.maximum),
                        str(spread.values),
                    )
                    for figure, spread in stratum.figures.spreads
                ]
                assert _table(document, f"#### Queue of {where}") == [
                    (
                        queue.job,
                        figure_text(queue.spread.median),
                        figure_text(queue.spread.minimum),
                        figure_text(queue.spread.maximum),
                        str(queue.spread.values),
                    )
                    for queue in stratum.queue
                ]

    def test_each_stratum_shows_what_it_left_out_and_why(
        self, with_an_older_main_run
    ):
        did_not_complete = "the job did not complete"

        assert _table(
            index_document(with_an_older_main_run),
            f"#### Left out of {Pipeline.MAIN}, stratum ubuntu",
        ) == [
            (
                OLDER_MAIN_RUN,
                _code("job:Approve release"),
                "Approve release",
                did_not_complete,
            ),
            (
                MAIN_RUN,
                _code("job:Approve release"),
                "Approve release",
                did_not_complete,
            ),
            (
                OLDER_MAIN_RUN,
                _code("task:Check cli/lint:frontend"),
                "Check cli",
                "the run does not report the value: not reported (mise "
                "printed no Finished in line for the task)",
            ),
            (OLDER_MAIN_RUN, "queue", "Approve release", did_not_complete),
            (MAIN_RUN, "queue", "Approve release", did_not_complete),
        ]

    def test_an_entry_left_out_for_no_job_leaves_the_job_blank(self, assembled):
        [pull_request, *figures] = assembled.index.figures
        [ubuntu, *strata] = pull_request.strata
        [left_out, *_] = ubuntu.queue_left_out
        no_job = replace(left_out, job=None)
        document = _with_index(
            assembled,
            figures=(
                replace(
                    pull_request,
                    strata=(
                        replace(ubuntu, queue_left_out=(no_job,)),
                        *strata,
                    ),
                ),
                *figures,
            ),
        )

        assert _table(
            document,
            f"#### Left out of {Pipeline.PULL_REQUEST}, stratum ubuntu",
        )[-1] == (left_out.run, "queue", "", str(left_out.reason))

    def test_the_ubuntu_stratum_says_arm_jobs_join_it(self, document):
        assert (
            "Jobs on `ubuntu-24.04-arm` runners are read as ubuntu and join "
            "this stratum." in document
        )

    def test_the_critical_path_is_shown_under_the_macos_heading(self, document):
        section = document.split(
            f"### {Pipeline.MAIN}, stratum macos on 3 CPUs"
        )[1]

        assert document.count(f"#### Critical path of {Pipeline.MAIN}") == 1
        assert _table(section, f"#### Critical path of {Pipeline.MAIN}") == [
            (
                MAIN_RUN,
                "Check cli → CI passed → Create prerelease",
                "60",
                "0",
                "0",
            )
        ]
        assert _table(
            section, f"#### Critical-path spreads of {Pipeline.MAIN}"
        ) == [
            ("path execution", "60", "60", "60", "1"),
            ("runner queue", "0", "0", "0", "1"),
            ("release-lock wait", "0", "0", "0", "1"),
            ("wall time to the published prerelease", "10", "10", "10", "1"),
        ]

    def test_a_pull_request_wall_is_to_ci_passed(self, document):
        rows = _table(
            document, f"#### Critical-path spreads of {Pipeline.PULL_REQUEST}"
        )

        assert ("wall time to CI passed", "10", "10", "10", "1") in rows

    def test_a_path_and_wall_not_reported_show_why(self, assembled):
        reason = NotReportedReason.PATH_JOB_DID_NOT_SUCCEED
        [pull_request, *figures] = assembled.index.figures
        section = replace(
            pull_request.critical_path,
            paths=(RunPath(PULL_REQUEST_RUN, NotReported(reason=reason)),),
            walls_not_reported=(NotReportedWall(PULL_REQUEST_RUN, reason),),
        )
        document = _with_index(
            assembled,
            figures=(
                replace(pull_request, critical_path=section),
                *figures,
            ),
        )

        shown = f"not reported ({reason})"
        assert _table(
            document, f"#### Critical path of {Pipeline.PULL_REQUEST}"
        ) == [(PULL_REQUEST_RUN, shown, "", "", "")]
        assert _table(
            document, f"#### Walls not reported of {Pipeline.PULL_REQUEST}"
        ) == [(PULL_REQUEST_RUN, shown)]

    def test_the_5_cpu_section_lists_the_run_left_out(self, document):
        assert _table(document, "## macOS on 5 CPUs") == [
            (LEFT_OUT_RUN, MACOS_LEG, "5", "0", "10"),
            (LEFT_OUT_RUN, "Create prerelease", "3", "0", "10"),
        ]
        assert _table(document, "### Critical paths on 5 CPUs") == [
            (
                LEFT_OUT_RUN,
                "Check cli → CI passed → Create prerelease",
                "60",
                "0",
                "0",
                "10",
            )
        ]

    def test_a_run_off_3_cpus_shows_the_wall_its_kind_has(
        self, assembled, inputs
    ):
        [left_out] = assembled.index.off_three_cpus[5]
        pull_request = inputs.copied_runs.records[
            PULL_REQUEST_RUN
        ].critical_path
        workflow = inputs.copied_runs.records[GUARD_RUN].critical_path
        document = _with_index(
            assembled,
            off_three_cpus={
                5: (
                    replace(left_out, critical_path=pull_request),
                    OffThreeCpuRun(
                        run=GUARD_RUN, jobs=(), critical_path=workflow
                    ),
                )
            },
        )

        assert [
            (row[0], row[-1])
            for row in _table(document, "### Critical paths on 5 CPUs")
        ] == [(LEFT_OUT_RUN, "10"), (GUARD_RUN, "")]


def _reversed(mapping):
    return dict(reversed(list(mapping.items())))


class TestTheIndexIsByteStable:
    def test_rendering_twice_gives_the_same_bytes(self, assembled, document):
        assert index_document(assembled) == document

    def test_permuted_choices_and_records_give_the_same_bytes(
        self, inputs, document
    ):
        choices = inputs.choices
        permuted = replace(
            inputs,
            choices=choices.model_copy(
                update={
                    "the_set": tuple(reversed(choices.the_set)),
                    "runs_left_out": tuple(reversed(choices.runs_left_out)),
                    "api_reads": tuple(reversed(choices.api_reads)),
                    "pull_request_evidence": tuple(
                        reversed(choices.pull_request_evidence)
                    ),
                    "contract_fixes": tuple(reversed(choices.contract_fixes)),
                    "contract_bugs": tuple(reversed(choices.contract_bugs)),
                    "ancestry_markers": tuple(
                        reversed(choices.ancestry_markers)
                    ),
                    "ancestry": tuple(
                        ancestry.model_copy(
                            update={
                                "contains": tuple(reversed(ancestry.contains))
                            }
                        )
                        for ancestry in reversed(choices.ancestry)
                    ),
                    "contending_runs": tuple(reversed(choices.contending_runs)),
                    "listing": choices.listing.model_copy(
                        update={
                            "files": tuple(reversed(choices.listing.files)),
                            "contending_workflows": tuple(
                                reversed(choices.listing.contending_workflows)
                            ),
                        }
                    ),
                    "children_checked": choices.children_checked.model_copy(
                        update={
                            "items": tuple(
                                reversed(choices.children_checked.items)
                            ),
                            "improvements": tuple(
                                reversed(choices.children_checked.improvements)
                            ),
                        }
                    ),
                }
            ),
            copied_runs=replace(
                inputs.copied_runs,
                records=_reversed(inputs.copied_runs.records),
                set_jobs=_reversed(inputs.copied_runs.set_jobs),
                workflow_texts=_reversed(inputs.copied_runs.workflow_texts),
            ),
            evidence=replace(
                inputs.evidence,
                contending_jobs=_reversed(inputs.evidence.contending_jobs),
            ),
            copy_digests=_reversed(inputs.copy_digests),
        )

        assert index_document(assemble(permuted)) == document
