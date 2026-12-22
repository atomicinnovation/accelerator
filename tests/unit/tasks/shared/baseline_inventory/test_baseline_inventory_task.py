import hashlib
import json
import shutil
import tomllib
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from invoke import Context, Exit
from invoke.parser import Parser, ParserContext

import tasks.measure as measure_module
import tasks.shared.baseline_inventory.index_document as index_document_module
from tasks.measure import baseline_inventory as baseline_inventory_task
from tasks.shared.baseline_inventory import wiring as baseline_inventory_wiring
from tasks.shared.baseline_inventory.choices import (
    CHOICES_FILE_NAME,
    Merged,
    RecordedChoices,
    read_choices,
)
from tasks.shared.baseline_inventory.copy_digest import copy_digest
from tasks.shared.baseline_inventory.errors import (
    AncestryContradictionError,
    BaselineInventoryRefusedError,
    ForeignWorkflowRunError,
    IncompleteRecordedChoicesError,
    LaneCountMismatchError,
    LaneIdentitiesNotReportedError,
    MisrecordedCutOffError,
    QualifyingRunLeftOutError,
    RemedyKind,
    RunnerLabelsChangedError,
    RunOutsideWindowError,
    StaleBaselineInventoryError,
    StaleCheckError,
    SupersededOpeningMarkerError,
    UnqualifiedRunInSetError,
    UnreadableJobOsError,
    UnreadableNamedRunError,
    UnreadableRecordedChoicesError,
    UnreadableSavedEvidenceError,
    UnresolvableRunnerLabelsError,
)
from tasks.shared.baseline_inventory.index_document import (
    INDEX_FILE_NAME,
    INDEX_FORMAT_VERSION,
)
from tasks.shared.baseline_inventory.regeneration import (
    InventorySources,
    inventory_files,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    contending_jobs_path,
)
from tasks.shared.ci_timing import wiring as ci_timing_wiring
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    INVENTORY_FORMAT_VERSION,
    BaselineInventory,
    LaneKey,
    LaneSource,
    NotRun,
    NotRunReason,
    Pipeline,
    PipelineVenue,
    ScheduledWorkflowVenue,
    read_inventory,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import NoSavedCopyError
from tasks.shared.ci_timing.locations import CI_COPIES_ROOT
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.paths import MEASUREMENTS_RELATIVE, REPO_ROOT
from tests.unit.tasks.shared.baseline_inventory.check_runs import (
    GUARD_FILE,
    GUARD_WORKFLOW,
    OPEN_ISSUES_CONDITION,
)
from tests.unit.tasks.shared.baseline_inventory.index_format_probe import (
    index_format_probe,
)
from tests.unit.tasks.shared.baseline_inventory.inventory_fixture import (
    BASELINE_MAIN_RUN,
    CHOICES,
    CONTENDING_RUN,
    COPIES,
    EXPECTED,
    FORMAT_DIGESTS,
    LATER_PULL_REQUEST_RUN,
    OLDER_MAIN_RUN,
    RELEASE_CONDITION,
    baseline_main_run,
    inventory_fixture_runs,
    later_pull_request_run,
    latest_main_run,
    left_out_on_5_cpus,
    runtime_pin_guard_run,
    save_inventory_fixture_runs,
    unit_tests_output,
    unit_tests_output_missing_a_test_line,
    unit_tests_output_with_no_summary,
)
from tests.unit.tasks.shared.baseline_inventory.saved_runs import SavedRun
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    isolate,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    SIGNATURES,
    RecordedTransport,
)

COMMITTED_INVENTORY = REPO_ROOT / MEASUREMENTS_RELATIVE / INVENTORY_FILE_NAME


class _NoCommits:
    def has_commit(self, commit: str) -> bool:
        return False

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        raise AssertionError("no commit is present to compare")


@pytest.fixture
def transport(monkeypatch) -> RecordedTransport:
    silent = RecordedTransport()
    monkeypatch.setattr(ci_timing_wiring, "live_transport", lambda: silent)
    return silent


@pytest.fixture
def absent_commits(monkeypatch) -> None:
    monkeypatch.setattr(
        baseline_inventory_wiring, "live_ancestry", lambda root: _NoCommits()
    )


def _regenerate(
    output: Path,
    *,
    copies: Path = COPIES,
    choices: Path = CHOICES,
    check: bool = False,
) -> None:
    baseline_inventory_task(
        Context(),
        copies=str(copies),
        choices=str(choices),
        output=str(output),
        check=check,
    )


def _refusal_of(error: type[Exception], output: Path, **arguments) -> Exit:
    with pytest.raises(Exit) as refusal:
        _regenerate(output, **arguments)
    assert refusal.value.code == 1
    assert isinstance(refusal.value.__cause__, error), refusal.value
    return refusal.value


def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _choices_with(path: Path, **changes) -> Path:
    choices = read_choices(CHOICES).model_copy(update=changes)
    path.write_text(choices.model_dump_json(indent=2))
    return path


def _uncontended_choices(path: Path) -> Path:
    return _choices_with(path, contending_runs=())


def _with_job(run: SavedRun, name: str, **changes) -> SavedRun:
    return replace(
        run,
        jobs=tuple(
            replace(job, **changes) if job.name == name else job
            for job in run.jobs
        ),
    )


def _with_unit_tests_output(
    run: SavedRun, job_name: str, output: list[str]
) -> SavedRun:
    [job] = [job for job in run.jobs if job.name == job_name]
    [step] = job.steps
    tasks = tuple(
        replace(task, output=output) if task.name == "test:unit:tasks" else task
        for task in step.tasks
    )
    return _with_job(run, job_name, steps=(replace(step, tasks=tasks),))


def _copies_with(root: Path, *changed: SavedRun) -> Path:
    replacing = {(run.run_id, run.attempt): run for run in changed}
    return save_inventory_fixture_runs(
        root,
        [
            replacing.get((run.run_id, run.attempt), run)
            for run in inventory_fixture_runs()
        ],
    )


class TestRegeneration:
    def test_the_fixture_regenerates_byte_for_byte(
        self, transport, absent_commits, tmp_path, capsys
    ):
        _regenerate(tmp_path)

        for name in (INVENTORY_FILE_NAME, INDEX_FILE_NAME):
            assert (tmp_path / name).read_bytes() == (
                EXPECTED / name
            ).read_bytes(), name
        assert capsys.readouterr().err == "API requests: 0\n"
        assert transport.requests == []

    def test_each_written_file_is_named(
        self, transport, absent_commits, tmp_path, capsys
    ):
        _regenerate(tmp_path)

        assert capsys.readouterr().out == (
            f"Wrote {tmp_path / INVENTORY_FILE_NAME}\n"
            f"Wrote {tmp_path / INDEX_FILE_NAME}\n"
        )

    def test_the_written_inventory_reads_back_as_assembled(
        self, transport, absent_commits, tmp_path
    ):
        _regenerate(tmp_path)

        assembled = inventory_files(
            InventorySources(
                copies=CopySource(COPIES, writable=False),
                choices=CHOICES,
                signatures=SIGNATURES,
            ),
            transport,
            _NoCommits(),
        )
        assert read_inventory(tmp_path / INVENTORY_FILE_NAME) == (
            assembled.inventory
        )

    @pytest.mark.skipif(
        not COMMITTED_INVENTORY.exists(),
        reason="no baseline inventory is committed under meta/measurements/",
    )
    def test_the_committed_inventory_is_readable(self):
        assert isinstance(
            read_inventory(COMMITTED_INVENTORY), BaselineInventory
        )

    def test_the_committed_copies_are_what_the_fixture_runs_save(
        self, tmp_path
    ):
        saved = save_inventory_fixture_runs(tmp_path / "copies")

        assert _files(COPIES) == _files(saved)

    def test_the_default_copies_root_is_read_only(
        self, absent_commits, monkeypatch, tmp_path
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        captured: list[InventorySources] = []

        class _SourcesCapturedError(Exception):
            pass

        def capture(sources, transport, ancestry):
            captured.append(sources)
            raise _SourcesCapturedError

        monkeypatch.setattr(measure_module, "inventory_files", capture)

        with pytest.raises(_SourcesCapturedError):
            baseline_inventory_task(Context())

        [sources] = captured
        assert sources.copies == CopySource(
            tmp_path / CI_COPIES_ROOT, writable=False, filled_by_ci_run=True
        )
        assert sources.choices == (
            tmp_path / MEASUREMENTS_RELATIVE / CHOICES_FILE_NAME
        )

    def test_a_run_missing_from_the_default_root_is_fetched_with_ci_run(
        self, transport, absent_commits, monkeypatch, tmp_path, capsys
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        first = min(read_choices(CHOICES).accounted_runs)
        choices = _uncontended_choices(tmp_path / "choices.json")

        with pytest.raises(Exit) as refusal:
            baseline_inventory_task(
                Context(), choices=str(choices), output=str(tmp_path)
            )

        assert isinstance(refusal.value.__cause__, UnreadableNamedRunError)
        assert isinstance(refusal.value.__cause__.__cause__, NoSavedCopyError)
        assert f"mise run measure:ci-run {first}" in str(refusal.value.message)
        assert capsys.readouterr().err == "API requests: 0\n"
        assert transport.requests == []

    def test_the_default_root_named_explicitly_is_fetched_with_ci_run(
        self, transport, absent_commits, monkeypatch, tmp_path
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)

        refusal = _refusal_of(
            UnreadableNamedRunError,
            tmp_path / "out",
            copies=tmp_path / CI_COPIES_ROOT,
            choices=_uncontended_choices(tmp_path / "choices.json"),
        )

        assert "mise run measure:ci-run" in str(refusal.message)

    def test_a_run_missing_from_a_preserved_root_is_preserved_again(
        self, transport, absent_commits, tmp_path
    ):
        refusal = _refusal_of(
            UnreadableNamedRunError,
            tmp_path / "out",
            copies=tmp_path / "preserved",
            choices=_uncontended_choices(tmp_path / "choices.json"),
        )

        assert f"preserve the copy under {tmp_path / 'preserved'} again" in str(
            refusal.message
        )

    def test_it_writes_to_the_measurements_directory_by_default(
        self, transport, monkeypatch, tmp_path
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        roots: list[Path] = []

        def ancestry_of(root):
            roots.append(root)
            return _NoCommits()

        monkeypatch.setattr(
            baseline_inventory_wiring, "live_ancestry", ancestry_of
        )

        baseline_inventory_task(
            Context(), copies=str(COPIES), choices=str(CHOICES)
        )

        assert roots == [tmp_path]
        assert (tmp_path / MEASUREMENTS_RELATIVE / INVENTORY_FILE_NAME).exists()
        assert (tmp_path / MEASUREMENTS_RELATIVE / INDEX_FILE_NAME).exists()

    def test_its_flags_are_parsed(self):
        context = ParserContext(
            name="measure.baseline-inventory",
            args=baseline_inventory_task.get_arguments(),
        )
        [parsed] = Parser(contexts=[context]).parse_argv(
            [
                "measure.baseline-inventory",
                "--copies",
                "c",
                "--choices",
                "k.json",
                "--output",
                "o",
                "--check",
            ]
        )

        assert parsed.args.copies.value == "c"
        assert parsed.args.choices.value == "k.json"
        assert parsed.args.output.value == "o"
        assert parsed.args.check.value is True


def _digest(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _index_format_digest(root: Path) -> str:
    return _digest(index_format_probe(root).encode())


class TestTheFormatDigests:
    @pytest.fixture(scope="class")
    def digests(self) -> dict:
        return tomllib.loads(FORMAT_DIGESTS.read_text())

    def test_the_format_versions_are_pinned(self):
        assert (INVENTORY_FORMAT_VERSION, INDEX_FORMAT_VERSION) == (1, 2)

    def test_every_merged_format_keeps_its_digest(self, digests):
        assert digests["index"]["1"] == (
            "sha256:d0af31251688f42c990ab2515f7922c1dd6b59ccd8ac2a221a0906cf72163376"
        )
        assert set(digests["inventory"]) == {"1"}

    def test_the_inventory_format_is_its_schemas_digest(self, digests):
        schema = json.dumps(
            BaselineInventory.model_json_schema(), sort_keys=True
        )

        assert digests["inventory"][str(INVENTORY_FORMAT_VERSION)] == _digest(
            schema.encode()
        )

    def test_the_index_format_is_its_probes_digest(self, digests, tmp_path):
        pinned = digests["index"].get(str(INDEX_FORMAT_VERSION))
        probed = _index_format_digest(tmp_path)

        assert pinned == probed, (
            f"the index renders differently, as {probed}: bump "
            f"INDEX_FORMAT_VERSION and add its digest to {FORMAT_DIGESTS}, "
            f"as tasks/README.md's Baseline inventory section says"
        )

    def test_a_fixture_data_change_leaves_the_index_format_as_it_was(
        self, transport, absent_commits, digests, tmp_path
    ):
        copies = _copies_with(
            tmp_path / "copies",
            replace(_older_main_run(), head_sha="f" * 40),
        )

        _regenerate(tmp_path / "output", copies=copies)

        assert (tmp_path / "output" / INDEX_FILE_NAME).read_bytes() != (
            EXPECTED / INDEX_FILE_NAME
        ).read_bytes()
        assert (
            _index_format_digest(tmp_path / "probe")
            == (digests["index"][str(INDEX_FORMAT_VERSION)])
        )

    def test_a_change_to_how_the_index_renders_changes_its_format(
        self, digests, monkeypatch, tmp_path
    ):
        heading = index_document_module._Document.heading
        monkeypatch.setattr(
            index_document_module._Document,
            "heading",
            lambda document, level, text: heading(
                document, level, text.upper()
            ),
        )

        assert (
            _index_format_digest(tmp_path)
            != (digests["index"][str(INDEX_FORMAT_VERSION)])
        )


class TestCheck:
    @pytest.fixture
    def expected(self, tmp_path) -> Path:
        return Path(shutil.copytree(EXPECTED, tmp_path / "expected"))

    def test_up_to_date_files_pass_and_are_left_as_they_were(
        self, transport, absent_commits, capsys
    ):
        before = _files(EXPECTED)

        _regenerate(EXPECTED, check=True)

        assert _files(EXPECTED) == before
        captured = capsys.readouterr()
        assert captured.out == (
            f"Checked {EXPECTED / INVENTORY_FILE_NAME}\n"
            f"Checked {EXPECTED / INDEX_FILE_NAME}\n"
        )
        assert captured.err == "API requests: 0\n"

    @pytest.mark.parametrize("name", [INVENTORY_FILE_NAME, INDEX_FILE_NAME])
    def test_a_file_one_byte_off_is_stale_and_left_as_it_was(
        self, transport, absent_commits, expected, name
    ):
        stale = expected / name
        content = bytearray(stale.read_bytes())
        content[-2] ^= 1
        stale.write_bytes(bytes(content))

        refusal = _refusal_of(StaleBaselineInventoryError, expected, check=True)

        assert str(stale) in str(refusal.message)
        assert stale.read_bytes() == bytes(content)

    def test_the_stale_remedy_reruns_with_the_paths_it_checked(
        self, transport, absent_commits, expected
    ):
        (expected / INDEX_FILE_NAME).write_text("stale\n")

        refusal = _refusal_of(StaleBaselineInventoryError, expected, check=True)

        assert (
            f"run mise run measure:baseline-inventory -- --copies {COPIES} "
            f"--choices {CHOICES} --output {expected} and commit both files"
        ) in str(refusal.message)

    def test_a_missing_index_is_stale(
        self, transport, absent_commits, expected
    ):
        (expected / INDEX_FILE_NAME).unlink()

        refusal = _refusal_of(StaleBaselineInventoryError, expected, check=True)

        assert str(expected / INDEX_FILE_NAME) in str(refusal.message)
        assert not (expected / INDEX_FILE_NAME).exists()


class TestAncestryAgainstPresentCommits:
    @pytest.fixture
    def repository(self, monkeypatch, tmp_path) -> GitRepository:
        isolate(monkeypatch, tmp_path)
        repository = GitRepository(tmp_path / "repo")
        live = baseline_inventory_wiring.live_ancestry
        monkeypatch.setattr(
            baseline_inventory_wiring,
            "live_ancestry",
            lambda root: live(repository.root),
        )
        return repository

    @pytest.fixture
    def choices(self, repository, tmp_path) -> Path:
        marker = repository.commit({"marker.txt": "PP-1033"}, "PP-1033")
        recorded = read_choices(CHOICES)
        return _choices_with(
            tmp_path / "choices.json",
            ancestry_markers=tuple(
                _with_commit(entry, marker)
                if entry.name == "PP-1033"
                else entry
                for entry in recorded.ancestry_markers
            ),
        )

    def test_a_recorded_containment_the_repository_contradicts_fails(
        self, transport, repository, choices, tmp_path
    ):
        run_commit = repository.commit({"run.txt": "run"}, "the run")
        copies = _copies_with(
            tmp_path / "copies",
            replace(_older_main_run(), head_sha=run_commit),
        )

        refusal = _refusal_of(
            AncestryContradictionError,
            tmp_path / "output",
            copies=copies,
            choices=choices,
        )

        assert OLDER_MAIN_RUN in str(refusal.message)

    def test_a_run_whose_commit_is_absent_keeps_its_recorded_value(
        self, transport, repository, choices, tmp_path
    ):
        _regenerate(tmp_path / "output", choices=choices)

        assert (tmp_path / "output" / INVENTORY_FILE_NAME).exists()


def _with_commit(marker, commit: str):
    return marker.model_copy(
        update={
            "merge": Merged(
                commit=commit, merged_at=datetime(2026, 12, 14, tzinfo=UTC)
            )
        }
    )


def _older_main_run() -> SavedRun:
    [run] = [
        run
        for run in inventory_fixture_runs()
        if f"{run.run_id}/{run.attempt}" == OLDER_MAIN_RUN
    ]
    return run


UBUNTU_UNIT_TESTS = "Run unit tests (ubuntu-latest)"
MACOS_UNIT_TESTS = "Run unit tests (macos-latest)"


class TestRefusalsACopyCanProduce:
    def test_a_lane_source_leg_whose_tests_disagree_with_its_summary(
        self, transport, absent_commits, tmp_path
    ):
        copies = _copies_with(
            tmp_path / "copies",
            _with_unit_tests_output(
                baseline_main_run(),
                UBUNTU_UNIT_TESTS,
                unit_tests_output_missing_a_test_line(unit_tests_output()),
            ),
        )

        _refusal_of(
            LaneIdentitiesNotReportedError, tmp_path / "out", copies=copies
        )

    def test_a_lane_source_leg_whose_runner_printed_no_summary(
        self, transport, absent_commits, tmp_path
    ):
        copies = _copies_with(
            tmp_path / "copies",
            _with_unit_tests_output(
                baseline_main_run(),
                UBUNTU_UNIT_TESTS,
                unit_tests_output_with_no_summary(unit_tests_output()),
            ),
        )

        _refusal_of(LaneCountMismatchError, tmp_path / "out", copies=copies)

    def test_a_run_in_the_set_that_does_not_qualify(
        self, transport, absent_commits, tmp_path
    ):
        copies = _copies_with(
            tmp_path / "copies",
            _with_job(later_pull_request_run(), MACOS_UNIT_TESTS, cpus=5),
        )

        refusal = _refusal_of(
            UnqualifiedRunInSetError, tmp_path / "out", copies=copies
        )

        assert LATER_PULL_REQUEST_RUN in str(refusal.message)

    def test_a_pull_request_run_in_the_set_with_no_evidence(
        self, transport, absent_commits, tmp_path
    ):
        recorded = read_choices(CHOICES)
        choices = _choices_with(
            tmp_path / "choices.json",
            pull_request_evidence=tuple(
                evidence
                for evidence in recorded.pull_request_evidence
                if evidence.run != LATER_PULL_REQUEST_RUN
            ),
        )

        refusal = _refusal_of(
            IncompleteRecordedChoicesError, tmp_path / "out", choices=choices
        )

        assert LATER_PULL_REQUEST_RUN in str(refusal.message)


@pytest.fixture(scope="module")
def inventory() -> BaselineInventory:
    return read_inventory(EXPECTED / INVENTORY_FILE_NAME)


@pytest.fixture(scope="module")
def index() -> str:
    return (EXPECTED / INDEX_FILE_NAME).read_text()


def _section(index: str, heading: str) -> list[str]:
    lines = index.splitlines()
    start = lines.index(heading)
    level = len(heading.split(" ", maxsplit=1)[0])
    section = []
    for line in lines[start + 1 :]:
        marker = line.split(" ", maxsplit=1)[0]
        if set(marker) == {"#"} and len(marker) <= level:
            break
        section.append(line)
    return section


def _check(inventory: BaselineInventory, key: str):
    [check] = [check for check in inventory.checks if check.key.text == key]
    return check


class TestTheFixturesDerivedFacts:
    def test_the_baseline_and_check_source_runs(self, inventory):
        assert inventory.baseline_main_run == BASELINE_MAIN_RUN
        assert {
            pipeline.pipeline: pipeline.check_source
            for pipeline in inventory.pipelines
        } == {
            Pipeline.MAIN: BASELINE_MAIN_RUN,
            Pipeline.PULL_REQUEST: LATER_PULL_REQUEST_RUN,
        }

    def test_the_lane_source_runs_beyond_the_baseline(self, inventory):
        assert inventory.lane_sources_beyond_baseline() == (
            LaneSource(
                run=OLDER_MAIN_RUN,
                lanes=(
                    LaneKey(
                        leaf="test:e2e:visualiser:docker",
                        os=OperatingSystem.UBUNTU,
                    ),
                ),
            ),
            LaneSource(
                run=LATER_PULL_REQUEST_RUN,
                lanes=(
                    LaneKey(leaf="test:unit:cli", os=OperatingSystem.UBUNTU),
                ),
            ),
        )

    def test_check_clis_steps_are_attributed_in_the_check_source_run(
        self, index
    ):
        steps = _section(index, "#### Steps of pull request")

        for row in (
            "| Check cli | Checkout code | `actions/checkout@v4` |  "
            "| `actions/checkout@v4` |",
            "| Check cli | Run cli checks | `mise run cli:check` "
            "| `format:cli` (as a dependency), `lint:cli` (as a dependency) "
            "|  |",
            "| Check cli | Run cli unit tests | `mise run test:unit` "
            "| `test:unit:cli` (as a dependency) |  |",
            "| Check cli | Check licences "
            "| `mise run deny:check && cargo tree` | `deny:check` "
            "| `mise run deny:check && cargo tree` |",
        ):
            assert row in steps, row

    def test_check_clis_check_keys(self, inventory):
        assert sorted(
            check.key.text
            for check in inventory.checks
            if check.jobs == ("Check cli",)
        ) == [
            "ubuntu|step|actions/checkout@v4",
            "ubuntu|step|mise%20run%20deny:check%20&&%20cargo%20tree",
            "ubuntu|task|deny:check",
            "ubuntu|task|format:cli",
            "ubuntu|task|lint:cli",
        ]

    def test_no_step_naming_only_mise_tasks_is_keyed(self, inventory):
        keys = {check.key.text for check in inventory.checks}

        assert "ubuntu|step|mise%20run%20test:unit" not in keys
        assert "ubuntu|step|mise%20run%20cli:check" not in keys

    def test_a_task_mise_ran_as_a_dependency_is_keyed_and_marked(
        self, inventory, index
    ):
        keys = {check.key.text for check in inventory.checks}

        assert {
            "ubuntu|task|deps:install:python",
            "macos|task|deps:install:python",
        } <= keys
        assert (
            "| Run unit tests (ubuntu-latest) | Run unit tests "
            "| `mise run test:unit:tasks` "
            "| `deps:install:python` (as a dependency), `test:unit:tasks` "
            "|  |"
        ) in _section(index, "#### Steps of push to main")

    def test_the_arm_legs_cpus_and_rust_cache_in_each_run(self, index):
        arm = "| Test frontend (ubuntu-24.04-arm) | ubuntu"
        rows = [
            row
            for heading in (
                "#### Jobs of pull request",
                "#### Jobs of push to main",
            )
            for row in _section(index, heading)
            if row.startswith(arm)
        ]

        assert rows == [
            f"{arm} | 102/1 | 4 | `v0-rust-frontend-Linux-arm64-102` "
            "restored from `v0-rust-frontend-Linux-arm64-102` (full match); "
            "not saved |",
            f"{arm} | 106/1 | 2 | `v0-rust-frontend-Linux-arm64-106` "
            "not restored; saved |",
            f"{arm} | 101/1 | 2 | `v0-rust-frontend-Linux-arm64-101` "
            "restored from `v0-rust-frontend` (partial match); saved |",
            f"{arm} | 103/2 | 2 | `v0-rust-frontend-Linux-arm64-103` "
            "not restored; saved |",
            f"{arm} | 107/1 | 4 | `v0-rust-frontend-Linux-arm64-107` "
            "restored from `v0-rust-frontend-Linux-arm64-107` (full match); "
            "not saved |",
        ]

    def test_a_check_only_an_older_main_run_ran_is_listed_with_it(self, index):
        assert (
            "| ubuntu | task `build:visualiser:docker` | 101/1 "
            "| Test visualiser in Docker |"
        ) in _section(index, "#### Checks from other runs of push to main")

    def test_approve_release_and_release_did_not_run(self, inventory):
        assert _check(inventory, "ubuntu|step|echo%20approved").not_run == (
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
                condition=RELEASE_CONDITION,
                needs=(),
            ),
        )
        assert _check(inventory, "macos|task|release:publish").not_run == tuple(
            NotRun(
                venue=PipelineVenue(pipeline=pipeline),
                job="Create release",
                step=None,
                reason=NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED,
                condition=None,
                needs=("approve-release",),
            )
            for pipeline in (Pipeline.PULL_REQUEST, Pipeline.MAIN)
        )

    def test_the_scheduled_runs_skipped_step_did_not_run(self, inventory):
        assert _check(inventory, "ubuntu|task|vendor:open-issues").not_run == (
            NotRun(
                venue=ScheduledWorkflowVenue(workflow=GUARD_FILE),
                job="Guard vendored runtime pins",
                step="Open finding issues",
                reason=NotRunReason.CONDITION_NOT_MET,
                condition=OPEN_ISSUES_CONDITION,
                needs=(),
            ),
        )

    def test_each_copy_digest_is_its_directorys(self, index):
        rows = [
            row
            for row in _section(index, "### Copy digests")
            if "`sha256:" in row
        ]
        source = CopySource(COPIES, writable=False)

        assert len(rows) == len(inventory_fixture_runs())
        for row in rows:
            run, digest = (
                cell.strip(" `") for cell in row.strip("|").split("|")
            )
            run_id, attempt = map(int, run.split("/"))
            assert digest == copy_digest(
                source.attempt_directory(run_id, attempt)
            ), run


class TestTheHandComputedFigures:
    def test_both_frontend_legs_execution_under_the_ubuntu_stratum(self, index):
        stratum = _section(index, "### push to main, stratum ubuntu")

        assert (
            "| `job:Test frontend (ubuntu-24.04-arm)` | seconds "
            "| 80 | 60 | 90 | 3 |"
        ) in stratum
        assert (
            "| `job:Test frontend (ubuntu-latest)` | seconds "
            "| 40 | 40 | 50 | 3 |"
        ) in stratum

    def test_a_task_over_an_even_number_of_runs_takes_the_mean_of_the_two(
        self, index
    ):
        assert (
            "| `task:Check cli/format:cli` | seconds "
            "| 12.875 | 12.5 | 13.25 | 2 |"
        ) in _section(index, "### pull request, stratum ubuntu")

    def test_the_main_critical_path_under_the_macos_3_cpu_stratum(self, index):
        stratum = _section(index, "### push to main, stratum macos on 3 CPUs")
        spreads = _section(index, "#### Critical-path spreads of push to main")

        assert set(spreads) <= set(stratum)
        for row in (
            "| path execution | 130 | 100 | 160 | 3 |",
            "| runner queue | 605 | 305 | 605 | 3 |",
            "| release-lock wait | 0 | 0 | 300 | 3 |",
            "| wall time to the published prerelease | 940 | 930 | 960 | 3 |",
        ):
            assert row in spreads, row

    def test_the_run_on_5_cpus_has_its_own_section(self, index):
        section = _section(index, "## macOS on 5 CPUs")

        assert "| 105/1 | Run unit tests (macos-latest) | 5 | 0 | 10 |" in (
            section
        )
        assert (
            "| 105/1 | Test frontend (ubuntu-24.04-arm) → CI passed → "
            "Create prerelease | 100 | 605 | 0 | 930 |"
        ) in section


def test_recorded_choices_name_every_saved_run():
    choices: RecordedChoices = read_choices(CHOICES)

    assert sorted(choices.accounted_runs) == sorted(
        f"{run.run_id}/{run.attempt}" for run in inventory_fixture_runs()
    )


def _remedy_kind_of(refusal: Exit) -> RemedyKind:
    cause = refusal.__cause__
    assert isinstance(cause, BaselineInventoryRefusedError)
    assert str(refusal.message).endswith(f" (remedy: {cause.remedy})")
    return cause.remedy


class TestRefusalsBeforeAnyRecordIsBuilt:
    def test_a_malformed_choice_is_unreadable(
        self, transport, absent_commits, tmp_path
    ):
        choices = tmp_path / "choices.json"
        document = json.loads(CHOICES.read_text())
        document["listing"]["taken_at"] = "yesterday"
        choices.write_text(json.dumps(document))

        refusal = _refusal_of(
            UnreadableRecordedChoicesError, tmp_path / "out", choices=choices
        )

        assert "listing.taken_at" in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.CHOICES

    def test_a_window_opened_by_an_unmerged_marker_is_incomplete(
        self, transport, absent_commits, tmp_path
    ):
        choices = tmp_path / "choices.json"
        document = json.loads(CHOICES.read_text())
        document["window_opening"]["opening_marker"] = "PP-1033"
        choices.write_text(json.dumps(document))

        refusal = _refusal_of(
            IncompleteRecordedChoicesError, tmp_path / "out", choices=choices
        )

        assert "PP-1033" in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.CHOICES

    def test_a_contending_run_with_no_saved_jobs_page_is_unreadable(
        self, transport, absent_commits, tmp_path
    ):
        copies = Path(shutil.copytree(COPIES, tmp_path / "copies"))
        page = copies / contending_jobs_path(CONTENDING_RUN)
        page.unlink()

        refusal = _refusal_of(
            UnreadableSavedEvidenceError, tmp_path / "out", copies=copies
        )

        assert str(page) in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.EVIDENCE

    def test_a_set_run_with_no_saved_copy_is_unreadable(
        self, transport, absent_commits, tmp_path
    ):
        copies = Path(shutil.copytree(COPIES, tmp_path / "copies"))
        shutil.rmtree(copies / "106")

        refusal = _refusal_of(
            UnreadableNamedRunError, tmp_path / "out", copies=copies
        )

        assert f"run {LATER_PULL_REQUEST_RUN}" in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.EVIDENCE

    def test_a_scheduled_job_with_no_readable_os_stops_the_inventory(
        self, transport, absent_commits, tmp_path
    ):
        workflow = GUARD_WORKFLOW.replace(
            "    if: failure()\n    runs-on: ubuntu-latest",
            "    if: failure()\n    runs-on: self-hosted",
        )
        assert workflow != GUARD_WORKFLOW
        copies = _copies_with(
            tmp_path / "copies",
            replace(runtime_pin_guard_run(), workflow=workflow),
        )

        refusal = _refusal_of(
            UnreadableJobOsError, tmp_path / "out", copies=copies
        )

        assert "'report'" in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.STOP

    def test_saved_evidence_is_read_before_any_run_copy(
        self, transport, absent_commits, tmp_path
    ):
        copies = Path(shutil.copytree(COPIES, tmp_path / "copies"))
        (copies / contending_jobs_path(CONTENDING_RUN)).unlink()
        (copies / "106" / "attempt-1" / "jobs" / "page-1.json").write_text(
            "not json"
        )

        _refusal_of(
            UnreadableSavedEvidenceError, tmp_path / "out", copies=copies
        )


MACOS_HARNESS = "Check measurement harness (macos-latest)"
ARM_FRONTEND = "Test frontend (ubuntu-24.04-arm)"
ONE_SECOND_EARLY = "2026-12-14T13:59:59Z"


def _document_with(path: Path, change) -> Path:
    document = json.loads(CHOICES.read_text())
    change(document)
    path.write_text(json.dumps(document))
    return path


def _children_checked_before_the_cut_off(document: dict) -> None:
    document["children_checked"]["checked_at"] = ONE_SECOND_EARLY


def _cut_off_a_second_early(document: dict) -> None:
    document["cut_off"] = ONE_SECOND_EARLY


def _without_the_opening_marker_in(run: str):
    def change(document: dict) -> None:
        for ancestry in document["ancestry"]:
            if ancestry["run"] == run:
                for containment in ancestry["contains"]:
                    if containment["marker"] == "PP-1045":
                        containment["contained"] = False

    return change


def _with_a_later_contract_fix(document: dict) -> None:
    later = "e" * 40
    document["ancestry_markers"].append(
        {
            "name": "PP-1060",
            "merge": {
                "standing": "merged",
                "commit": later,
                "merged_at": "2026-12-14T08:58:00Z",
            },
        }
    )
    document["contract_fixes"].append(
        {"commit": later, "caused_by": "105/1", "summary": "name the runner"}
    )
    for ancestry in document["ancestry"]:
        ancestry["contains"].append({"marker": "PP-1060", "contained": True})


def _workflow_with(run: SavedRun, was: str, now: str) -> SavedRun:
    assert was in run.workflow
    return replace(run, workflow=run.workflow.replace(was, now))


def _with_the_arm_leg_on(run: SavedRun, label: str) -> SavedRun:
    return replace(
        _workflow_with(run, "ubuntu-24.04-arm]", f"{label}]"),
        jobs=tuple(
            replace(job, name=f"Test frontend ({label})", labels=(label,))
            if job.name == ARM_FRONTEND
            else job
            for job in run.jobs
        ),
    )


def _stale_children(tmp_path: Path) -> dict:
    return {
        "choices": _document_with(
            tmp_path / "choices.json", _children_checked_before_the_cut_off
        )
    }


def _baseline_on_5_cpus_unjudged(tmp_path: Path) -> dict:
    run = _with_job(baseline_main_run(), MACOS_HARNESS, cpus=5)
    return {"copies": _copies_with(tmp_path / "copies", run)}


def _qualifying_run_left_out(tmp_path: Path) -> dict:
    run = _with_job(left_out_on_5_cpus(), MACOS_UNIT_TESTS, cpus=3)
    return {"copies": _copies_with(tmp_path / "copies", run)}


def _guard_run_in_the_set(tmp_path: Path) -> dict:
    run = replace(
        later_pull_request_run(),
        workflow_path=".github/workflows/runtime-pin-guard.yml",
    )
    return {"copies": _copies_with(tmp_path / "copies", run)}


def _set_run_without_the_opening_marker(tmp_path: Path) -> dict:
    return {
        "choices": _document_with(
            tmp_path / "choices.json",
            _without_the_opening_marker_in(LATER_PULL_REQUEST_RUN),
        )
    }


def _opened_after_a_set_run(document: dict) -> None:
    document["window_opening"]["opening_run"] = BASELINE_MAIN_RUN


def _window_opened_after_a_set_run(tmp_path: Path) -> dict:
    return {
        "choices": _document_with(
            tmp_path / "choices.json", _opened_after_a_set_run
        )
    }


def _early_cut_off(tmp_path: Path) -> dict:
    return {
        "choices": _document_with(
            tmp_path / "choices.json", _cut_off_a_second_early
        )
    }


def _unresolvable_runs_on(tmp_path: Path) -> dict:
    run = _workflow_with(
        latest_main_run(),
        "  ci-passed:\n    name: CI passed\n"
        "    needs: [check-cli, test-unit, test-frontend, smoke-runtime]\n"
        "    runs-on: ubuntu-latest",
        "  ci-passed:\n    name: CI passed\n"
        "    needs: [check-cli, test-unit, test-frontend, smoke-runtime]\n"
        "    runs-on: ${{ vars.GATE_RUNNER }}",
    )
    return {"copies": _copies_with(tmp_path / "copies", run)}


def _superseded_opening_marker(tmp_path: Path) -> dict:
    return {
        "choices": _document_with(
            tmp_path / "choices.json", _with_a_later_contract_fix
        )
    }


def _changed_matrix_label(tmp_path: Path) -> dict:
    run = _with_the_arm_leg_on(latest_main_run(), "ubuntu-22.04-arm")
    return {"copies": _copies_with(tmp_path / "copies", run)}


class TestTheWindowAndQualificationRefusals:
    @pytest.mark.parametrize(
        ("broken", "error", "remedy"),
        [
            (_stale_children, StaleCheckError, RemedyKind.EVIDENCE),
            (
                _baseline_on_5_cpus_unjudged,
                UnqualifiedRunInSetError,
                RemedyKind.CHOICES,
            ),
            (
                _qualifying_run_left_out,
                QualifyingRunLeftOutError,
                RemedyKind.CHOICES,
            ),
            (
                _guard_run_in_the_set,
                ForeignWorkflowRunError,
                RemedyKind.CHOICES,
            ),
            (
                _set_run_without_the_opening_marker,
                RunOutsideWindowError,
                RemedyKind.CHOICES,
            ),
            (
                _window_opened_after_a_set_run,
                RunOutsideWindowError,
                RemedyKind.CHOICES,
            ),
            (_early_cut_off, MisrecordedCutOffError, RemedyKind.CHOICES),
            (
                _unresolvable_runs_on,
                UnresolvableRunnerLabelsError,
                RemedyKind.STOP,
            ),
            (
                _superseded_opening_marker,
                SupersededOpeningMarkerError,
                RemedyKind.CHOICES,
            ),
            (
                _changed_matrix_label,
                RunnerLabelsChangedError,
                RemedyKind.STOP,
            ),
        ],
        ids=lambda value: getattr(value, "__name__", str(value)),
    )
    def test_each_broken_fact_is_refused_with_its_remedy_kind(
        self, transport, absent_commits, tmp_path, broken, error, remedy
    ):
        refusal = _refusal_of(error, tmp_path / "out", **broken(tmp_path))

        assert _remedy_kind_of(refusal) is remedy

    def test_checks_of_the_choices_run_before_any_record_is_built(
        self, transport, absent_commits, tmp_path
    ):
        copies = Path(shutil.copytree(COPIES, tmp_path / "copies"))
        (copies / "106" / "attempt-1" / "jobs" / "page-1.json").write_text(
            "not json"
        )

        _refusal_of(
            StaleCheckError,
            tmp_path / "out",
            copies=copies,
            **_stale_children(tmp_path),
        )

    def test_a_run_left_out_on_5_cpus_only_where_unjudged_is_accepted(
        self, transport, absent_commits, tmp_path
    ):
        run = _with_job(
            _with_job(left_out_on_5_cpus(), MACOS_UNIT_TESTS, cpus=3),
            MACOS_HARNESS,
            cpus=5,
        )
        copies = _copies_with(tmp_path / "copies", run)

        _regenerate(tmp_path / "out", copies=copies)

        assert (
            f"| 105/1 | {MACOS_HARNESS} | 5 |"
            in (tmp_path / "out" / INDEX_FILE_NAME).read_text()
        )
