import pytest

from tasks.shared.baseline_inventory.choices import ContractBug
from tasks.shared.baseline_inventory.errors import (
    LaneCountMismatchError,
    LaneIdentitiesNotReportedError,
)
from tasks.shared.baseline_inventory.tests_and_lanes import (
    IdentityInSomeLegs,
    LeafIdentitiesOnOneOs,
    LegCount,
    RunLaneCount,
    RunLaneCounts,
    baseline_lanes,
    baseline_tests,
    identities_in_some_legs,
    lane_counts_by_run,
    one_os_identities,
    pipeline_lanes,
    pipeline_only_lanes,
    refuse_unvouched_lanes,
)
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineInventory,
    BaselineLane,
    BaselineTest,
    InventoryRun,
    LaneKey,
    Pipeline,
    PipelineInventory,
    PipelineLane,
    SourcedReference,
    TestReference,
    attempt_id_of,
)
from tasks.shared.ci_timing.errors import JobLanesNotReportedError
from tasks.shared.ci_timing.record import (
    ExecutedTest,
    JobConclusion,
    NotReported,
    NotReportedReason,
    Reported,
    RunEvent,
)
from tests.unit.tasks.shared.baseline_inventory.set_records import (
    MACOS,
    UBUNTU,
    executed_tests,
    job,
    lane,
    main_run,
    pull_request_run,
    unreported,
)
from tests.unit.tasks.shared.ci_timing.doubles import job_record

UNIT = "test:unit:tasks"
DOCKER = "test:e2e:visualiser:docker"
FRONTEND = "test:unit:frontend"


def _key(leaf: str, os) -> LaneKey:
    return LaneKey(leaf=leaf, os=os)


def _test(name: str) -> ExecutedTest:
    return ExecutedTest(pass_label=None, name=name)


def _sourced(leaf: str, os, name: str, run: str) -> SourcedReference:
    return SourcedReference(
        reference=TestReference(leaf=leaf, os=os, test=_test(name)), run=run
    )


def _inventory_of(lane_sources) -> BaselineInventory:
    runs = {attempt_id_of(run): run for run in lane_sources.values()}
    baseline = next(iter(runs))
    return BaselineInventory(
        baseline_commit=runs[baseline].head_sha,
        baseline_main_run=baseline,
        runs=tuple(
            InventoryRun(run=attempt, event=run.event, commit=run.head_sha)
            for attempt, run in runs.items()
        ),
        runtime_pin_guard_run=InventoryRun(
            run="9/1", event=RunEvent.SCHEDULE, commit=runs[baseline].head_sha
        ),
        tests=baseline_tests(lane_sources),
        lanes=baseline_lanes(lane_sources),
        pipelines=tuple(
            PipelineInventory(
                pipeline=pipeline, check_source=baseline, lanes=()
            )
            for pipeline in Pipeline
        ),
        checks=(),
    )


def _unit_tests_on_both_oses():
    return main_run(
        1,
        job("Unit (ubuntu)", lane(UNIT, "a", "b"), os=UBUNTU, job_id=1),
        job("Unit (macos)", lane(UNIT, "a", "b", "m"), os=MACOS, job_id=2),
    )


def _frontend_on_two_ubuntu_legs():
    return main_run(
        1,
        job("Frontend (x64)", lane(FRONTEND, "a", "b"), job_id=1),
        job("Frontend (arm)", lane(FRONTEND, "b", "c", "d"), job_id=2),
    )


class TestBaselineTests:
    def test_a_test_on_both_oses_is_one_entry_with_two_references(self):
        source = _unit_tests_on_both_oses()

        lane_sources = {_key(UNIT, UBUNTU): source, _key(UNIT, MACOS): source}

        entries = baseline_tests(lane_sources)

        assert entries[0] == BaselineTest(
            leaf=UNIT, test=_test("a"), oses=(UBUNTU, MACOS)
        )
        assert _inventory_of(lane_sources).references()[:2] == (
            _sourced(UNIT, UBUNTU, "a", "1/1"),
            _sourced(UNIT, MACOS, "a", "1/1"),
        )

    def test_a_lane_on_one_os_gives_single_os_entries(self):
        source = main_run(1, job("Docker", lane(DOCKER, "x", "y")))

        entries = baseline_tests({_key(DOCKER, UBUNTU): source})

        assert [(entry.test.name, entry.oses) for entry in entries] == [
            ("x", (UBUNTU,)),
            ("y", (UBUNTU,)),
        ]

    def test_every_reference_records_the_run_its_lane_comes_from(self):
        baseline = main_run(1, job("Unit", lane(UNIT, "a")))
        pull_request = pull_request_run(2, job("Docker", lane(DOCKER, "x")))

        lane_sources = {
            _key(UNIT, UBUNTU): baseline,
            _key(DOCKER, UBUNTU): pull_request,
        }

        entries = baseline_tests(lane_sources)

        assert [entry.oses for entry in entries] == [(UBUNTU,), (UBUNTU,)]
        assert _inventory_of(lane_sources).references() == (
            _sourced(DOCKER, UBUNTU, "x", "2/1"),
            _sourced(UNIT, UBUNTU, "a", "1/1"),
        )

    def test_tests_are_ordered_by_leaf_then_pass_label_then_name(self):
        labelled = lane(UNIT, "b").model_copy(
            update={
                "identities": Reported(
                    value=(
                        ExecutedTest(pass_label="second", name="a"),
                        ExecutedTest(pass_label=None, name="b"),
                        ExecutedTest(pass_label="first", name="z"),
                    )
                ),
                "count": Reported(value=3),
                "runner_reported_run": Reported(value=3),
            }
        )
        source = main_run(1, job("Unit", labelled))

        entries = baseline_tests({_key(UNIT, UBUNTU): source})

        assert [entry.test for entry in entries] == [
            ExecutedTest(pass_label=None, name="b"),
            ExecutedTest(pass_label="first", name="z"),
            ExecutedTest(pass_label="second", name="a"),
        ]


class TestBaselineLanes:
    def test_each_lanes_count_is_its_references_and_names_its_source(self):
        source = _unit_tests_on_both_oses()
        lane_sources = {_key(UNIT, UBUNTU): source, _key(UNIT, MACOS): source}

        lanes = baseline_lanes(lane_sources)

        assert lanes == (
            BaselineLane(
                lane=_key(UNIT, UBUNTU), baseline_count=2, source="1/1"
            ),
            BaselineLane(
                lane=_key(UNIT, MACOS), baseline_count=3, source="1/1"
            ),
        )
        references = [
            sourced.reference
            for sourced in _inventory_of(lane_sources).references()
        ]
        for listed in lanes:
            assert listed.baseline_count == sum(
                reference.os == listed.lane.os for reference in references
            )

    def test_legs_sharing_a_leaf_and_os_count_the_union_of_their_tests(
        self,
    ):
        lanes = baseline_lanes(
            {_key(FRONTEND, UBUNTU): _frontend_on_two_ubuntu_legs()}
        )

        assert lanes == (
            BaselineLane(
                lane=_key(FRONTEND, UBUNTU), baseline_count=4, source="1/1"
            ),
        )


class TestTheIdentitiesOfSomeLegsOrOses:
    def test_identities_found_on_one_os_are_listed_per_leaf(self):
        source = _unit_tests_on_both_oses()
        docker = main_run(2, job("Docker", lane(DOCKER, "x")))

        assert one_os_identities(
            {
                _key(UNIT, UBUNTU): source,
                _key(UNIT, MACOS): source,
                _key(DOCKER, UBUNTU): docker,
            }
        ) == (
            LeafIdentitiesOnOneOs(
                leaf=UNIT, os=MACOS, tests=executed_tests("m")
            ),
        )

    def test_identities_found_in_only_some_legs_are_listed_with_them(self):
        assert identities_in_some_legs(
            {_key(FRONTEND, UBUNTU): _frontend_on_two_ubuntu_legs()}
        ) == (
            IdentityInSomeLegs(
                lane=_key(FRONTEND, UBUNTU),
                test=_test("a"),
                legs=("Frontend (x64)",),
            ),
            IdentityInSomeLegs(
                lane=_key(FRONTEND, UBUNTU),
                test=_test("c"),
                legs=("Frontend (arm)",),
            ),
            IdentityInSomeLegs(
                lane=_key(FRONTEND, UBUNTU),
                test=_test("d"),
                legs=("Frontend (arm)",),
            ),
        )


class TestTheLanesEachPipelineRuns:
    def test_a_lane_only_some_runs_of_a_pipeline_ran_names_them(self):
        the_set = [
            main_run(1, job("Unit", lane(UNIT, "a"))),
            pull_request_run(3, job("Docker", lane(DOCKER, "x")), created=30),
            pull_request_run(
                2,
                job("Unit", lane(UNIT, "a"), job_id=1),
                job("Docker", lane(DOCKER, "x"), job_id=2),
                created=20,
            ),
            pull_request_run(4, created=40),
        ]

        assert pipeline_lanes(the_set) == {
            Pipeline.PULL_REQUEST: (
                PipelineLane(
                    lane=_key(DOCKER, UBUNTU), ran_only_in=("2/1", "3/1")
                ),
                PipelineLane(lane=_key(UNIT, UBUNTU), ran_only_in=("2/1",)),
            ),
            Pipeline.MAIN: (
                PipelineLane(lane=_key(UNIT, UBUNTU), ran_only_in=()),
            ),
        }

    def test_lanes_one_pipeline_runs_and_the_other_does_not_are_listed(
        self,
    ):
        the_set = [
            main_run(1, job("Harness lane", lane("measure:check", "h"))),
            pull_request_run(
                2,
                job("Docker", lane(DOCKER, "x"), job_id=1),
                job("Harness lane", lane("measure:check", "h"), job_id=2),
            ),
        ]

        assert pipeline_only_lanes(pipeline_lanes(the_set)) == {
            Pipeline.PULL_REQUEST: (_key(DOCKER, UBUNTU),),
            Pipeline.MAIN: (),
        }


class TestLaneCountsByRun:
    def test_a_legs_identity_count_is_its_distinct_tests(self):
        run = pull_request_run(2, job("Unit", lane(UNIT, "a", "a", "b")))

        (counted,) = lane_counts_by_run([run], contract_bugs=())

        assert counted.lanes[0].legs == (
            LegCount(
                job="Unit",
                count=Reported(value=3),
                runner_count=Reported(value=3),
                identity_count=Reported(value=2),
            ),
        )

    def test_each_lanes_count_in_every_run_is_listed_per_leg_with_the_commit(
        self,
    ):
        counts = lane_counts_by_run(
            [pull_request_run(2, created=30), _frontend_on_two_ubuntu_legs()],
            contract_bugs=(),
        )

        assert counts == (
            RunLaneCounts(
                run="1/1",
                commit="1".rjust(40, "0"),
                lanes=(
                    RunLaneCount(
                        lane=_key(FRONTEND, UBUNTU),
                        legs=(
                            LegCount(
                                job="Frontend (x64)",
                                count=Reported(value=2),
                                runner_count=Reported(value=2),
                                identity_count=Reported(value=2),
                            ),
                            LegCount(
                                job="Frontend (arm)",
                                count=Reported(value=3),
                                runner_count=Reported(value=3),
                                identity_count=Reported(value=3),
                            ),
                        ),
                        contract_bugs=(),
                    ),
                ),
            ),
            RunLaneCounts(run="2/1", commit="2".rjust(40, "0"), lanes=()),
        )

    def test_a_leg_not_reported_shows_why_and_the_contract_bug_named(self):
        unrecognised = NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
        run = pull_request_run(
            2,
            job(
                "Unit",
                unreported(lane(UNIT, "a"), unrecognised, "identities"),
            ),
        )
        bug = ContractBug(
            bug="PP-1050",
            run="2/1",
            lane=_key(UNIT, UBUNTU),
            summary="the summary counts a rerun twice",
        )
        elsewhere = bug.model_copy(update={"run": "9/1"})

        (counted,) = lane_counts_by_run([run], contract_bugs=(bug, elsewhere))

        assert counted.lanes == (
            RunLaneCount(
                lane=_key(UNIT, UBUNTU),
                legs=(
                    LegCount(
                        job="Unit",
                        count=Reported(value=1),
                        runner_count=Reported(value=1),
                        identity_count=NotReported(reason=unrecognised),
                    ),
                ),
                contract_bugs=(bug,),
            ),
        )


def _refusal_of(leg) -> None:
    source = main_run(7, job("Unit", leg, job_id=1))
    refuse_unvouched_lanes([source], {_key(UNIT, UBUNTU): source})


class TestLanesARecordCannotVouchFor:
    @pytest.mark.parametrize(
        "reason",
        [
            NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED,
            NotReportedReason.REPORTER_NAMES_NO_PASSING_TESTS,
        ],
    )
    def test_a_source_leg_naming_no_identities_is_refused(self, reason):
        with pytest.raises(LaneIdentitiesNotReportedError) as refused:
            _refusal_of(unreported(lane(UNIT, "a"), reason, "identities"))

        assert str(reason) in str(refused.value)
        assert f"{UNIT} on ubuntu" in str(refused.value)
        assert "run 7/1" in str(refused.value)

    def test_a_source_leg_whose_runner_printed_no_summary_is_refused(self):
        reason = NotReportedReason.NO_RUNNER_SUMMARY

        with pytest.raises(LaneCountMismatchError, match=str(reason)):
            _refusal_of(
                unreported(lane(UNIT, "a"), reason, "runner_reported_run")
            )

    def test_a_source_leg_cut_short_by_a_failed_task_is_refused(self):
        reason = NotReportedReason.LANE_DID_NOT_FINISH

        with pytest.raises(LaneCountMismatchError, match=str(reason)):
            _refusal_of(
                unreported(
                    lane(UNIT, "a"), reason, "count", "runner_reported_run"
                )
            )

    def test_a_source_leg_whose_identities_repeat_is_refused(self):
        repeated = lane(UNIT, "a", "a", "b")

        with pytest.raises(
            LaneCountMismatchError, match=r"counts 3 .* 2 distinct"
        ):
            _refusal_of(repeated)

    def test_a_source_leg_whose_count_differs_from_its_runners_is_refused(
        self,
    ):
        miscounted = lane(UNIT, "a", "b").model_copy(
            update={"runner_reported_run": Reported(value=3)}
        )

        with pytest.raises(
            LaneCountMismatchError, match=r"counts 2 tests, its runner 3"
        ):
            _refusal_of(miscounted)

    def test_a_job_that_ran_with_no_lanes_reported_is_refused_naming_it(
        self,
    ):
        unread = job_record(
            "Unread", unread_log=NotReportedReason.NO_JOB_LOG, job_id=2
        )
        source = main_run(7, job("Unit", lane(UNIT, "a"), job_id=1))
        other = pull_request_run(8, unread)

        with pytest.raises(JobLanesNotReportedError, match="'Unread'"):
            refuse_unvouched_lanes(
                [source, other], {_key(UNIT, UBUNTU): source}
            )

    def test_a_skipped_job_and_vouched_legs_refuse_nothing(self):
        skipped = job("Skipped", conclusion=JobConclusion.SKIPPED, job_id=2)
        source = main_run(
            7,
            job("Unit (x64)", lane(UNIT, "a", "b"), job_id=1),
            job("Unit (arm)", lane(UNIT, "b"), job_id=3),
            skipped,
        )

        refuse_unvouched_lanes([source], {_key(UNIT, UBUNTU): source})

    def test_a_leg_outside_the_lane_source_run_is_not_refused(self):
        source = main_run(7, job("Unit", lane(UNIT, "a")))
        other = pull_request_run(
            8,
            job(
                "Unit",
                unreported(
                    lane(UNIT, "a"),
                    NotReportedReason.NO_RUNNER_SUMMARY,
                    "runner_reported_run",
                ),
            ),
        )

        refuse_unvouched_lanes([source, other], {_key(UNIT, UBUNTU): source})

    def test_the_baseline_of_a_lane_it_cannot_vouch_for_is_refused(self):
        source = main_run(
            7,
            job(
                "Unit",
                unreported(
                    lane(UNIT, "a"),
                    NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED,
                    "identities",
                ),
            ),
        )

        with pytest.raises(LaneIdentitiesNotReportedError):
            baseline_lanes({_key(UNIT, UBUNTU): source})
