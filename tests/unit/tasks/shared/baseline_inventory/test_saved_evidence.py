import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from tasks.shared.baseline_inventory.choices import ApiRead, RecordedChoices
from tasks.shared.baseline_inventory.errors import (
    UnreadableSavedEvidenceError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    EVERY_WORKFLOW,
    READ_LOG,
    DateRange,
    ListedRun,
    ListingRequest,
    ListingScope,
    PullRequestCommit,
    SavedCopy,
    contending_jobs_path,
    contending_jobs_request,
    listing_path,
    read_api_reads,
    read_contending_jobs,
    read_listing,
    read_pull_request,
    read_saved_evidence,
)
from tests.unit.tasks.shared.baseline_inventory.inventory_fixture import (
    FIXTURE,
)
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    CONTENDING_RUN,
    api_read,
    choices_document,
    ci_run_read,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedCommit,
    SavedPullRequest,
    SavedRun,
    listed_run,
    saved_contending_jobs,
    saved_listing,
    saved_pull_request,
    saved_read_log,
    saved_run,
)
from tests.unit.tasks.shared.ci_timing.doubles import api_job

READ_LOG_SAMPLE = FIXTURE / "read-log-sample.jsonl"
SECOND_CONTENDING_RUN = "901/2"


def _choices(*contending: str) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(
            choices_document(
                contending_runs=[
                    {"run": run, "kind": "experiment"} for run in contending
                ]
            )
        )
    )


def test_a_contending_runs_jobs_page_has_its_own_path_and_request():
    assert contending_jobs_path("901/2") == Path(
        "contending-runs/901/attempt-2/jobs.json"
    )
    assert contending_jobs_request("901/2") == "jobs of 901/2"


def test_every_page_of_a_contending_runs_jobs_is_read(tmp_path):
    saved_contending_jobs(
        tmp_path,
        CONTENDING_RUN,
        [[api_job(1, "probe"), api_job(2, "probe")], [api_job(3, "probe")]],
    )

    jobs = read_contending_jobs(tmp_path, CONTENDING_RUN)

    assert [job.job_id for job in jobs] == [1, 2, 3]


def test_the_saved_evidence_holds_every_recorded_contending_runs_jobs(
    tmp_path,
):
    root = _evidence_root(tmp_path)
    saved_run(SavedRun(run_id=101, workflow="name: Main\n", jobs=()), root)
    saved_contending_jobs(
        root, SECOND_CONTENDING_RUN, [[api_job(2, "experiment")]]
    )

    evidence = read_saved_evidence(
        root, _choices(CONTENDING_RUN, SECOND_CONTENDING_RUN)
    )

    assert {
        run: [job.job_id for job in jobs]
        for run, jobs in evidence.contending_jobs.items()
    } == {CONTENDING_RUN: [1], SECOND_CONTENDING_RUN: [2]}


def _unreadable(root: Path) -> str:
    with pytest.raises(UnreadableSavedEvidenceError) as refused:
        read_saved_evidence(root, _choices(CONTENDING_RUN))
    return str(refused.value)


def _written(root: Path, text: str) -> Path:
    path = _evidence_root(root) / contending_jobs_path(CONTENDING_RUN)
    path.write_text(text)
    return path


def test_a_missing_jobs_page_is_refused_naming_it(tmp_path):
    (_evidence_root(tmp_path) / contending_jobs_path(CONTENDING_RUN)).unlink()

    message = _unreadable(tmp_path)

    assert str(tmp_path / contending_jobs_path(CONTENDING_RUN)) in message
    assert "; " in message


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        json.dumps({"total_count": 0, "jobs": []}),
        json.dumps([{"total_count": 1}]),
        json.dumps([{"total_count": 1, "jobs": [{"id": 1}]}]),
    ],
    ids=["not JSON", "not slurped", "a page without jobs", "an unreadable job"],
)
def test_an_unreadable_jobs_page_is_refused_naming_it(tmp_path, text):
    path = _written(tmp_path, text)

    assert str(path) in _unreadable(tmp_path)


def test_no_run_copy_is_taken_for_a_contending_run(tmp_path):
    root = _evidence_root(tmp_path)
    saved_run(SavedRun(run_id=101, workflow="name: Main\n", jobs=()), root)

    evidence = read_saved_evidence(root, _choices())

    assert set(evidence.contending_jobs) == {CONTENDING_RUN}


def test_every_line_of_the_read_log_sample_is_an_api_read():
    lines = READ_LOG_SAMPLE.read_text().splitlines()

    assert lines
    for line in lines:
        assert isinstance(ApiRead.model_validate_json(line), ApiRead), line


REPOSITORY_PATH = "repos/atomicinnovation/accelerator"
EVERY_WORKFLOW_REQUEST = (
    f"listing all-runs-1 {REPOSITORY_PATH}/actions/runs"
    "?created=2026-11-20..2026-11-30&per_page=100"
)
ONE_WORKFLOW_REQUEST = (
    f"listing main-runs-2 {REPOSITORY_PATH}/actions/workflows/main.yml/runs"
    "?created=2026-12-01..2026-12-22&per_page=100"
)


class TestAListingRequest:
    @pytest.mark.parametrize(
        ("request_text", "name", "scope", "first", "last"),
        [
            (
                EVERY_WORKFLOW_REQUEST,
                "all-runs-1",
                EVERY_WORKFLOW,
                date(2026, 11, 20),
                date(2026, 11, 30),
            ),
            (
                ONE_WORKFLOW_REQUEST,
                "main-runs-2",
                ListingScope("main.yml"),
                date(2026, 12, 1),
                date(2026, 12, 22),
            ),
        ],
        ids=["every workflow", "one workflow"],
    )
    def test_it_round_trips_through_its_name_scope_and_dates(
        self, request_text, name, scope, first, last
    ):
        parsed = ListingRequest.parse(request_text)

        assert parsed == ListingRequest(
            name=name,
            repository="atomicinnovation/accelerator",
            scope=scope,
            created=DateRange(first, last),
        )
        assert parsed.render() == request_text

    def test_its_query_is_read_in_any_order(self):
        reordered = ONE_WORKFLOW_REQUEST.replace(
            "?created=2026-12-01..2026-12-22&per_page=100",
            "?per_page=100&created=2026-12-01..2026-12-22",
        )

        assert ListingRequest.parse(reordered) == ListingRequest.parse(
            ONE_WORKFLOW_REQUEST
        )

    @pytest.mark.parametrize(
        "request_text",
        [
            "pull request 315",
            "listing main-runs-2",
            ONE_WORKFLOW_REQUEST.replace("/runs?", "/jobs?"),
            ONE_WORKFLOW_REQUEST.replace("created=", "updated="),
            ONE_WORKFLOW_REQUEST.replace("2026-12-22", "yesterday"),
            ONE_WORKFLOW_REQUEST + "&branch=main",
        ],
        ids=[
            "another request",
            "no path",
            "another resource",
            "no created range",
            "an unreadable date",
            "another parameter",
        ],
    )
    def test_a_request_in_any_other_form_is_unreadable(self, request_text):
        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            ListingRequest.parse(request_text)

        assert request_text in str(refused.value)

    def test_every_listing_request_in_the_read_log_sample_parses(self):
        requests = [
            ApiRead.model_validate_json(line).request
            for line in READ_LOG_SAMPLE.read_text().splitlines()
        ]
        listings = [each for each in requests if each.startswith("listing ")]

        assert listings
        for request in listings:
            assert ListingRequest.parse(request).render() == request


class TestAListing:
    def test_every_page_is_read_into_listed_runs(self, tmp_path):
        path = saved_listing(
            tmp_path,
            "main-runs-1",
            [
                listed_run(
                    7,
                    attempt=2,
                    head_branch="PP-1048-capture",
                    head_sha="a" * 40,
                    event="pull_request",
                    pull_requests=[315],
                    created_at="2026-12-20T10:00:00Z",
                    run_started_at="2026-12-20T11:00:00Z",
                    updated_at="2026-12-20T11:30:00Z",
                ),
                listed_run(8),
            ],
            page_size=1,
        )

        listing = read_listing(path)

        assert listing.total_counts == (2, 2)
        assert listing.runs[0] == ListedRun(
            run_id=7,
            latest_attempt=2,
            workflow_path=".github/workflows/main.yml",
            head_branch="PP-1048-capture",
            head_commit="a" * 40,
            event="pull_request",
            pull_requests=(315,),
            created_at=datetime(2026, 12, 20, 10, tzinfo=UTC),
            run_started_at=datetime(2026, 12, 20, 11, tzinfo=UTC),
            updated_at=datetime(2026, 12, 20, 11, 30, tzinfo=UTC),
        )
        assert [run.run_id for run in listing.runs] == [7, 8]

    @pytest.mark.parametrize(
        "text",
        [
            None,
            "not json",
            json.dumps({"total_count": 0, "workflow_runs": []}),
            json.dumps([]),
            json.dumps([{"total_count": 1}]),
            json.dumps([{"total_count": 1, "workflow_runs": [{"id": 1}]}]),
        ],
        ids=[
            "missing",
            "not JSON",
            "not slurped",
            "no page",
            "a page without runs",
            "an unreadable run",
        ],
    )
    def test_an_unreadable_listing_is_refused_naming_it(self, tmp_path, text):
        path = tmp_path / "main-runs-1.json"
        if text is not None:
            path.write_text(text)

        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            read_listing(path)

        assert str(path) in str(refused.value)


def _pull_request(**changes) -> SavedPullRequest:
    return SavedPullRequest(
        **{
            "number": 315,
            "head_branch": "PP-1048-capture",
            "title": "[PP-1048] Capture the slow build",
            "body": "Research the build.",
            "merged_at": "2026-12-21T12:00:00Z",
            "merge_commit": "c" * 40,
            "commits": [
                [SavedCommit("a" * 40, "Capture the build")],
                [SavedCommit("b" * 40, "Respond to review")],
            ],
        }
        | changes
    )


class TestAPullRequest:
    def test_it_is_read_with_every_commit_message_on_every_page(self, tmp_path):
        directory = saved_pull_request(tmp_path, _pull_request())

        pull_request = read_pull_request(directory)

        assert pull_request.number == 315
        assert pull_request.title == "[PP-1048] Capture the slow build"
        assert pull_request.body == "Research the build."
        assert pull_request.head_branch == "PP-1048-capture"
        assert pull_request.merged_at == datetime(2026, 12, 21, 12, tzinfo=UTC)
        assert pull_request.merge_commit == "c" * 40
        assert pull_request.commits == (
            PullRequestCommit("a" * 40, "Capture the build"),
            PullRequestCommit("b" * 40, "Respond to review"),
        )

    def test_an_open_pull_request_has_not_merged(self, tmp_path):
        directory = saved_pull_request(
            tmp_path, _pull_request(merged_at=None, body=None)
        )

        pull_request = read_pull_request(directory)

        assert pull_request.merged_at is None
        assert pull_request.body is None

    @pytest.mark.parametrize(
        ("name", "text"),
        [
            ("pull.json", None),
            ("commits.json", None),
            ("pull.json", "not json"),
            ("pull.json", json.dumps({"title": "no head"})),
            ("commits.json", json.dumps({"sha": "a" * 40})),
            ("commits.json", json.dumps([[{"sha": "a" * 40}]])),
        ],
        ids=[
            "a missing pull request",
            "missing commits",
            "a pull request that is not JSON",
            "a malformed pull request",
            "commits not slurped",
            "a commit without a message",
        ],
    )
    def test_an_unreadable_pull_request_is_refused_naming_the_file(
        self, tmp_path, name, text
    ):
        directory = saved_pull_request(tmp_path, _pull_request())
        path = directory / name
        if text is None:
            path.unlink()
        else:
            path.write_text(text)

        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            read_pull_request(directory)

        assert str(path) in str(refused.value)


class TestTheReadLog:
    def test_each_line_is_read_as_an_api_read(self, tmp_path):
        reads = [
            api_read("pull request 315"),
            ci_run_read("101/1"),
        ]
        path = saved_read_log(tmp_path, reads)

        assert read_api_reads(path) == tuple(
            ApiRead.model_validate_json(json.dumps(read)) for read in reads
        )

    def test_a_line_that_is_not_an_api_read_is_refused_naming_it(
        self, tmp_path
    ):
        path = saved_read_log(tmp_path, [api_read("pull request 315")])
        path.write_text(path.read_text() + '{"request": "half a read"}\n')

        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            read_api_reads(path)

        assert f"{path}, line 2" in str(refused.value)

    def test_a_missing_read_log_is_refused_naming_it(self, tmp_path):
        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            read_api_reads(tmp_path / READ_LOG)

        assert str(tmp_path / READ_LOG) in str(refused.value)


LISTING_READ = api_read(
    "listing main-runs-1 repos/atomic/accelerator/actions/workflows/main.yml/"
    "runs?created=2026-12-01..2026-12-21&per_page=100",
    ended_at="2026-12-21T09:31:30Z",
)


def _evidence_root(root: Path, *, reads=(LISTING_READ,)) -> Path:
    saved_listing(root, "main-runs-1", [listed_run(101)])
    saved_pull_request(root, _pull_request(number=250))
    saved_pull_request(root, _pull_request(number=260))
    saved_contending_jobs(root, CONTENDING_RUN, [[api_job(1, "probe")]])
    saved_read_log(root, list(reads))
    return root


def _evidence_choices(**changes) -> RecordedChoices:
    return RecordedChoices.model_validate_json(
        json.dumps(choices_document(**changes))
    )


class TestTheSavedEvidence:
    def test_it_loads_the_named_listings_with_their_reads(self, tmp_path):
        evidence = read_saved_evidence(
            _evidence_root(tmp_path), _evidence_choices()
        )

        listing = evidence.listings["main-runs-1"]
        assert [run.run_id for run in listing.runs] == [101]
        assert listing.read == ApiRead.model_validate_json(
            json.dumps(LISTING_READ)
        )
        assert listing.path == tmp_path / listing_path("main-runs-1")

    def test_a_listing_no_choice_names_is_not_loaded(self, tmp_path):
        root = _evidence_root(tmp_path)
        saved_listing(root, "main-runs-0", [])

        evidence = read_saved_evidence(root, _evidence_choices())

        assert set(evidence.listings) == {"main-runs-1"}

    def test_it_loads_every_saved_pull_request_and_the_read_log(self, tmp_path):
        root = _evidence_root(tmp_path)
        saved_pull_request(root, _pull_request(number=999))

        evidence = read_saved_evidence(root, _evidence_choices())

        assert set(evidence.pull_requests) == {250, 260, 999}
        assert evidence.read_log == (
            ApiRead.model_validate_json(json.dumps(LISTING_READ)),
        )

    def test_it_counts_the_files_each_copy_lists(self, tmp_path):
        root = _evidence_root(tmp_path)
        saved_run(SavedRun(run_id=101, workflow="name: Main\n", jobs=()), root)
        manifest = json.loads(
            (root / "101" / "attempt-1" / "copy.json").read_text()
        )

        evidence = read_saved_evidence(root, _evidence_choices())

        assert evidence.copies == {
            "101/1": SavedCopy("101/1", len(manifest["files"]))
        }

    def test_every_evidence_file_is_held_with_its_digest_and_request(
        self, tmp_path
    ):
        root = _evidence_root(tmp_path)

        evidence = read_saved_evidence(root, _evidence_choices())

        assert {
            (file.path.as_posix(), file.request) for file in evidence.files
        } == {
            ("listings/main-runs-1.json", "listing main-runs-1"),
            ("pull-requests/250/pull.json", "pull request 250"),
            ("pull-requests/250/commits.json", "pull request 250 commits"),
            ("pull-requests/260/pull.json", "pull request 260"),
            ("pull-requests/260/commits.json", "pull request 260 commits"),
            ("contending-runs/900/attempt-1/jobs.json", "jobs of 900/1"),
            ("reads/api-reads.jsonl", None),
        }
        for file in evidence.files:
            content = (root / file.path).read_bytes()
            assert file.digest == (
                f"sha256:{hashlib.sha256(content).hexdigest()}"
            )

    @pytest.mark.parametrize(
        "reads",
        [(), (LISTING_READ, LISTING_READ)],
        ids=["no read", "two reads"],
    )
    def test_a_file_named_by_no_read_or_two_holds_no_read(
        self, tmp_path, reads
    ):
        evidence = read_saved_evidence(
            _evidence_root(tmp_path, reads=reads), _evidence_choices()
        )

        assert evidence.listings["main-runs-1"].read is None

    def test_a_failed_read_names_no_file(self, tmp_path):
        failed = LISTING_READ | {"outcome": "failed"}
        evidence = read_saved_evidence(
            _evidence_root(tmp_path, reads=(failed, LISTING_READ)),
            _evidence_choices(),
        )

        assert evidence.listings["main-runs-1"].read is not None

    def test_a_saved_jobs_page_no_choice_records_is_loaded(self, tmp_path):
        root = _evidence_root(tmp_path)
        saved_contending_jobs(
            root, SECOND_CONTENDING_RUN, [[api_job(2, "experiment")]]
        )

        evidence = read_saved_evidence(root, _evidence_choices())

        assert set(evidence.contending_jobs) == {
            CONTENDING_RUN,
            SECOND_CONTENDING_RUN,
        }

    @pytest.mark.parametrize(
        ("changes", "missing"),
        [
            (
                {
                    "pull_request_evidence": [
                        {"run": "102/2", "pull_request": 251, "evidence": "e"}
                    ]
                },
                "pull-requests/251",
            ),
            (
                {
                    "children_checked": {
                        "items": ["PP-1015"],
                        "improvements": [
                            {
                                "item": "PP-1015",
                                "number": 3,
                                "pull_request": 261,
                            }
                        ],
                        "checked_at": "2026-12-21T09:30:00Z",
                    }
                },
                "pull-requests/261",
            ),
        ],
        ids=["pull-request evidence", "an improvement"],
    )
    def test_a_named_pull_request_with_no_saved_directory_is_refused(
        self, tmp_path, changes, missing
    ):
        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            read_saved_evidence(
                _evidence_root(tmp_path), _evidence_choices(**changes)
            )

        assert str(tmp_path / missing) in str(refused.value)

    def test_a_missing_named_listing_is_refused_naming_it(self, tmp_path):
        root = _evidence_root(tmp_path)
        (root / listing_path("main-runs-1")).unlink()

        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            read_saved_evidence(root, _evidence_choices())

        assert str(root / listing_path("main-runs-1")) in str(refused.value)

    def test_a_copy_whose_manifest_is_unreadable_is_refused_naming_it(
        self, tmp_path
    ):
        root = _evidence_root(tmp_path)
        saved_run(SavedRun(run_id=101, workflow="name: Main\n", jobs=()), root)
        manifest = root / "101" / "attempt-1" / "copy.json"
        manifest.write_text('{"files": "none"}')

        with pytest.raises(UnreadableSavedEvidenceError) as refused:
            read_saved_evidence(root, _evidence_choices())

        assert str(manifest) in str(refused.value)
