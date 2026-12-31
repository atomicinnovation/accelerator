from dataclasses import replace

import pytest

from tasks.shared.baseline_inventory.checks import baseline_checks
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineCheck,
    NotRun,
    NotRunReason,
    Pipeline,
    PipelineVenue,
    ScheduledWorkflowVenue,
    Venue,
)
from tests.unit.tasks.shared.baseline_inventory.check_runs import (
    GUARD_FILE,
    MAIN_WORKFLOW,
    OPEN_ISSUES_CONDITION,
    PUSH_ONLY,
    check_cli,
    check_sources,
    main_run,
    pull_request_run,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedJob,
    SavedStep,
    SavedTask,
)

PULL_REQUEST = Pipeline.PULL_REQUEST
MAIN = Pipeline.MAIN
IN_PULL_REQUEST = PipelineVenue(pipeline=PULL_REQUEST)


def _not_run(
    job: str,
    reason: NotRunReason,
    *,
    venue: Venue = IN_PULL_REQUEST,
    step: str | None = None,
    condition: str | None = None,
    needs: tuple[str, ...] = (),
) -> NotRun:
    return NotRun(
        venue=venue,
        job=job,
        step=step,
        reason=reason,
        condition=condition,
        needs=needs,
    )


def _by_key(checks: tuple[BaselineCheck, ...]) -> dict[str, BaselineCheck]:
    return {check.key.text: check for check in checks}


@pytest.fixture(scope="module")
def checks(tmp_path_factory) -> dict[str, BaselineCheck]:
    return _by_key(
        baseline_checks(check_sources(tmp_path_factory.mktemp("copies")))
    )


def test_each_key_is_listed_once_in_key_text_order(tmp_path):
    listed = baseline_checks(check_sources(tmp_path))

    assert [check.key.text for check in listed] == [
        "macos|task|build:cli",
        "macos|task|measure:check",
        "macos|task|prerelease:prepare",
        "macos|task|release:publish",
        "ubuntu|step|actions/checkout@v4",
        "ubuntu|step|echo%20approved",
        "ubuntu|step|mise%20run%20deny:check%20&&%20cargo%20tree",
        "ubuntu|task|build:cli",
        "ubuntu|task|deny:check",
        "ubuntu|task|format:cli",
        "ubuntu|task|lint:cli",
        "ubuntu|task|measure:check",
        "ubuntu|task|vendor:guard-pins",
        "ubuntu|task|vendor:open-issues",
        "ubuntu|task|vendor:report",
    ]


def test_a_check_both_pipelines_ran_names_them_and_its_jobs(checks):
    check = checks["ubuntu|task|deny:check"]

    assert check.pipelines == (PULL_REQUEST, MAIN)
    assert check.scheduled_workflows == ()
    assert check.jobs == ("Check cli",)
    assert check.not_run == ()


def test_a_task_mise_ran_as_a_dependency_is_a_check(checks):
    assert checks["macos|task|build:cli"].jobs == (
        "Run unit tests (macos-latest)",
    )


def test_a_check_one_pipeline_ran_is_not_run_in_the_other_only(checks):
    check = checks["macos|task|measure:check"]

    assert check.pipelines == (MAIN,)
    assert check.jobs == ("Check measurement harness (macos-latest)",)
    assert check.not_run == (
        _not_run(
            "Check measurement harness (macos-latest)",
            NotRunReason.CONDITION_NOT_MET,
            condition=PUSH_ONLY,
        ),
    )


def test_a_skipped_job_with_an_if_did_not_meet_its_condition(checks):
    assert checks["macos|task|prerelease:prepare"].not_run == (
        _not_run(
            "Create prerelease",
            NotRunReason.CONDITION_NOT_MET,
            condition=PUSH_ONLY,
        ),
    )


def test_a_job_awaiting_approval_is_not_run_for_it(checks):
    check = checks["ubuntu|step|echo%20approved"]

    assert check.pipelines == ()
    assert check.jobs == ("Approve release",)
    assert check.not_run == (
        _not_run(
            "Approve release",
            NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED,
            needs=("prerelease",),
        ),
        _not_run(
            "Approve release",
            NotRunReason.AWAITED_APPROVAL,
            venue=PipelineVenue(pipeline=MAIN),
        ),
    )


def test_a_job_no_run_listed_is_not_listed_although_it_has_an_if(checks):
    assert checks["macos|task|release:publish"].not_run == (
        _not_run(
            "Create release",
            NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED,
            needs=("approve-release",),
        ),
        _not_run(
            "Create release",
            NotRunReason.NOT_LISTED,
            venue=PipelineVenue(pipeline=MAIN),
        ),
    )


def test_a_step_doing_more_than_run_tasks_is_keyed_by_its_command(checks):
    check = checks["ubuntu|step|mise%20run%20deny:check%20&&%20cargo%20tree"]

    assert check.jobs == ("Check cli",)
    assert check.pipelines == (PULL_REQUEST, MAIN)


class TestTheScheduledWorkflow:
    def test_its_checks_are_listed_under_its_file(self, checks):
        check = checks["ubuntu|task|vendor:guard-pins"]

        assert check.pipelines == ()
        assert check.scheduled_workflows == (GUARD_FILE,)
        assert check.jobs == ("Guard vendored runtime pins",)
        assert check.not_run == ()

    def test_a_step_it_did_not_execute_is_not_run_with_its_if(self, checks):
        check = checks["ubuntu|task|vendor:open-issues"]

        assert check.scheduled_workflows == ()
        assert check.not_run == (
            _not_run(
                "Guard vendored runtime pins",
                NotRunReason.CONDITION_NOT_MET,
                venue=ScheduledWorkflowVenue(workflow=GUARD_FILE),
                step="Open finding issues",
                condition=OPEN_ISSUES_CONDITION,
            ),
        )

    def test_a_job_it_did_not_run_is_not_run_with_its_reason(self, checks):
        assert checks["ubuntu|task|vendor:report"].not_run == (
            _not_run(
                "Report",
                NotRunReason.CONDITION_NOT_MET,
                venue=ScheduledWorkflowVenue(workflow=GUARD_FILE),
                condition="failure()",
            ),
        )


def _pull_request_checks(tmp_path, workflow: str, *jobs: SavedJob):
    pull_request = pull_request_run(workflow=workflow)
    replaced = {job.name: job for job in jobs}
    run = pull_request_run(
        workflow=workflow,
        jobs=[replaced.get(job.name, job) for job in pull_request.jobs],
    )
    return _by_key(
        baseline_checks(
            check_sources(tmp_path, pull_request=run, main_workflow=workflow)
        )
    )


def test_a_job_github_cancelled_is_cancelled_although_it_has_an_if(tmp_path):
    checks = _pull_request_checks(
        tmp_path,
        MAIN_WORKFLOW,
        SavedJob(5, "Create prerelease", ran=False, conclusion="cancelled"),
    )

    assert checks["macos|task|prerelease:prepare"].not_run == (
        _not_run("Create prerelease", NotRunReason.CANCELLED),
    )


def test_a_job_whose_if_holds_always_did_not_meet_its_condition(tmp_path):
    condition = f"always() && {PUSH_ONLY}"
    workflow = MAIN_WORKFLOW.replace(
        f"    if: {PUSH_ONLY}\n    needs: prerelease",
        f"    if: {condition}\n    needs: prerelease",
    )

    checks = _pull_request_checks(tmp_path, workflow)

    assert checks["ubuntu|step|echo%20approved"].not_run[0] == _not_run(
        "Approve release",
        NotRunReason.CONDITION_NOT_MET,
        condition=condition,
    )


def test_a_skipped_job_with_no_if_was_skipped(tmp_path):
    workflow = MAIN_WORKFLOW.replace(
        f"    if: {PUSH_ONLY}\n    needs: check-cli", "    needs: check-cli"
    )

    checks = _pull_request_checks(tmp_path, workflow)

    assert checks["macos|task|prerelease:prepare"].not_run == (
        _not_run("Create prerelease", NotRunReason.SKIPPED),
    )


def test_a_matrix_job_listed_once_under_its_bare_name_was_skipped(tmp_path):
    workflow = MAIN_WORKFLOW.replace(
        f"    if: {PUSH_ONLY}\n    strategy:", "    strategy:"
    )

    checks = _pull_request_checks(tmp_path, workflow)

    assert checks["ubuntu|task|measure:check"].not_run == (
        _not_run(
            "Check measurement harness (ubuntu-latest)", NotRunReason.SKIPPED
        ),
    )


def test_a_job_the_check_source_ran_that_the_file_lacks_is_listed(tmp_path):
    docs_job = """\
  check-docs:
    name: Check documentation site
    runs-on: ubuntu-latest
    steps:
      - name: Check the site
        run: mise run docs:check
"""
    docs = SavedJob(
        8,
        "Check documentation site",
        steps=(
            SavedStep(
                "Check the site",
                command="mise run docs:check",
                tasks=(SavedTask("docs:check"),),
            ),
        ),
    )
    pull_request = pull_request_run(
        workflow=MAIN_WORKFLOW + docs_job,
        jobs=(*pull_request_run().jobs, docs),
    )

    checks = _by_key(
        baseline_checks(check_sources(tmp_path, pull_request=pull_request))
    )

    check = checks["ubuntu|task|docs:check"]
    assert check.pipelines == (PULL_REQUEST,)
    assert check.jobs == ("Check documentation site",)


def test_a_check_only_another_run_ran_is_listed_in_its_pipeline(tmp_path):
    older_main = main_run(
        12,
        jobs=(
            check_cli(1, cli_tasks=("format:cli", "lint:cli", "lint:extra")),
        ),
    )

    checks = _by_key(
        baseline_checks(check_sources(tmp_path, other_runs=(older_main,)))
    )

    check = checks["ubuntu|task|lint:extra"]
    assert check.pipelines == (MAIN,)
    assert check.jobs == ("Check cli",)
    assert check.not_run == ()


def test_a_job_whose_needed_job_no_run_listed_needed_it(tmp_path):
    main = main_run(
        jobs=(
            *main_run().jobs[:6],
            SavedJob(8, "Create release", ran=False),
        )
    )

    checks = _by_key(baseline_checks(check_sources(tmp_path, main=main)))

    assert checks["macos|task|release:publish"].not_run[1] == _not_run(
        "Create release",
        NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED,
        venue=PipelineVenue(pipeline=MAIN),
        needs=("approve-release",),
    )


def test_a_job_not_run_beside_one_that_ran_its_check_is_not_listed(tmp_path):
    pull_request = pull_request_run(
        jobs=(
            check_cli(1, cli_tasks=("format:cli", "measure:check")),
            *pull_request_run().jobs[1:],
        )
    )

    checks = _by_key(
        baseline_checks(check_sources(tmp_path, pull_request=pull_request))
    )

    check = checks["ubuntu|task|measure:check"]
    assert check.pipelines == (PULL_REQUEST, MAIN)
    assert check.jobs == (
        "Check cli",
        "Check measurement harness (ubuntu-latest)",
    )
    assert check.not_run == ()


class TestAMacVmJob:
    NAME = "Run unit tests (Mac VM)"
    WORKFLOW = f"""\
{MAIN_WORKFLOW}\
  test-unit-mac-vm:
    name: {NAME}
    runs-on: accelerator-mac-vm-${{{{ github.run_id }}}}-unit
    steps:
      - name: Only in the Mac VM
        run: mise run mac-vm:only
      - name: Skipped in the Mac VM
        run: mise run mac-vm:skipped
"""

    def _job(self, *, ran: bool) -> SavedJob:
        return SavedJob(
            8,
            self.NAME,
            labels=("accelerator-mac-vm-21-unit",),
            ran=ran,
            steps=(
                SavedStep(
                    "Only in the Mac VM",
                    command="mise run mac-vm:only",
                    tasks=(SavedTask("mac-vm:only"),),
                ),
                SavedStep("Skipped in the Mac VM", ran=False),
            )
            if ran
            else (),
        )

    @pytest.mark.parametrize("ran", [True, False])
    def test_it_gives_no_check(self, tmp_path, checks, ran):
        run = pull_request_run(workflow=self.WORKFLOW)
        run = replace(run, jobs=(*run.jobs, self._job(ran=ran)))

        with_it = baseline_checks(
            check_sources(
                tmp_path, pull_request=run, main_workflow=self.WORKFLOW
            )
        )

        assert _by_key(with_it) == checks
