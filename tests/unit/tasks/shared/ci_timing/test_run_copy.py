import json
from pathlib import Path

import pytest

from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import (
    ApiRequestError,
    IncompleteRunCopyError,
    NoSavedCopyError,
    ResourceNotFoundError,
    RunNotCompletedError,
    UnreadableRunCopyError,
)
from tasks.shared.ci_timing.reading import read_run
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    record_text,
)
from tasks.shared.ci_timing.run_copy import (
    LAYOUT_VERSION,
    RunCopy,
    fetch_run_copy,
    missing_files,
)
from tasks.shared.ci_timing.run_reference import RunAddress
from tasks.shared.ci_timing.transport import MediaType
from tasks.shared.ci_timing.workflow_commit import WorkflowCommitSource
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import (
    GROUP_WORKFLOW,
    HEAD_SHA,
    MERGE_SHA,
    REPOSITORY,
    RUN_ID,
    SIGNATURES,
    WORKFLOW,
    FixtureRun,
    RecordedTransport,
    all_jobs_endpoint,
    api_job,
    attempt_document,
    attempt_endpoint,
    awaiting_approval_job,
    carried_over_job,
    checkout_log,
    job_logs_endpoint,
    jobs_endpoint,
    jobs_page,
    logs_archive,
    logs_endpoint,
    unfinished_job,
    workflow_endpoint,
)

ADDRESS = RunAddress(REPOSITORY, RUN_ID, 1)


@pytest.fixture
def source(tmp_path: Path) -> CopySource:
    return CopySource(tmp_path / "ci", writable=True)


@pytest.fixture
def directory(source: CopySource) -> Path:
    return source.attempt_directory(RUN_ID, 1)


def _manifest(directory: Path) -> dict:
    return json.loads((directory / "copy.json").read_text())


def _saved(directory: Path) -> set[str]:
    return {
        str(path.relative_to(directory))
        for path in directory.rglob("*")
        if path.is_file()
    }


class TestFetchRunCopy:
    def test_every_response_is_saved_byte_for_byte(self, directory):
        run = FixtureRun()

        fetch_run_copy(ADDRESS, run.transport(), directory)

        assert _saved(directory) == {
            "attempt.json",
            "jobs/page-1.json",
            "logs/attempt-1.zip",
            f"workflow/{MERGE_SHA}.yml",
            "copy.json",
        }
        assert (directory / "attempt.json").read_bytes() == (attempt_document())
        assert (directory / "jobs/page-1.json").read_bytes() == jobs_page(
            run.pages[0]
        )
        assert (directory / "logs/attempt-1.zip").read_bytes() == (
            logs_archive(run.archives[1])
        )
        assert (directory / f"workflow/{MERGE_SHA}.yml").read_bytes() == (
            WORKFLOW
        )

    def test_the_manifest_lists_each_file_with_its_request(self, directory):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)

        manifest = _manifest(directory)
        assert manifest["layout_version"] == 1
        assert manifest["repository"] == REPOSITORY
        assert (manifest["run_id"], manifest["attempt"]) == (RUN_ID, 1)
        assert manifest["files"] == [
            {
                "path": "attempt.json",
                "endpoint": attempt_endpoint(),
                "accept": MediaType.JSON,
            },
            {
                "path": "jobs/page-1.json",
                "endpoint": jobs_endpoint(1),
                "accept": MediaType.JSON,
            },
            {
                "path": "logs/attempt-1.zip",
                "endpoint": logs_endpoint(),
                "accept": MediaType.JSON,
            },
            {
                "path": f"workflow/{MERGE_SHA}.yml",
                "endpoint": workflow_endpoint(MERGE_SHA),
                "accept": MediaType.RAW,
            },
        ]

    def test_the_manifest_is_written_only_once_every_file_is_saved(
        self, directory
    ):
        run = FixtureRun(
            workflows={
                MERGE_SHA: ApiRequestError(workflow_endpoint(MERGE_SHA), "x")
            }
        )

        with pytest.raises(ApiRequestError):
            fetch_run_copy(ADDRESS, run.transport(), directory)

        assert "copy.json" not in _saved(directory)

    def test_jobs_are_read_page_by_page_until_a_short_page(self, directory):
        full = tuple(
            api_job(job_id, f"Job {job_id}", runner_name=None)
            for job_id in range(1, 101)
        )
        run = FixtureRun(pages=(full, (api_job(101, "Check cli"),)))
        transport = run.transport()

        fetch_run_copy(ADDRESS, transport, directory)

        assert [e for e in transport.endpoints if "/jobs?" in e] == [
            jobs_endpoint(1),
            jobs_endpoint(2),
        ]

    def test_one_logs_archive_is_saved_per_attempt_a_job_ran_in(
        self, directory
    ):
        run = FixtureRun(
            attempt=3,
            pages=(
                (
                    api_job(1, "Check cli", run_attempt=1),
                    api_job(2, "Check docs", run_attempt=3),
                    api_job(3, "Release", run_attempt=2, runner_name=None),
                    api_job(4, "Deploy", run_attempt=2, runner_name=""),
                ),
            ),
            archives={
                1: {"0_Check cli.txt": checkout_log()},
                3: {"0_Check docs.txt": checkout_log()},
            },
        )
        address = RunAddress(REPOSITORY, RUN_ID, 3)
        directory = directory.parent / "attempt-3"
        transport = run.transport()

        fetch_run_copy(address, transport, directory)

        assert sorted(p.name for p in (directory / "logs").iterdir()) == [
            "attempt-1.zip",
            "attempt-3.zip",
        ]
        assert logs_endpoint(2) not in transport.endpoints

    def test_an_attempt_not_completed_is_refused_and_nothing_saved(
        self, directory
    ):
        run = FixtureRun(status="in_progress")

        with pytest.raises(RunNotCompletedError, match="in_progress"):
            fetch_run_copy(ADDRESS, run.transport(), directory)

        assert not directory.exists()

    def test_a_complete_copy_is_not_fetched_again(self, directory):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        transport = RecordedTransport()

        fetch_run_copy(ADDRESS, transport, directory)

        assert transport.requests == []

    def test_an_interrupted_copy_fetches_only_what_is_missing(self, directory):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        (directory / "copy.json").unlink()
        (directory / "logs/attempt-1.zip").unlink()
        transport = FixtureRun().transport()

        fetch_run_copy(ADDRESS, transport, directory)

        assert transport.endpoints == [logs_endpoint()]
        assert "copy.json" in _saved(directory)

    def test_a_request_failing_mid_copy_leaves_no_partial_file(self, directory):
        run = FixtureRun()
        transport = run.transport()
        transport.answer(logs_endpoint(), ApiRequestError(logs_endpoint(), "x"))

        with pytest.raises(ApiRequestError):
            fetch_run_copy(ADDRESS, transport, directory)

        assert _saved(directory) == {"attempt.json", "jobs/page-1.json"}

    def test_the_workflow_is_read_at_the_merge_commit_the_logs_name(
        self, directory
    ):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)

        manifest = _manifest(directory)
        assert manifest["workflow_commit"] == MERGE_SHA
        assert manifest["workflow_commit_source"] == (
            WorkflowCommitSource.MERGE_COMMIT
        )

    def test_a_merge_commit_no_longer_served_falls_back_to_the_head(
        self, directory
    ):
        run = FixtureRun(
            workflows={
                MERGE_SHA: ResourceNotFoundError(
                    workflow_endpoint(MERGE_SHA), "gh: Not Found (HTTP 404)"
                ),
                HEAD_SHA: WORKFLOW,
            }
        )

        fetch_run_copy(ADDRESS, run.transport(), directory)

        manifest = _manifest(directory)
        assert manifest["workflow_commit"] == HEAD_SHA
        assert manifest["workflow_commit_source"] == (
            WorkflowCommitSource.MERGE_COMMIT_NO_LONGER_SERVED
        )
        assert manifest["files"][-1]["endpoint"] == workflow_endpoint(HEAD_SHA)
        assert f"workflow/{HEAD_SHA}.yml" in _saved(directory)

    def test_any_other_failure_reading_the_workflow_propagates(self, directory):
        failure = ApiRequestError(workflow_endpoint(MERGE_SHA), "HTTP 500")
        run = FixtureRun(workflows={MERGE_SHA: failure, HEAD_SHA: WORKFLOW})

        with pytest.raises(ApiRequestError) as refusal:
            fetch_run_copy(ADDRESS, run.transport(), directory)

        assert refusal.value is failure

    def test_a_resumed_fetch_keeps_the_fallback_already_taken(self, directory):
        run = FixtureRun(
            workflows={
                MERGE_SHA: ResourceNotFoundError(
                    workflow_endpoint(MERGE_SHA), "HTTP 404"
                ),
                HEAD_SHA: WORKFLOW,
            }
        )
        fetch_run_copy(ADDRESS, run.transport(), directory)
        (directory / "copy.json").unlink()
        transport = RecordedTransport()

        fetch_run_copy(ADDRESS, transport, directory)

        assert transport.requests == []
        assert _manifest(directory)["workflow_commit_source"] == (
            WorkflowCommitSource.MERGE_COMMIT_NO_LONGER_SERVED
        )

    def test_a_push_reads_the_workflow_at_its_head(self, directory):
        run = FixtureRun(event="push", workflows={HEAD_SHA: WORKFLOW})

        fetch_run_copy(ADDRESS, run.transport(), directory)

        assert _manifest(directory)["workflow_commit"] == HEAD_SHA

    def test_a_manifest_that_does_not_parse_is_rewritten(self, directory):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        (directory / "copy.json").write_text("{not json")

        fetch_run_copy(ADDRESS, RecordedTransport(), directory)

        assert _manifest(directory)["layout_version"] == 1

    def test_a_manifest_of_a_newer_layout_is_refused_and_kept(self, directory):
        directory.mkdir(parents=True)
        newer = json.dumps({"layout_version": 2})
        (directory / "copy.json").write_text(newer)

        with pytest.raises(UnreadableRunCopyError, match="layout_version 2"):
            fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)

        assert _saved(directory) == {"copy.json"}
        assert (directory / "copy.json").read_text() == newer

    @pytest.mark.parametrize(
        "head_sha", ["../../../outside", "B" * 40, "b" * 39, ""]
    )
    def test_a_head_commit_that_is_not_a_sha_is_refused(
        self, directory, head_sha
    ):
        transport = FixtureRun(event="push").transport()
        attempt = json.loads(attempt_document(event="push"))
        transport.answer(
            attempt_endpoint(),
            json.dumps(attempt | {"head_sha": head_sha}).encode(),
        )

        with pytest.raises(UnreadableRunCopyError, match="head_sha"):
            fetch_run_copy(ADDRESS, transport, directory)


class TestOpen:
    def test_a_complete_copy_opens(self, source, directory):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)

        copy = RunCopy.open(ADDRESS, source)

        assert copy.attempt.run_id == RUN_ID
        assert [job.name for job in copy.jobs] == ["Check cli"]
        assert copy.workflow_text == WORKFLOW.decode()
        assert copy.manifest.workflow_commit == MERGE_SHA

    def test_an_absent_copy_is_refused_naming_the_run_and_root(self, source):
        with pytest.raises(NoSavedCopyError, match=f"{RUN_ID}/1") as refusal:
            RunCopy.open(ADDRESS, source)

        assert str(source.root) in str(refusal.value)

    def test_a_copy_without_its_manifest_is_incomplete(self, source, directory):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        (directory / "copy.json").unlink()

        with pytest.raises(IncompleteRunCopyError, match=r"copy\.json"):
            RunCopy.open(ADDRESS, source)

    @pytest.mark.parametrize(
        ("writable", "filled_by_ci_run", "remedy"),
        [
            (True, True, "without --offline"),
            (False, True, f"mise run measure:ci-run {RUN_ID}/1"),
            (False, False, "preserve the copy"),
        ],
    )
    def test_an_incomplete_copy_names_what_is_missing_and_the_remedy(
        self, tmp_path, writable, filled_by_ci_run, remedy
    ):
        source = CopySource(
            tmp_path, writable=writable, filled_by_ci_run=filled_by_ci_run
        )
        directory = source.attempt_directory(RUN_ID, 1)
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        (directory / "logs/attempt-1.zip").unlink()

        with pytest.raises(IncompleteRunCopyError) as refusal:
            RunCopy.open(ADDRESS, source)

        assert "logs/attempt-1.zip" in str(refusal.value)
        assert remedy in str(refusal.value)

    def test_a_file_the_manifest_lists_is_missing_before_it_is_derivable(
        self, directory
    ):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        (directory / "jobs/page-1.json").unlink()
        (directory / "logs/attempt-1.zip").unlink()

        assert missing_files(ADDRESS, directory) == (
            "jobs/page-1.json",
            "logs/attempt-1.zip",
        )

    @pytest.mark.parametrize(
        "manifest",
        [
            {"layout_version": 2},
            {"layout_version": 1, "unknown": True},
            {"workflow_commit": "../../../outside"},
        ],
    )
    def test_a_manifest_of_another_shape_is_unreadable(
        self, source, directory, manifest
    ):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        written = _manifest(directory) | manifest
        (directory / "copy.json").write_text(json.dumps(written))

        with pytest.raises(UnreadableRunCopyError, match=r"copy\.json"):
            RunCopy.open(ADDRESS, source)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            (
                "endpoint",
                f"{jobs_endpoint(1)}".replace("per_page=100", "per_page=50"),
            ),
            ("path", "jobs/page-01.json"),
            ("accept", "application/vnd.github.raw"),
        ],
    )
    def test_a_manifest_recording_other_requests_is_unreadable(
        self, source, directory, field, value
    ):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        written = _manifest(directory)
        [jobs_file] = [
            entry
            for entry in written["files"]
            if entry["path"] == "jobs/page-1.json"
        ]
        jobs_file[field] = value
        (directory / "copy.json").write_text(json.dumps(written))

        with pytest.raises(UnreadableRunCopyError, match="layout") as refusal:
            RunCopy.open(ADDRESS, source)

        assert "jobs/page-1.json" in str(refusal.value)

    def test_a_copy_of_a_newer_layout_names_the_remedy(self, source, directory):
        fetch_run_copy(ADDRESS, FixtureRun().transport(), directory)
        written = _manifest(directory) | {"layout_version": 2}
        (directory / "copy.json").write_text(json.dumps(written))

        with pytest.raises(UnreadableRunCopyError, match="newer checkout"):
            RunCopy.open(ADDRESS, source)


class TestJobLog:
    def opened(self, source, directory, jobs, entries) -> RunCopy:
        run = FixtureRun(pages=(jobs,), archives={1: entries})
        fetch_run_copy(ADDRESS, run.transport(), directory)
        return RunCopy.open(ADDRESS, source)

    def test_each_job_finds_its_own_log_by_its_sanitised_name(
        self, source, directory
    ):
        jobs = (
            api_job(1, "Run unit tests (ubuntu-latest)"),
            api_job(2, "Run unit tests (macos-latest)"),
            api_job(3, "Docs / Build"),
            api_job(4, "Release", runner_name=None, conclusion="skipped"),
        )
        copy = self.opened(
            source,
            directory,
            jobs,
            {
                "3_Run unit tests (macos-latest).txt": "macos",
                "Run unit tests (macos-latest)/system.txt": "system",
                "1_Run unit tests (ubuntu-latest).txt": checkout_log(),
                "Run unit tests (ubuntu-latest)/system.txt": "system",
                "2_Docs _ Build.txt": "docs",
                "Docs _ Build/system.txt": "system",
            },
        )

        logs = [copy.job_log(job) for job in copy.jobs]

        assert logs == [checkout_log(), "macos", "docs", None]

    def test_jobs_sharing_a_name_take_their_logs_in_ordinal_order(
        self, source, directory
    ):
        jobs = (api_job(20, "Smoke"), api_job(10, "Smoke"))
        copy = self.opened(
            source,
            directory,
            jobs,
            {"9_Smoke.txt": "second", "2_Smoke.txt": checkout_log()},
        )

        logs = {job.job_id: copy.job_log(job) for job in copy.jobs}

        assert logs == {10: checkout_log(), 20: "second"}

    def test_system_text_is_never_taken_for_a_log(self, source, directory):
        copy = self.opened(
            source,
            directory,
            (api_job(1, "Check cli"), api_job(2, "system")),
            {
                "0_Check cli.txt": checkout_log(),
                "Check cli/system.txt": "system",
            },
        )

        assert copy.job_log(copy.jobs[1]) is None


class TestCarriedOverJobs:
    ADDRESS = RunAddress(REPOSITORY, RUN_ID, 2)
    RAN_IN_1 = api_job(1, "Check cli", started_at="2026-12-16T17:15:01Z")
    CARRIED = carried_over_job(11, "Check cli", origin=RAN_IN_1)
    RE_RUN = api_job(
        12,
        "Run integration tests",
        run_attempt=2,
        created_at="2026-12-16T17:44:39Z",
        started_at="2026-12-16T17:54:43Z",
    )

    def run(self, *attempt_1: dict) -> FixtureRun:
        return FixtureRun(
            attempt=2,
            pages=((self.CARRIED, self.RE_RUN),),
            all_pages=((*attempt_1, self.CARRIED, self.RE_RUN),),
            archives={
                1: {"3_Check cli.txt": checkout_log()},
                2: {"4_Run integration tests.txt": "integration"},
            },
            workflows={MERGE_SHA: WORKFLOW, HEAD_SHA: WORKFLOW},
        )

    @pytest.fixture
    def directory(self, source):
        return source.attempt_directory(RUN_ID, 2)

    def test_the_earlier_attempts_listing_and_logs_are_saved(self, directory):
        transport = self.run(self.RAN_IN_1).transport()

        fetch_run_copy(self.ADDRESS, transport, directory)

        assert {
            "jobs-all/page-1.json",
            "logs/attempt-1.zip",
            "logs/attempt-2.zip",
        } <= _saved(directory)
        assert all_jobs_endpoint(1) in transport.endpoints
        assert "jobs-all/page-1.json" in {
            entry["path"] for entry in _manifest(directory)["files"]
        }

    def test_every_job_that_ran_reads_its_own_log(self, source, directory):
        fetch_run_copy(
            self.ADDRESS, self.run(self.RAN_IN_1).transport(), directory
        )

        copy = RunCopy.open(self.ADDRESS, source)

        assert [copy.job_log(job) for job in copy.jobs] == [
            checkout_log(),
            "integration",
        ]

    def test_a_carried_over_job_with_no_origin_is_not_reported(
        self, source, directory
    ):
        transport = self.run().transport()
        fetch_run_copy(self.ADDRESS, transport, directory)

        copy = RunCopy.open(self.ADDRESS, source)

        assert copy.job_log(copy.jobs[0]) == NotReported(
            reason=NotReportedReason.NO_CARRIED_OVER_ORIGIN
        )
        assert logs_endpoint(1) not in transport.endpoints

    def test_a_carried_over_job_with_several_origins_is_not_reported(
        self, source, directory
    ):
        twin = api_job(2, "Check cli", started_at="2026-12-16T17:15:01Z")
        fetch_run_copy(
            self.ADDRESS, self.run(self.RAN_IN_1, twin).transport(), directory
        )

        copy = RunCopy.open(self.ADDRESS, source)

        assert copy.job_log(copy.jobs[0]) == NotReported(
            reason=NotReportedReason.AMBIGUOUS_CARRIED_OVER_ORIGIN
        )

    def test_a_copy_without_the_earlier_attempts_listing_is_incomplete(
        self, directory
    ):
        fetch_run_copy(
            self.ADDRESS, self.run(self.RAN_IN_1).transport(), directory
        )
        (directory / "jobs-all/page-1.json").unlink()

        assert "jobs-all/page-1.json" in missing_files(self.ADDRESS, directory)

    def test_an_attempt_with_no_carried_over_job_lists_no_other_attempt(
        self, directory
    ):
        transport = FixtureRun().transport()

        fetch_run_copy(ADDRESS, transport, directory.parent / "attempt-1")

        assert all("filter=all" not in e for e in transport.endpoints)


class TestAwaitingApproval:
    CHECK_CLI = api_job(1, "Check cli")
    APPROVE = awaiting_approval_job(2, "Approve release")

    def awaiting(self, *jobs: dict) -> FixtureRun:
        return FixtureRun(
            status="waiting",
            pages=(jobs or (self.CHECK_CLI, self.APPROVE),),
            archives={},
            job_logs={1: checkout_log()},
        )

    def completed(self) -> FixtureRun:
        return FixtureRun(
            pages=((self.CHECK_CLI, api_job(2, "Approve release")),),
            archives={1: {"0_Check cli.txt": checkout_log()}},
        )

    def test_a_run_waiting_only_on_an_approval_is_read(self, source, directory):
        transport = self.awaiting().transport()

        fetch_run_copy(ADDRESS, transport, directory)

        copy = RunCopy.open(ADDRESS, source)
        assert [job.name for job in copy.jobs] == [
            "Check cli",
            "Approve release",
        ]
        assert copy.job_log(copy.jobs[0]) == checkout_log()
        assert logs_endpoint() not in transport.endpoints

    def test_each_job_that_ran_has_its_own_log_saved(self, directory):
        transport = self.awaiting().transport()

        fetch_run_copy(ADDRESS, transport, directory)

        assert "logs/job-1.txt" in _saved(directory)
        assert job_logs_endpoint(1) in transport.endpoints
        assert job_logs_endpoint(2) not in transport.endpoints

    def test_the_job_awaiting_approval_is_not_reported(self, source, directory):
        fetch_run_copy(ADDRESS, self.awaiting().transport(), directory)

        copy = RunCopy.open(ADDRESS, source)

        assert copy.job_run(copy.jobs[1]) == NotReported(
            reason=NotReportedReason.AWAITING_APPROVAL
        )

    @pytest.mark.parametrize("status", ["in_progress", "queued"])
    def test_a_run_still_running_a_job_is_refused_and_nothing_saved(
        self, directory, status
    ):
        run = FixtureRun(
            status=status, pages=((unfinished_job(1, "Check cli", status),),)
        )

        with pytest.raises(RunNotCompletedError, match=status):
            fetch_run_copy(ADDRESS, run.transport(), directory)

        assert not directory.exists()

    @pytest.mark.parametrize("status", ["in_progress", "queued", "pending"])
    def test_an_approval_alongside_another_unfinished_job_is_refused(
        self, directory, status
    ):
        run = self.awaiting(
            unfinished_job(1, "Check cli", status), self.APPROVE
        )

        with pytest.raises(RunNotCompletedError, match="Check cli"):
            fetch_run_copy(ADDRESS, run.transport(), directory)

        assert not directory.exists()

    def test_the_copy_is_marked_as_taken_awaiting_approval(
        self, source, directory
    ):
        fetch_run_copy(ADDRESS, self.awaiting().transport(), directory)

        assert _manifest(directory)["taken_awaiting_approval"] is True
        assert RunCopy.open(ADDRESS, source).taken_awaiting_approval

    def test_a_copy_of_a_completed_run_is_not_marked(self, source, directory):
        fetch_run_copy(ADDRESS, self.completed().transport(), directory)

        assert _manifest(directory)["taken_awaiting_approval"] is False
        assert not RunCopy.open(ADDRESS, source).taken_awaiting_approval

    def test_a_marked_copy_opens_offline(self, tmp_path, directory):
        fetch_run_copy(ADDRESS, self.awaiting().transport(), directory)
        preserved = CopySource(tmp_path / "ci", writable=False)

        copy = RunCopy.open(ADDRESS, preserved)

        assert copy.taken_awaiting_approval
        assert copy.job_log(copy.jobs[0]) == checkout_log()

    def test_a_marked_copy_is_refetched_once_the_run_completes(
        self, source, directory
    ):
        fetch_run_copy(ADDRESS, self.awaiting().transport(), directory)
        transport = self.completed().transport()

        fetch_run_copy(ADDRESS, transport, directory)

        copy = RunCopy.open(ADDRESS, source)
        assert not copy.taken_awaiting_approval
        assert copy.jobs[1].conclusion == "success"
        assert "logs/job-1.txt" not in _saved(directory)
        assert logs_endpoint() in transport.endpoints

    def test_a_marked_copy_still_awaiting_approval_is_kept(self, directory):
        fetch_run_copy(ADDRESS, self.awaiting().transport(), directory)
        transport = self.awaiting().transport()

        fetch_run_copy(ADDRESS, transport, directory)

        assert transport.endpoints == [attempt_endpoint(), jobs_endpoint(1)]

    def test_a_marked_copy_now_running_a_job_is_refused_and_kept(
        self, source, directory
    ):
        fetch_run_copy(ADDRESS, self.awaiting().transport(), directory)
        running = FixtureRun(
            status="in_progress",
            pages=(
                (self.CHECK_CLI, unfinished_job(2, "Approve", "in_progress")),
            ),
        )

        with pytest.raises(RunNotCompletedError):
            fetch_run_copy(ADDRESS, running.transport(), directory)

        assert RunCopy.open(ADDRESS, source).taken_awaiting_approval

    def test_a_completed_copy_makes_no_request(self, directory):
        fetch_run_copy(ADDRESS, self.completed().transport(), directory)
        transport = RecordedTransport()

        fetch_run_copy(ADDRESS, transport, directory)

        assert transport.requests == []


def test_a_job_without_a_runner_did_not_run():
    assert not ApiJob.from_api(api_job(1, "a", runner_name=None)).ran
    assert not ApiJob.from_api(api_job(1, "a", runner_name="")).ran
    assert ApiJob.from_api(api_job(1, "a", runner_name="GitHub Actions 3")).ran


PRERELEASE_ID = 30
PRERELEASE_DIRECTORY = f"concurrency/job-{PRERELEASE_ID}"
WINDOW_RUNS_ENDPOINT = (
    f"repos/{REPOSITORY}/actions/workflows/11/runs?event=push&branch=main"
    "&created=2026-11-16T17:14:59Z..2026-12-16T17:44:59Z&per_page=100&page=1"
)
HOLDER_RUN = 6


def _holder_jobs_endpoint(run_id: int = HOLDER_RUN) -> str:
    return (
        f"repos/{REPOSITORY}/actions/runs/{run_id}/jobs"
        "?filter=all&per_page=100&page=1"
    )


def _group_run(*, prerelease_ran: bool = True) -> FixtureRun:
    return FixtureRun(
        event="push",
        pages=(
            (
                api_job(1, "Check cli"),
                api_job(
                    PRERELEASE_ID,
                    "Create prerelease",
                    runner_name="GitHub Actions 2" if prerelease_ran else None,
                    started_at="2026-12-16T17:44:59Z",
                    labels=("macos-latest",),
                ),
            ),
        ),
        archives={
            1: {
                "0_Check cli.txt": checkout_log(),
                "1_Create prerelease.txt": checkout_log(),
            }
        },
        workflows={HEAD_SHA: GROUP_WORKFLOW},
    )


def _windowed_runs(*runs: tuple[int, str]) -> bytes:
    return json.dumps(
        {
            "total_count": len(runs),
            "workflow_runs": [
                {"id": run_id, "updated_at": updated_at}
                for run_id, updated_at in runs
            ],
        }
    ).encode()


def _answer_the_lookup(
    transport: RecordedTransport, runs_endpoint: str = WINDOW_RUNS_ENDPOINT
) -> None:
    transport.answer(
        runs_endpoint,
        _windowed_runs(
            (HOLDER_RUN, "2026-12-16T18:00:00Z"),
            (5, "2026-12-01T00:00:00Z"),
        ),
    )
    transport.answer(
        _holder_jobs_endpoint(),
        jobs_page(
            [
                api_job(
                    60,
                    "Create prerelease",
                    started_at="2026-12-16T17:00:00Z",
                    completed_at="2026-12-16T17:40:00Z",
                )
            ]
        ),
    )


class TestHolderLookups:
    def test_a_group_job_that_ran_saves_its_holder_lookup(self, directory):
        transport = _group_run().transport()
        _answer_the_lookup(transport)

        fetch_run_copy(ADDRESS, transport, directory)

        assert {
            path for path in _saved(directory) if path.startswith("concurrency")
        } == {
            f"{PRERELEASE_DIRECTORY}/runs-page-1.json",
            f"{PRERELEASE_DIRECTORY}/run-{HOLDER_RUN}-jobs-page-1.json",
        }
        assert transport.endpoints[-2:] == [
            WINDOW_RUNS_ENDPOINT,
            _holder_jobs_endpoint(),
        ]
        assert len(transport.requests) == len(_manifest(directory)["files"])

    def test_a_skipped_group_job_needs_no_lookup(self, directory):
        fetch_run_copy(
            ADDRESS, _group_run(prerelease_ran=False).transport(), directory
        )

        assert not (directory / "concurrency").exists()

    def test_a_missing_runs_page_leaves_the_copy_incomplete(self, directory):
        transport = _group_run().transport()
        _answer_the_lookup(transport)
        fetch_run_copy(ADDRESS, transport, directory)
        runs_page = f"{PRERELEASE_DIRECTORY}/runs-page-1.json"
        (directory / runs_page).unlink()

        assert missing_files(ADDRESS, directory) == (runs_page,)

    def test_a_missing_candidates_jobs_page_leaves_the_copy_incomplete(
        self, directory
    ):
        transport = _group_run().transport()
        _answer_the_lookup(transport)
        fetch_run_copy(ADDRESS, transport, directory)
        (directory / "copy.json").unlink()
        jobs_page_path = (
            f"{PRERELEASE_DIRECTORY}/run-{HOLDER_RUN}-jobs-page-1.json"
        )
        (directory / jobs_page_path).unlink()

        assert missing_files(ADDRESS, directory) == (
            jobs_page_path,
            "copy.json",
        )

    def test_a_copy_saved_without_its_lookup_is_refused_offline(
        self, source, directory
    ):
        transport = _group_run().transport()
        _answer_the_lookup(transport)
        fetch_run_copy(ADDRESS, transport, directory)
        manifest = _manifest(directory)
        manifest["files"] = [
            file
            for file in manifest["files"]
            if not file["path"].startswith("concurrency")
        ]
        (directory / "copy.json").write_text(json.dumps(manifest))
        for saved in (directory / "concurrency").rglob("*.json"):
            saved.unlink()

        with pytest.raises(IncompleteRunCopyError, match=r"runs-page-1\.json"):
            RunCopy.open(ADDRESS, source)

    def test_an_opened_copy_gives_the_lookups_candidates(
        self, source, directory
    ):
        transport = _group_run().transport()
        _answer_the_lookup(transport)
        fetch_run_copy(ADDRESS, transport, directory)
        copy = RunCopy.open(ADDRESS, source)
        prerelease = next(
            job for job in copy.jobs if job.job_id == PRERELEASE_ID
        )

        [candidate] = copy.holder_candidates(prerelease)

        assert candidate.job_id == 60


def test_a_carried_over_group_job_waits_as_the_job_it_copies(directory):
    origin = api_job(
        PRERELEASE_ID,
        "Create prerelease",
        started_at="2026-12-16T17:20:00Z",
        labels=("macos-latest",),
    )
    run = FixtureRun(
        event="push",
        attempt=2,
        pages=(
            (
                api_job(
                    2,
                    "Check cli",
                    run_attempt=2,
                    created_at="2026-12-17T09:00:00Z",
                ),
                carried_over_job(31, "Create prerelease", origin=origin),
            ),
        ),
        all_pages=((api_job(1, "Check cli"), origin),),
        archives={
            1: {"1_Create prerelease.txt": checkout_log()},
            2: {"0_Check cli.txt": checkout_log()},
        },
        workflows={HEAD_SHA: GROUP_WORKFLOW},
    )
    transport = run.transport()
    _answer_the_lookup(
        transport,
        WINDOW_RUNS_ENDPOINT.replace(
            "2026-12-16T17:44:59Z", "2026-12-16T17:20:00Z"
        ),
    )
    directory = directory.parent / "attempt-2"

    fetch_run_copy(RunAddress(REPOSITORY, RUN_ID, 2), transport, directory)

    assert (directory / PRERELEASE_DIRECTORY / "runs-page-1.json").exists()


LAYOUT_V1 = CopySource(
    REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/layout-v1", writable=False
)
LAYOUT_V1_RUNS = [
    RunAddress("atomicinnovation/accelerator", 48501144593, 1),
    RunAddress("atomicinnovation/accelerator", 50686327383, 1),
    RunAddress(REPOSITORY, RUN_ID, 2),
]


def _preserved(address: RunAddress) -> Path:
    return LAYOUT_V1.attempt_directory(address.run_id, address.attempt)


class TestLayoutVersion1:
    def test_this_checkout_reads_and_writes_layout_version_1(self):
        assert LAYOUT_VERSION == 1

    @pytest.mark.parametrize("address", LAYOUT_V1_RUNS, ids=str)
    def test_a_preserved_copy_reads_back_to_its_record(self, address):
        copy = RunCopy.open(address, LAYOUT_V1)

        assert (
            record_text(read_run(copy, SIGNATURES))
            == (_preserved(address) / "record.json").read_text()
        )

    @pytest.mark.parametrize("address", LAYOUT_V1_RUNS, ids=str)
    def test_a_fetch_makes_the_requests_and_saves_the_files_it_recorded(
        self, tmp_path, address
    ):
        preserved = _preserved(address)
        recorded = _manifest(preserved)
        transport = RecordedTransport()
        for entry in recorded["files"]:
            transport.answer(
                entry["endpoint"],
                (preserved / entry["path"]).read_bytes(),
                MediaType(entry["accept"]),
            )
        directory = tmp_path / "copy"

        fetch_run_copy(address, transport, directory)

        assert _manifest(directory) == recorded
        assert _saved(directory) == _saved(preserved) - {"record.json"}
        for saved in _saved(directory):
            assert (directory / saved).read_bytes() == (
                preserved / saved
            ).read_bytes(), saved
