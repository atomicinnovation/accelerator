import json
import shutil
import tomllib
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import pytest
from invoke import Context, Exit
from invoke.parser import Parser, ParserContext

import tasks.measure as measure_module
import tasks.shared.baseline_inventory.index_document as index_document_module
import tasks.shared.baseline_inventory.regeneration as regeneration_module
import tasks.shared.ci_timing.baseline_inventory as baseline_inventory_module
from tasks.measure import baseline_inventory as baseline_inventory_task
from tasks.shared.baseline_inventory import wiring as baseline_inventory_wiring
from tasks.shared.baseline_inventory.choices import (
    CHOICES_FILE_NAME,
    Merged,
    RecordedChoices,
    RequestCountSource,
    read_choices,
)
from tasks.shared.baseline_inventory.copy_digest import copy_digest
from tasks.shared.baseline_inventory.errors import (
    AncestryContradictionError,
    ApiRequestLimitBreachedError,
    BaselineInventoryRefusedError,
    EarlierOpeningRunError,
    ForeignWorkflowRunError,
    ImprovementNamedInPullRequestError,
    IncompleteListingError,
    IncompleteRecordedChoicesError,
    LaneCountMismatchError,
    LaneIdentitiesNotReportedError,
    MisrecordedCutOffError,
    MisrecordedImprovementMergeError,
    MisrecordedListingTimeError,
    QualifyingRunLeftOutError,
    RemedyKind,
    RunnerLabelsChangedError,
    RunOutsideWindowError,
    StaleBaselineInventoryError,
    StaleCheckError,
    StaleImprovementPullRequestError,
    StaleListingError,
    SupersededOpeningMarkerError,
    SupersededRuntimePinGuardRunError,
    UnattributedPullRequestRunError,
    UnconfirmedSupersededScheduledRunError,
    UnconfirmedUnverifiableHeadError,
    UnconfirmedWindowRuleError,
    UncoveredListingRangeError,
    UnfetchedListedRunError,
    UnfetchedRuntimePinGuardRunError,
    UnfoundedCopyManifestReadError,
    UnloggedEvidenceError,
    UnqualifiedRunInSetError,
    UnreadableJobOsError,
    UnreadableNamedRunError,
    UnreadableRecordedChoicesError,
    UnreadableSavedEvidenceError,
    UnrecordableBaselineInventoryError,
    UnrecordedApiReadError,
    UnrecordedContendingRunError,
    UnresolvableRunnerLabelsError,
    UnsavedContendingRunError,
    UnverifiablePullRequestHeadError,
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
    READ_LOG,
    contending_jobs_path,
    listing_path,
)
from tasks.shared.ci_timing import wiring as ci_timing_wiring
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    INVENTORY_FORMAT_VERSION,
    BaselineInventory,
    InventoryDocument,
    LaneKey,
    LaneSource,
    LeafTestsDocument,
    NotRun,
    NotRunReason,
    Pipeline,
    PipelineVenue,
    ScheduledWorkflowVenue,
    leaf_file_name,
    leaf_tests_directory,
    read_inventory,
    sha256_digest,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import (
    DuplicateReferenceError,
    NoSavedCopyError,
    ReferencesDoNotSumError,
    UnwritableBaselineInventoryError,
)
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
    LATEST_MAIN_RUN,
    LEFT_OUT_BEFORE_THE_WINDOW,
    LEFT_OUT_ON_5_CPUS,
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
from tests.unit.tasks.shared.baseline_inventory.saved_runs import (
    SavedRun,
    listed_run,
    saved_run,
)
from tests.unit.tasks.shared.build_measurement.repositories import (
    GitRepository,
    isolate,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    SIGNATURES,
    RecordedTransport,
)

COMMITTED_INVENTORY = REPO_ROOT / MEASUREMENTS_RELATIVE / INVENTORY_FILE_NAME
TEST_DIRECTORY = leaf_tests_directory(INVENTORY_FILE_NAME)
LAYOUT_PROBE_LEAVES = ("test:unit:tasks", "A.b/c", "caf\u00e9 \u00fcber")


def _test_files_of(inventory_path: Path) -> list[PurePosixPath]:
    leaves = {lane.lane.leaf for lane in read_inventory(inventory_path).lanes}
    return [TEST_DIRECTORY / leaf_file_name(leaf) for leaf in sorted(leaves)]


def _written_files(directory: Path) -> list[Path]:
    test_files = _test_files_of(EXPECTED / INVENTORY_FILE_NAME)
    return [
        *(directory / file for file in test_files),
        directory / INVENTORY_FILE_NAME,
        directory / INDEX_FILE_NAME,
    ]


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


def _choices_counting_no_copy(path: Path) -> Path:
    recorded = read_choices(CHOICES)
    return _choices_with(
        path,
        api_reads=tuple(
            read
            for read in recorded.api_reads
            if read.counted_by is not RequestCountSource.COPY_MANIFEST
        ),
    )


def _evidence_without_copies(root: Path) -> Path:
    return Path(
        shutil.copytree(
            COPIES,
            root,
            ignore=lambda directory, names: [
                name
                for name in names
                if Path(directory) == COPIES and name.isdigit()
            ],
        )
    )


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

        assert _files(tmp_path) == _files(EXPECTED)
        assert capsys.readouterr().err == "API requests: 0\n"
        assert transport.requests == []

    def test_each_written_file_is_named(
        self, transport, absent_commits, tmp_path, capsys
    ):
        _regenerate(tmp_path)

        assert capsys.readouterr().out == "".join(
            f"Wrote {path}\n" for path in _written_files(tmp_path)
        )

    def test_strays_are_removed_after_the_inventory_and_before_the_index(
        self, transport, absent_commits, tmp_path, monkeypatch
    ):
        tests = tmp_path / TEST_DIRECTORY
        tests.mkdir(parents=True)
        for stray in ("stray.json", "x.json.tmp"):
            (tests / stray).write_text("stray")
        (tests / ".DS_Store").write_text("kept")
        events = []
        write = baseline_inventory_module.atomic_write_bytes
        unlink = Path.unlink

        def recorded_write(target: Path, content: bytes) -> None:
            events.append(("write", target))
            write(target, content)

        def recorded_unlink(target: Path, missing_ok: bool = False) -> None:
            events.append(("remove", target))
            unlink(target, missing_ok=missing_ok)

        for module in (baseline_inventory_module, regeneration_module):
            monkeypatch.setattr(module, "atomic_write_bytes", recorded_write)
        monkeypatch.setattr(Path, "unlink", recorded_unlink)

        _regenerate(tmp_path)

        monkeypatch.undo()
        *test_files, inventory, index = _written_files(tmp_path)
        assert events == [
            *(("write", file) for file in test_files),
            ("write", inventory),
            ("remove", tests / "stray.json"),
            ("remove", tests / "x.json.tmp"),
            ("write", index),
        ]
        assert (tests / ".DS_Store").exists()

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

    def test_the_committed_inventory_is_readable(self):
        assert isinstance(
            read_inventory(COMMITTED_INVENTORY), BaselineInventory
        )

    def test_the_committed_test_directory_holds_only_listed_files(self):
        document = InventoryDocument.model_validate_json(
            COMMITTED_INVENTORY.read_bytes()
        )
        directory = COMMITTED_INVENTORY.parent / TEST_DIRECTORY

        listed = [
            PurePosixPath(entry.file).name for entry in document.test_files
        ]
        assert sorted(
            entry.name
            for entry in directory.iterdir()
            if not entry.name.startswith(".")
        ) == sorted(listed)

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
        choices = _choices_counting_no_copy(tmp_path / "choices.json")
        _evidence_without_copies(tmp_path / CI_COPIES_ROOT)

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
            copies=_evidence_without_copies(tmp_path / CI_COPIES_ROOT),
            choices=_choices_counting_no_copy(tmp_path / "choices.json"),
        )

        assert "mise run measure:ci-run" in str(refusal.message)

    def test_a_run_missing_from_a_preserved_root_is_preserved_again(
        self, transport, absent_commits, tmp_path
    ):
        refusal = _refusal_of(
            UnreadableNamedRunError,
            tmp_path / "out",
            copies=_evidence_without_copies(tmp_path / "preserved"),
            choices=_choices_counting_no_copy(tmp_path / "choices.json"),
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
        measurements = tmp_path / MEASUREMENTS_RELATIVE
        assert all(path.exists() for path in _written_files(measurements))

    def test_the_check_help_names_both_ways_a_check_fails(self):
        help_text = baseline_inventory_task.help["check"]

        assert "differ from what would be written" in help_text
        assert "unlisted test file" in help_text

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


def _index_format_digest(root: Path) -> str:
    return sha256_digest(index_format_probe(root).encode())


class TestTheFormatDigests:
    @pytest.fixture(scope="class")
    def digests(self) -> dict:
        return tomllib.loads(FORMAT_DIGESTS.read_text())

    def test_the_format_versions_are_pinned(self):
        assert (INVENTORY_FORMAT_VERSION, INDEX_FORMAT_VERSION) == (2, 3)

    def test_every_merged_format_keeps_its_digest(self, digests):
        assert digests["index"]["1"] == (
            "sha256:d0af31251688f42c990ab2515f7922c1dd6b59ccd8ac2a221a0906cf72163376"
        )
        assert digests["inventory"]["1"] == (
            "sha256:08af988d79d68156e13e2d0347a943572f08eae9e8fe706ff621d9c888c95491"
        )
        assert digests["index"]["2"] == (
            "sha256:25e0d3966900213412b3572c7d2d9b2e7dfd455083f597ed26aef28106b016ab"
        )
        assert set(digests["inventory"]) == {"1", "2"}

    def test_the_inventory_format_is_its_schemas_and_layouts_digest(
        self, digests
    ):
        probe_directory = leaf_tests_directory("probe.json")
        stored_form = json.dumps(
            {
                "inventory": InventoryDocument.model_json_schema(),
                "leaf tests": LeafTestsDocument.model_json_schema(),
                "layout": sorted(
                    str(probe_directory / leaf_file_name(leaf))
                    for leaf in LAYOUT_PROBE_LEAVES
                ),
            },
            sort_keys=True,
        )

        assert digests["inventory"][
            str(INVENTORY_FORMAT_VERSION)
        ] == sha256_digest(stored_form.encode())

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
        assert captured.out == "".join(
            f"Checked {path}\n" for path in _written_files(EXPECTED)
        )
        assert captured.err == "API requests: 0\n"

    @pytest.mark.parametrize(
        "name",
        [
            INVENTORY_FILE_NAME,
            str(TEST_DIRECTORY / leaf_file_name("test:unit:tasks")),
            INDEX_FILE_NAME,
        ],
        ids=["the inventory file", "a test file", "the index"],
    )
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
            f"--choices {CHOICES} --output {expected} and commit every file "
            f"it writes"
        ) in str(refusal.message)

    def test_a_missing_index_is_stale(
        self, transport, absent_commits, expected
    ):
        (expected / INDEX_FILE_NAME).unlink()

        refusal = _refusal_of(StaleBaselineInventoryError, expected, check=True)

        assert str(expected / INDEX_FILE_NAME) in str(refusal.message)
        assert not (expected / INDEX_FILE_NAME).exists()

    def test_a_missing_test_file_is_stale(
        self, transport, absent_commits, expected
    ):
        missing = expected / TEST_DIRECTORY / leaf_file_name("test:unit:tasks")
        missing.unlink()

        refusal = _refusal_of(StaleBaselineInventoryError, expected, check=True)

        assert f"{missing} is missing" in str(refusal.message)

    @pytest.mark.parametrize("name", ["stray.json", "x.json.tmp"])
    def test_a_stray_in_the_test_directory_is_stale_and_left(
        self, transport, absent_commits, expected, name
    ):
        stray = expected / TEST_DIRECTORY / name
        stray.write_text("stray")

        refusal = _refusal_of(StaleBaselineInventoryError, expected, check=True)

        assert str(stray) in str(refusal.message)
        assert "and commit every file it writes" in str(refusal.message)
        assert stray.exists()

    def test_a_dotfile_in_the_test_directory_is_ignored(
        self, transport, absent_commits, expected
    ):
        (expected / TEST_DIRECTORY / ".DS_Store").write_text("Finder")

        _regenerate(expected, check=True)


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


def _with_the_opening_marker_in(run: str):
    def change(document: dict) -> None:
        for ancestry in document["ancestry"]:
            if ancestry["run"] == run:
                for containment in ancestry["contains"]:
                    if containment["marker"] == "PP-1045":
                        containment["contained"] = True

    return change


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


def _refusing(error: Exception):
    def refuse(*arguments: object, **keywords: object) -> object:
        raise error

    return refuse


class TestRefusalsFromRecordingTheInventory:
    @pytest.mark.parametrize(
        ("step", "error"),
        [
            (
                "assemble",
                ReferencesDoNotSumError("lane x counts 2 tests; regenerate"),
            ),
            (
                "assemble",
                DuplicateReferenceError("reference x is listed twice"),
            ),
            (
                "inventory_texts",
                UnwritableBaselineInventoryError("leaf x cannot name a file"),
            ),
        ],
        ids=["references that do not sum", "a duplicate", "an unnamed leaf"],
    )
    def test_a_refusal_the_inventory_raises_stops_with_its_cause(
        self, transport, absent_commits, tmp_path, monkeypatch, step, error
    ):
        monkeypatch.setattr(regeneration_module, step, _refusing(error))

        refusal = _refusal_of(UnrecordableBaselineInventoryError, tmp_path)

        assert str(error) in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.STOP
        assert not tmp_path.joinpath(INVENTORY_FILE_NAME).exists()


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


def _saved_root(tmp_path: Path) -> Path:
    root = tmp_path / "copies"
    if not root.exists():
        shutil.copytree(COPIES, root)
    return root


def _choices_document(tmp_path: Path) -> tuple[Path, dict]:
    path = tmp_path / "choices.json"
    if not path.exists():
        path.write_text(CHOICES.read_text())
    return path, json.loads(path.read_text())


def _changed_choices(tmp_path: Path, change) -> Path:
    path, document = _choices_document(tmp_path)
    change(document)
    path.write_text(json.dumps(document))
    return path


def _broken(tmp_path: Path) -> dict:
    return {
        "copies": _saved_root(tmp_path),
        "choices": _choices_document(tmp_path)[0],
    }


def _log_path(root: Path) -> Path:
    return root / READ_LOG


def _with_read(tmp_path: Path, request: str, change) -> dict:
    log = _log_path(_saved_root(tmp_path))
    lines = [json.loads(line) for line in log.read_text().splitlines()]
    changed = [
        change(line) if line["request"] == request else line for line in lines
    ]
    log.write_text("".join(f"{json.dumps(line)}\n" for line in changed))

    def recorded(document: dict) -> None:
        document["api_reads"] = [
            change(read) if read["request"] == request else read
            for read in document["api_reads"]
        ]

    _changed_choices(tmp_path, recorded)
    return _broken(tmp_path)


def _without_read(tmp_path: Path, request: str) -> dict:
    log = _log_path(_saved_root(tmp_path))
    log.write_text(
        "".join(
            f"{line}\n"
            for line in log.read_text().splitlines()
            if json.loads(line)["request"] != request
        )
    )
    _changed_choices(
        tmp_path,
        lambda document: document.update(
            api_reads=[
                read
                for read in document["api_reads"]
                if read["request"] != request
            ]
        ),
    )
    return _broken(tmp_path)


def _listed_in(tmp_path: Path, name: str, *runs: dict) -> None:
    path = _saved_root(tmp_path) / listing_path(name)
    pages = json.loads(path.read_text())
    pages[0]["workflow_runs"].extend(runs)
    for page in pages:
        page["total_count"] += len(runs)
    path.write_text(json.dumps(pages))


def _fetched_run(tmp_path: Path, run: SavedRun, *slices: str) -> None:
    root = _saved_root(tmp_path)
    saved_run(run, root)
    attempt = f"{run.run_id}/{run.attempt}"
    fetch = {
        "span": {
            "started_at": "2026-12-15T09:29:40Z",
            "ended_at": "2026-12-15T09:29:50Z",
        },
        "request": f"measure:ci-run {attempt}",
        "outcome": "succeeded",
        "requests_made": 5,
        "counted_by": "tool",
        "fetched": attempt,
        "detail": None,
    }
    log = _log_path(root)
    log.write_text(log.read_text() + f"{json.dumps(fetch)}\n")
    _changed_choices(
        tmp_path, lambda document: document["api_reads"].append(fetch)
    )
    for name in slices:
        _listed_in(tmp_path, name, _listed_run_of(run))


def _listed_run_of(run: SavedRun, **changes) -> dict:
    return listed_run(
        run.run_id,
        **{
            "attempt": run.attempt,
            "path": run.workflow_path,
            "head_sha": run.head_sha,
            "event": run.event,
            "created_at": run.created_at,
            "run_started_at": run.run_started_at,
        }
        | changes,
    )


def _left_out(tmp_path: Path, run: str, reason: str) -> None:
    def change(document: dict) -> None:
        document["runs_left_out"] = [
            entry for entry in document["runs_left_out"] if entry["run"] != run
        ] + [{"run": run, "reason": reason}]

    _changed_choices(tmp_path, change)


def _malformed_listing(tmp_path: Path) -> dict:
    (_saved_root(tmp_path) / listing_path("main-runs-1")).write_text("[{}]")
    return _broken(tmp_path)


def _missing_pull_request(tmp_path: Path) -> dict:
    shutil.rmtree(_saved_root(tmp_path) / "pull-requests" / "250")
    return _broken(tmp_path)


def _malformed_read_log_line(tmp_path: Path) -> dict:
    log = _log_path(_saved_root(tmp_path))
    log.write_text(log.read_text() + '{"request": "half a read"}\n')
    return _broken(tmp_path)


@pytest.mark.parametrize(
    ("broken", "named"),
    [
        (_malformed_listing, "listings/main-runs-1.json"),
        (_missing_pull_request, "pull-requests/250"),
        (_malformed_read_log_line, "reads/api-reads.jsonl, line 22"),
    ],
    ids=lambda value: getattr(value, "__name__", str(value)),
)
def test_unreadable_saved_evidence_is_refused_naming_its_file(
    transport, absent_commits, tmp_path, broken, named
):
    refusal = _refusal_of(
        UnreadableSavedEvidenceError, tmp_path / "out", **broken(tmp_path)
    )

    assert str(tmp_path / "copies" / named) in str(refusal.message)
    assert _remedy_kind_of(refusal) is RemedyKind.EVIDENCE


MAIN_LISTING = (
    "listing main-runs-1 repos/atomicinnovation/accelerator/actions/workflows/"
    "main.yml/runs?created=2026-11-14..2026-12-14&per_page=100"
)
ALL_LISTING = (
    "listing all-runs-1 repos/atomicinnovation/accelerator/actions/runs"
    "?created=2026-11-14..2026-12-15&per_page=100"
)
IN_THE_WINDOW = "2026-12-14T13:30:00Z"


def _short_listing(tmp_path: Path) -> dict:
    path = _saved_root(tmp_path) / listing_path("main-runs-1")
    pages = json.loads(path.read_text())
    pages[0]["total_count"] += 1
    path.write_text(json.dumps(pages))
    return _broken(tmp_path)


def _main_listing_a_day_late(tmp_path: Path) -> dict:
    later = MAIN_LISTING.replace("2026-11-14..", "2026-11-15..")
    return _with_read(
        tmp_path, MAIN_LISTING, lambda read: read | {"request": later}
    )


def _stale_listing(tmp_path: Path) -> dict:
    stale = {
        "started_at": "2026-12-14T13:59:00Z",
        "ended_at": "2026-12-14T14:00:00Z",
    }
    return _with_read(
        tmp_path, ALL_LISTING, lambda read: read | {"span": stale}
    )


def _early_listing_time(tmp_path: Path) -> dict:
    _changed_choices(
        tmp_path,
        lambda document: document["listing"].update(
            taken_at="2026-12-15T09:20:03Z"
        ),
    )
    return _broken(tmp_path)


def _unfetched_listed_run(tmp_path: Path) -> dict:
    _listed_in(
        tmp_path,
        "main-runs-1",
        listed_run(108, head_sha="8" * 40, created_at=IN_THE_WINDOW),
    )
    return _broken(tmp_path)


def _copied_run_in_no_list(tmp_path: Path) -> dict:
    _fetched_run(
        tmp_path,
        replace(latest_main_run(), run_id=108, created_at=IN_THE_WINDOW),
        "main-runs-1",
        "all-runs-1",
    )
    return _broken(tmp_path)


def _guard_run(run_id: int, created_at: str) -> SavedRun:
    return replace(
        runtime_pin_guard_run(), run_id=run_id, created_at=created_at
    )


def _later_scheduled_run_copied(tmp_path: Path) -> dict:
    _fetched_run(
        tmp_path,
        _guard_run(98, "2026-12-14T07:00:00Z"),
        "runtime-pin-guard-runs-1",
        "all-runs-1",
    )
    _left_out(tmp_path, "98/1", "superseded-scheduled-run")
    return _broken(tmp_path)


def _later_scheduled_run_unfetched(tmp_path: Path) -> dict:
    later = _listed_run_of(_guard_run(98, "2026-12-14T07:00:00Z"))
    _listed_in(tmp_path, "runtime-pin-guard-runs-1", later)
    _listed_in(tmp_path, "all-runs-1", later)
    return _broken(tmp_path)


def _superseded_run_no_slice_lists(tmp_path: Path) -> dict:
    _fetched_run(tmp_path, _guard_run(97, "2026-12-14T05:00:00Z"), "all-runs-1")
    _left_out(tmp_path, "97/1", "superseded-scheduled-run")
    return _broken(tmp_path)


def _late_first_improvement_merge(tmp_path: Path) -> dict:
    _changed_choices(
        tmp_path,
        lambda document: document["first_improvement_merge"].update(
            merged_at="2026-12-15T08:00:01Z"
        ),
    )
    return _broken(tmp_path)


def _improvement_read_before_the_cut_off(tmp_path: Path) -> dict:
    early = {
        "started_at": "2026-12-14T13:59:58Z",
        "ended_at": "2026-12-14T13:59:59Z",
    }
    return _with_read(
        tmp_path, "pull request 260", lambda read: read | {"span": early}
    )


def _pull_request_run_without_evidence(tmp_path: Path) -> dict:
    _changed_choices(
        tmp_path,
        lambda document: document.update(
            pull_request_evidence=[
                evidence
                for evidence in document["pull_request_evidence"]
                if evidence["run"] != LATER_PULL_REQUEST_RUN
            ]
        ),
    )
    return _broken(tmp_path)


def _pull_request_naming_an_improvement(tmp_path: Path) -> dict:
    path = _saved_root(tmp_path) / "pull-requests" / "253" / "pull.json"
    pull = json.loads(path.read_text())
    pull["body"] = "Builds on PP-1024."
    path.write_text(json.dumps(pull))
    return _broken(tmp_path)


def _head_its_pull_request_lost(tmp_path: Path) -> dict:
    path = _saved_root(tmp_path) / "pull-requests" / "250" / "commits.json"
    pages = json.loads(path.read_text())
    path.write_text(
        json.dumps(
            [[c for c in page if c["sha"] != "2" * 40] for page in pages]
        )
    )
    return _broken(tmp_path)


def _held_head_left_out_as_unverifiable(tmp_path: Path) -> dict:
    _left_out(tmp_path, "104/1", "unverifiable-pull-request-head")
    return _broken(tmp_path)


def _unsaved_contending_run(tmp_path: Path) -> dict:
    _listed_in(
        tmp_path,
        "all-runs-1",
        listed_run(
            901,
            path=".github/workflows/ci-experiment.yml",
            head_branch="ci-experiment/e2",
            created_at=IN_THE_WINDOW,
            updated_at="2026-12-14T13:40:00Z",
        ),
    )
    return _broken(tmp_path)


def _unrecorded_contending_run(tmp_path: Path) -> dict:
    _changed_choices(
        tmp_path, lambda document: document.update(contending_runs=[])
    )
    return _broken(tmp_path)


def _left_out_for(run: str, reason: str):
    def broken(tmp_path: Path) -> dict:
        _left_out(tmp_path, run, reason)
        return _broken(tmp_path)

    broken.__name__ = f"{run.replace('/', '_')}_left_out_as_{reason}"
    return broken


def _left_out_before_the_marker_containing_it(tmp_path: Path) -> dict:
    _changed_choices(
        tmp_path, _with_the_opening_marker_in(LEFT_OUT_BEFORE_THE_WINDOW)
    )
    return _broken(tmp_path)


def _unlogged_jobs_page(tmp_path: Path) -> dict:
    return _without_read(tmp_path, f"jobs of {CONTENDING_RUN}")


def _log_line_missing_from_the_choices(tmp_path: Path) -> dict:
    _changed_choices(
        tmp_path,
        lambda document: document.update(
            api_reads=[
                read
                for read in document["api_reads"]
                if read["request"] != "pull request 250"
            ]
        ),
    )
    return _broken(tmp_path)


def _copy_manifest_read_one_short(tmp_path: Path) -> dict:
    def change(document: dict) -> None:
        for read in document["api_reads"]:
            if read["counted_by"] == "copy-manifest":
                read["requests_made"] -= 1

    _changed_choices(tmp_path, change)
    return _broken(tmp_path)


def _a_thousand_and_one_requests_in_an_hour(tmp_path: Path) -> dict:
    return _with_read(
        tmp_path,
        f"measure:ci-run {LATEST_MAIN_RUN}",
        lambda read: read | {"requests_made": read["requests_made"] + 814},
    )


class TestTheListingPullRequestAndReadLogRefusals:
    @pytest.mark.parametrize(
        ("broken", "error", "remedy"),
        [
            (_short_listing, IncompleteListingError, RemedyKind.EVIDENCE),
            (
                _main_listing_a_day_late,
                UncoveredListingRangeError,
                RemedyKind.EVIDENCE,
            ),
            (_stale_listing, StaleListingError, RemedyKind.EVIDENCE),
            (
                _early_listing_time,
                MisrecordedListingTimeError,
                RemedyKind.CHOICES,
            ),
            (
                _unfetched_listed_run,
                UnfetchedListedRunError,
                RemedyKind.EVIDENCE,
            ),
            (
                _copied_run_in_no_list,
                IncompleteRecordedChoicesError,
                RemedyKind.CHOICES,
            ),
            (
                _later_scheduled_run_copied,
                SupersededRuntimePinGuardRunError,
                RemedyKind.CHOICES,
            ),
            (
                _later_scheduled_run_unfetched,
                UnfetchedRuntimePinGuardRunError,
                RemedyKind.EVIDENCE,
            ),
            (
                _superseded_run_no_slice_lists,
                UnconfirmedSupersededScheduledRunError,
                RemedyKind.CHOICES,
            ),
            (
                _late_first_improvement_merge,
                MisrecordedImprovementMergeError,
                RemedyKind.CHOICES,
            ),
            (
                _improvement_read_before_the_cut_off,
                StaleImprovementPullRequestError,
                RemedyKind.EVIDENCE,
            ),
            (
                _pull_request_run_without_evidence,
                UnattributedPullRequestRunError,
                RemedyKind.CHOICES,
            ),
            (
                _head_its_pull_request_lost,
                UnverifiablePullRequestHeadError,
                RemedyKind.CHOICES,
            ),
            (
                _held_head_left_out_as_unverifiable,
                UnconfirmedUnverifiableHeadError,
                RemedyKind.CHOICES,
            ),
            (
                _pull_request_naming_an_improvement,
                ImprovementNamedInPullRequestError,
                RemedyKind.CHOICES,
            ),
            (
                _unsaved_contending_run,
                UnsavedContendingRunError,
                RemedyKind.EVIDENCE,
            ),
            (
                _unrecorded_contending_run,
                UnrecordedContendingRunError,
                RemedyKind.CHOICES,
            ),
            (_unlogged_jobs_page, UnloggedEvidenceError, RemedyKind.STOP),
            (
                _log_line_missing_from_the_choices,
                UnrecordedApiReadError,
                RemedyKind.CHOICES,
            ),
            (
                _copy_manifest_read_one_short,
                UnfoundedCopyManifestReadError,
                RemedyKind.CHOICES,
            ),
            (
                _a_thousand_and_one_requests_in_an_hour,
                ApiRequestLimitBreachedError,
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

    @pytest.mark.parametrize(
        ("broken", "run", "rule"),
        [
            (
                _left_out_before_the_marker_containing_it,
                LEFT_OUT_BEFORE_THE_WINDOW,
                "before-opening-marker",
            ),
            *(
                (
                    _left_out_for(LEFT_OUT_ON_5_CPUS, rule),
                    LEFT_OUT_ON_5_CPUS,
                    rule,
                )
                for rule in (
                    "after-first-improvement-merge",
                    "after-the-cut-off",
                    "experiment-branch",
                )
            ),
            (
                _left_out_for(
                    LEFT_OUT_BEFORE_THE_WINDOW,
                    "pull-request-names-an-improvement",
                ),
                LEFT_OUT_BEFORE_THE_WINDOW,
                "pull-request-names-an-improvement",
            ),
        ],
        ids=lambda value: getattr(value, "__name__", str(value)),
    )
    def test_each_unconfirmed_window_rule_is_refused_naming_run_and_rule(
        self, transport, absent_commits, tmp_path, broken, run, rule
    ):
        refusal = _refusal_of(
            UnconfirmedWindowRuleError, tmp_path / "out", **broken(tmp_path)
        )

        assert f"run {run} is left out as {rule}" in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.CHOICES

    def test_an_earlier_push_run_containing_the_opening_marker_is_refused(
        self, transport, monkeypatch, tmp_path
    ):
        earlier_head = "5a" * 20
        marker = read_choices(CHOICES).ancestry_markers[0].merge.commit

        class _OnlyTheEarlierRun:
            def has_commit(self, commit: str) -> bool:
                return commit in {earlier_head, marker}

            def is_ancestor(self, ancestor: str, descendant: str) -> bool:
                return descendant == earlier_head

        monkeypatch.setattr(
            baseline_inventory_wiring,
            "live_ancestry",
            lambda root: _OnlyTheEarlierRun(),
        )
        _listed_in(
            tmp_path,
            "main-runs-1",
            listed_run(
                95, head_sha=earlier_head, created_at="2026-12-14T08:00:00Z"
            ),
        )

        refusal = _refusal_of(
            EarlierOpeningRunError, tmp_path / "out", **_broken(tmp_path)
        )

        assert "push run 95" in str(refusal.message)
        assert _remedy_kind_of(refusal) is RemedyKind.CHOICES

    def test_the_read_log_is_audited_before_any_record_is_built(
        self, transport, absent_commits, tmp_path
    ):
        broken = _unlogged_jobs_page(tmp_path)
        (
            broken["copies"] / "106" / "attempt-1" / "jobs" / "page-1.json"
        ).write_text("not json")

        _refusal_of(UnloggedEvidenceError, tmp_path / "out", **broken)
