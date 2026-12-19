import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tasks.shared import cargo_cache_guard
from tasks.shared.cache_entries import (
    CacheDeletionError,
    CacheEntry,
    CacheListingError,
    DependencyGraphUnavailableError,
    MissingJobTokenError,
)
from tasks.shared.cargo_cache_guard import (
    CacheGuard,
    CacheState,
    CountMemoisedEntries,
    GuardedBuild,
    JobCachePrefix,
    JobClass,
    JobReport,
    RecompiledCrates,
    StaleCacheEntryError,
    Verdict,
    load_dependency_graph,
    verdict,
)
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.cargo_metadata import DependencyGraph
from tasks.shared.paths import CLI_DIR, REPO_ROOT
from tasks.shared.workflow_annotations import ANNOTATIONS_FILE_NAME
from tests.unit.tasks.stub_gh import StubGh

FIXTURES = Path(__file__).parents[1] / "fixtures"
UNITS = (FIXTURES / "coverage/cargo-units.jsonl").read_text().splitlines()
PTY_BUILD = (FIXTURES / "rust-cache/pty-build.txt").read_bytes().decode()
MANIFEST_HASH = (
    "9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e"
)

INDEX = "registry+https://github.com/rust-lang/crates.io-index"
SERDE = f"{INDEX}#serde@1.0.0"
ITOA = f"{INDEX}#itoa@1.0.18"
FLATE = f"{INDEX}#include-flate@0.3.5"
GIT_CRATE = "git+https://github.com/example/crate#crate@0.1.0"
KERNEL = "path+file:///workspace/cli/kernel#1.24.0"
PATCHED = "path+file:///workspace/cli/patches/zstd#zstd@0.14.3"

GRAPH = DependencyGraph(
    {
        SERDE: frozenset(),
        ITOA: frozenset(),
        GIT_CRATE: frozenset(),
        PATCHED: frozenset(),
        FLATE: frozenset({PATCHED}),
        KERNEL: frozenset({SERDE}),
    }
)


def _artefact(package_id: str, *, fresh: bool) -> str:
    message = json.loads(UNITS[0])
    return json.dumps({**message, "package_id": package_id, "fresh": fresh})


def _build_output(*recompiled: str, fresh: tuple[str, ...] = (KERNEL,)) -> str:
    return "\n".join(
        [
            *(_artefact(package, fresh=True) for package in fresh),
            *(_artefact(package, fresh=False) for package in recompiled),
            '{"reason":"build-finished","success":true}',
        ]
    )


CLEAN = _build_output()
RECOMPILES_SERDE = _build_output(SERDE)


def _state(
    *,
    exact_hit=True,
    on_main=False,
    job_class=JobClass.TEST_OR_CHECK,
    prefix: JobCachePrefix | None = None,
) -> CacheState:
    job = "prerelease" if job_class is JobClass.RELEASE_PATH else "check-cli"
    return CacheState(
        exact_hit=exact_hit,
        prefix=prefix or JobCachePrefix(MANIFEST_HASH, job, "Linux", "x64"),
        on_main=on_main,
        job_class=job_class,
    )


def _build(output: str, target: Path = CLI_DIR / "target") -> GuardedBuild:
    return GuardedBuild(
        command=CargoCommand(("build",)),
        environment={},
        target_directory=target,
        output=output,
        succeeded=True,
    )


class FakeEntries:
    def __init__(self, entries=(), *, failing=(), fault=None):
        self.entries = list(entries)
        self.failing = set(failing)
        self.fault = fault
        self.operations: list[tuple[str, object]] = []

    def count_on_main(self, prefix: str) -> int:
        self.operations.append(("count", prefix))
        if self.fault:
            raise self.fault
        return len(self.entries)

    def on_main(self, prefix: str) -> list[CacheEntry]:
        self.operations.append(("list", prefix))
        if self.fault:
            raise self.fault
        return list(self.entries)

    def delete(self, entry: CacheEntry) -> None:
        self.operations.append(("delete", entry.id))
        if entry.id in self.failing:
            raise CacheDeletionError(entry, "HTTP 403")

    @property
    def deleted(self) -> list[object]:
        return [
            entry
            for operation, entry in self.operations
            if operation == "delete"
        ]


class RecordingLoader:
    def __init__(self, graph: DependencyGraph = GRAPH, fault=None):
        self.graph = graph
        self.fault = fault
        self.calls = 0

    def __call__(self) -> DependencyGraph:
        self.calls += 1
        if self.fault:
            raise self.fault
        return self.graph


def _prefix_of(state: CacheState) -> str:
    return str(state.prefix)


def _main_entries(state: CacheState) -> list[CacheEntry]:
    prefix = _prefix_of(state)
    return [
        CacheEntry(1, f"{prefix}b1c81373-eaddbe4b", "refs/heads/main"),
        CacheEntry(2, f"{prefix}b1c81373-6c8ce6eb", "refs/heads/main"),
        CacheEntry(3, f"{prefix}b1c81373-eaddbe4b", "refs/pull/1/merge"),
        CacheEntry(4, "v0-rust-other-check-cli-Linux-x64-1", "refs/heads/main"),
    ]


@pytest.fixture
def summary() -> Path:
    return Path(os.environ["GITHUB_STEP_SUMMARY"])


@pytest.fixture
def annotations_file() -> Path:
    return Path(os.environ["RUNNER_TEMP"]) / ANNOTATIONS_FILE_NAME


def _guard(state, entries, loader=None, summary_path=None) -> CacheGuard:
    return CacheGuard(
        state,
        entries,
        JobReport(
            summary_path or Path(os.environ["GITHUB_STEP_SUMMARY"]),
            Path(os.environ["RUNNER_TEMP"]) / ANNOTATIONS_FILE_NAME,
        ),
        loader or RecordingLoader(),
    )


def _annotations() -> list[str]:
    annotations = Path(os.environ["RUNNER_TEMP"]) / ANNOTATIONS_FILE_NAME
    if not annotations.exists():
        return []
    return annotations.read_text().splitlines()


def _summary_lines(summary: Path) -> list[str]:
    return summary.read_text().splitlines() if summary.exists() else []


class TestNothingToActOn:
    @pytest.mark.parametrize("on_main", [False, True])
    def test_no_exact_hit_does_nothing_but_log(
        self, annotations_file, summary, on_main
    ):
        state = _state(exact_hit=False, on_main=on_main)
        entries = FakeEntries(_main_entries(state))
        loader = RecordingLoader()

        _guard(state, entries, loader).inspect(_build(RECOMPILES_SERDE))

        assert not annotations_file.exists()
        assert _summary_lines(summary) == []
        assert entries.deleted == []
        assert loader.calls == 0

    @pytest.mark.parametrize("on_main", [False, True])
    def test_a_clean_exact_hit_does_nothing_but_log(
        self, annotations_file, summary, on_main
    ):
        state = _state(on_main=on_main)
        entries = FakeEntries(_main_entries(state))
        loader = RecordingLoader()

        _guard(state, entries, loader).inspect(_build(CLEAN))

        assert not annotations_file.exists()
        assert _summary_lines(summary) == []
        assert entries.deleted == []
        assert loader.calls == 0

    @pytest.mark.parametrize("exact_hit", [True, False])
    def test_the_prefix_is_logged_whatever_the_hit(self, capsys, exact_hit):
        state = _state(exact_hit=exact_hit)

        _guard(state, FakeEntries()).inspect(_build(CLEAN))

        assert _prefix_of(state) in capsys.readouterr().out

    def test_a_pull_request_never_reaches_the_cache(self):
        state = _state()
        entries = FakeEntries(_main_entries(state))

        _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        assert entries.operations == []

    def test_main_logs_its_listing_count_read_only(self, capsys):
        state = _state(on_main=True)
        entries = FakeEntries(_main_entries(state)[:2])

        _guard(state, entries).inspect(_build(CLEAN))

        assert entries.operations == [("count", _prefix_of(state))]
        assert "2 entries on refs/heads/main" in capsys.readouterr().out


class TestPullRequest:
    def test_a_recompile_warns_and_deletes_nothing(self, capsys, summary):
        state = _state()
        entries = FakeEntries(_main_entries(state))

        _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        [annotation] = _annotations()
        assert annotation.startswith("::warning title=")
        assert "serde@1.0.0" in annotation
        assert _prefix_of(state) in annotation
        assert len(_summary_lines(summary)) == 1
        assert entries.deleted == []


class TestCondensedFinding:
    def test_each_crate_is_named_by_name_and_version_alone(self, summary):
        state = _state()

        _guard(state, FakeEntries()).inspect(
            _build(_build_output(SERDE, GIT_CRATE))
        )

        [annotation] = _annotations()
        [summary_line] = _summary_lines(summary)
        for reported in (annotation, summary_line):
            assert "2 third-party crates: serde@1.0.0, crate@0.1.0." in (
                reported
            )
            assert "registry+" not in reported
            assert "https://" not in reported

    def test_a_crate_its_package_id_names_by_url_takes_the_url_s_name(self):
        state = _state()
        unnamed = "git+https://github.com/example/widget?rev=abc#0.2.0"

        _guard(state, FakeEntries()).inspect(_build(_build_output(unnamed)))

        [annotation] = _annotations()
        assert "1 third-party crates: widget@0.2.0." in annotation

    def test_only_the_first_twenty_crates_are_named(self, summary):
        state = _state()
        crates = [f"{INDEX}#crate{index}@1.0.{index}" for index in range(25)]

        _guard(state, FakeEntries()).inspect(_build(_build_output(*crates)))

        [annotation] = _annotations()
        [summary_line] = _summary_lines(summary)
        named = ", ".join(f"crate{index}@1.0.{index}" for index in range(20))
        for reported in (annotation, summary_line):
            assert f"25 third-party crates: {named} and 5 more." in reported

    def test_the_job_log_keeps_every_package_id(self, capsys):
        state = _state()
        crates = [f"{INDEX}#crate{index}@1.0.{index}" for index in range(25)]

        _guard(state, FakeEntries()).inspect(_build(_build_output(*crates)))

        output = capsys.readouterr().out
        assert all(crate in output for crate in crates)


class TestMainTestOrCheckJob:
    def test_a_recompile_deletes_the_prefixs_main_entries_and_fails(
        self, capsys, summary
    ):
        state = _state(on_main=True)
        entries = FakeEntries(_main_entries(state))

        with pytest.raises(StaleCacheEntryError) as raised:
            _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        assert entries.deleted == [1, 2]
        assert ("list", _prefix_of(state)) in entries.operations
        assert "serde@1.0.0" in str(raised.value)
        [annotation] = _annotations()
        assert annotation.startswith("::error title=")
        assert len(_summary_lines(summary)) == 1

    def test_a_failed_deletion_fails_naming_the_entry(self, capsys):
        state = _state(on_main=True)
        main_entries = _main_entries(state)
        entries = FakeEntries(main_entries, failing={2})

        with pytest.raises(StaleCacheEntryError) as raised:
            _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        assert entries.deleted == [1, 2]
        undeleted = str(raised.value).partition("could not delete")[2]
        assert main_entries[1].key in undeleted
        assert main_entries[0].key not in undeleted
        [annotation] = _annotations()
        assert annotation.startswith("::error title=")
        assert main_entries[1].key in annotation


class TestMainReleasePathJob:
    def test_a_recompile_deletes_and_warns_without_failing(
        self, capsys, summary
    ):
        state = _state(on_main=True, job_class=JobClass.RELEASE_PATH)
        entries = FakeEntries(_main_entries(state))

        _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        assert entries.deleted == [1, 2]
        [annotation] = _annotations()
        assert annotation.startswith("::warning title=")
        assert "newer HEAD than the checkout" in annotation
        assert "dependency bump" in annotation
        assert len(_summary_lines(summary)) == 1

    def test_a_failed_deletion_warns_naming_the_entry(self, capsys):
        state = _state(on_main=True, job_class=JobClass.RELEASE_PATH)
        main_entries = _main_entries(state)
        entries = FakeEntries(main_entries, failing={1})

        _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        [annotation] = _annotations()
        assert annotation.startswith("::warning title=")
        undeleted = annotation.partition("could not delete")[2]
        assert main_entries[0].key in undeleted
        assert main_entries[1].key not in undeleted


class TestSkipRules:
    @pytest.mark.parametrize("target", ["target", "target/llvm-cov", ".pup"])
    def test_a_build_in_a_cached_directory_is_inspected(self, capsys, target):
        state = _state()

        _guard(state, FakeEntries()).inspect(
            _build(RECOMPILES_SERDE, CLI_DIR / target)
        )

        assert _annotations() != []

    def test_a_build_outside_every_cached_directory_is_skipped(
        self, capsys, summary, tmp_path
    ):
        state = _state(on_main=True)
        entries = FakeEntries(_main_entries(state))

        _guard(state, entries).inspect(
            _build(RECOMPILES_SERDE, tmp_path / "target")
        )

        assert capsys.readouterr().out == ""
        assert entries.operations == []

    def test_a_crate_above_a_rebuilt_path_crate_is_not_reported(self, capsys):
        state = _state()
        output = _build_output(FLATE, PATCHED)

        _guard(state, FakeEntries()).inspect(_build(output))

        assert _annotations() == []

    def test_only_the_crates_above_a_rebuilt_path_crate_are_dropped(self):
        recompiled = RecompiledCrates.from_build(
            _build_output(FLATE, SERDE, PATCHED), RecordingLoader()
        )

        assert recompiled.package_ids == (SERDE,)


class TestRecompiledCrates:
    def test_lists_each_registry_git_and_sparse_crate_once(self):
        sparse = "sparse+https://index.example/#crate@1.0.0"
        output = _build_output(SERDE, SERDE, GIT_CRATE, sparse, KERNEL)

        recompiled = RecompiledCrates.from_build(output, RecordingLoader())

        assert recompiled.package_ids == (SERDE, GIT_CRATE, sparse)

    def test_a_fresh_build_recompiled_nothing_and_loads_no_graph(self):
        loader = RecordingLoader()

        recompiled = RecompiledCrates.from_build(CLEAN, loader)

        assert recompiled.package_ids == ()
        assert loader.calls == 0

    def test_reads_the_recompiles_of_a_captured_pty_stream(self):
        recompiled = RecompiledCrates.from_build(
            PTY_BUILD, RecordingLoader(DependencyGraph({}))
        )

        assert {p.rpartition("#")[2] for p in recompiled.package_ids} == {
            "itoa@1.0.18",
            "zmij@1.0.23",
            "serde_json@1.0.157",
            "serde_core@1.0.230",
            "memchr@2.8.3",
        }

    def test_reads_a_pty_stream_with_rendered_warnings_interleaved(self):
        warning = (
            "\x1b[1m\x1b[33mwarning\x1b[0m: unused variable: `x`\r\n"
            "  \x1b[1m\x1b[94m-->\x1b[0m src/lib.rs:1:5\r\n"
        )
        lines = PTY_BUILD.split("\r\n")
        interleaved = "\r\n".join(
            line + "\r\n" + warning for line in lines if line
        )

        recompiled = RecompiledCrates.from_build(
            interleaved, RecordingLoader(DependencyGraph({}))
        )

        assert len(recompiled.package_ids) == 5


@pytest.mark.parametrize(
    ("exact_hit", "on_main", "job_class", "recompiles", "expected"),
    [
        (False, True, JobClass.TEST_OR_CHECK, True, Verdict.NOTHING),
        (True, True, JobClass.TEST_OR_CHECK, False, Verdict.NOTHING),
        (True, False, JobClass.TEST_OR_CHECK, False, Verdict.NOTHING),
        (True, False, JobClass.TEST_OR_CHECK, True, Verdict.WARN),
        (True, False, JobClass.RELEASE_PATH, True, Verdict.WARN),
        (True, True, JobClass.TEST_OR_CHECK, True, Verdict.FAIL_AND_DELETE),
        (True, True, JobClass.RELEASE_PATH, True, Verdict.DELETE_AND_WARN),
        (True, True, JobClass.RELEASE_PATH, False, Verdict.NOTHING),
    ],
)
def test_the_verdict_follows_ref_job_class_and_recompile(
    exact_hit, on_main, job_class, recompiles, expected
):
    state = _state(exact_hit=exact_hit, on_main=on_main, job_class=job_class)
    recompiled = RecompiledCrates((SERDE,) if recompiles else ())

    assert verdict(state, recompiled) is expected


class TestFaults:
    @pytest.fixture(params=list(JobClass), ids=str)
    def job_class(self, request) -> JobClass:
        return request.param

    def _assert_fault_warned(self, capsys, summary, entries, fault_name):
        [annotation] = _annotations()
        assert annotation.startswith("::warning title=")
        assert fault_name in annotation
        assert "cargo build" in annotation
        assert len(_summary_lines(summary)) == 1
        assert entries.deleted == []

    def test_a_failed_listing_on_a_clean_hit_warns(
        self, capsys, summary, job_class
    ):
        state = _state(on_main=True, job_class=job_class)
        entries = FakeEntries(fault=CacheListingError("HTTP 500"))

        _guard(state, entries).inspect(_build(CLEAN))

        self._assert_fault_warned(capsys, summary, entries, "CacheListingError")

    def test_a_missing_job_token_on_main_warns(
        self, capsys, summary, job_class
    ):
        state = _state(on_main=True, job_class=job_class)
        entries = FakeEntries(fault=MissingJobTokenError("no GH_TOKEN"))

        _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        self._assert_fault_warned(
            capsys, summary, entries, "MissingJobTokenError"
        )

    def test_an_unavailable_dependency_graph_warns(
        self, capsys, summary, job_class
    ):
        state = _state(on_main=True, job_class=job_class)
        entries = FakeEntries(_main_entries(state))
        loader = RecordingLoader(
            fault=DependencyGraphUnavailableError("cargo metadata failed")
        )

        _guard(state, entries, loader).inspect(_build(RECOMPILES_SERDE))

        self._assert_fault_warned(
            capsys, summary, entries, "DependencyGraphUnavailableError"
        )

    def test_a_build_with_no_compiler_artefact_warns(
        self, capsys, summary, job_class
    ):
        state = _state(on_main=True, job_class=job_class)
        entries = FakeEntries(_main_entries(state))

        _guard(state, entries).inspect(_build("   Compiling serde v1.0.0"))

        self._assert_fault_warned(
            capsys, summary, entries, "UnreadableBuildOutputError"
        )

    def test_a_failed_build_with_no_compiler_artefact_is_no_fault(self, capsys):
        failed = GuardedBuild(
            CargoCommand(("build",)),
            {},
            CLI_DIR / "target",
            "",
            succeeded=False,
        )

        _guard(_state(), FakeEntries()).inspect(failed)

        assert _annotations() == []

    def test_an_invalid_prefix_with_a_recompile_warns(
        self, capsys, summary, job_class
    ):
        prefix = JobCachePrefix("not-a-hash", "check-cli", "Linux", "x64")
        state = _state(on_main=True, job_class=job_class, prefix=prefix)
        entries = FakeEntries(_main_entries(state))

        _guard(state, entries).inspect(_build(RECOMPILES_SERDE))

        self._assert_fault_warned(
            capsys, summary, entries, "InvalidCachePrefixError"
        )

    def test_any_other_exception_propagates(self):
        state = _state()
        loader = RecordingLoader(fault=KeyError("a bug"))

        with pytest.raises(KeyError):
            _guard(state, FakeEntries(), loader).inspect(
                _build(RECOMPILES_SERDE)
            )


def test_two_recompiling_builds_load_the_graph_once():
    loader = RecordingLoader()
    guard = _guard(_state(), FakeEntries(), loader)

    guard.inspect(_build(RECOMPILES_SERDE))
    guard.inspect(_build(RECOMPILES_SERDE))

    assert loader.calls == 1


class TestCountMemoisedEntries:
    def test_a_second_count_reuses_the_first(self, tmp_path):
        wrapped = FakeEntries([CacheEntry(1, "k", "refs/heads/main")])
        entries = CountMemoisedEntries(wrapped, tmp_path)

        assert entries.count_on_main("p") == 1
        assert CountMemoisedEntries(wrapped, tmp_path).count_on_main("p") == 1
        assert wrapped.operations == [("count", "p")]

    def test_another_prefix_is_counted_afresh(self, tmp_path):
        wrapped = FakeEntries()
        entries = CountMemoisedEntries(wrapped, tmp_path)

        entries.count_on_main("p")
        entries.count_on_main("q")

        assert wrapped.operations == [("count", "p"), ("count", "q")]

    def test_without_a_marker_directory_every_call_counts(self):
        wrapped = FakeEntries()
        entries = CountMemoisedEntries(wrapped, None)

        entries.count_on_main("p")
        entries.count_on_main("p")

        assert wrapped.operations == [("count", "p"), ("count", "p")]

    def test_listing_and_deleting_always_reach_the_entries(self, tmp_path):
        entry = CacheEntry(1, "k", "refs/heads/main")
        wrapped = FakeEntries([entry])
        entries = CountMemoisedEntries(wrapped, tmp_path)
        entries.count_on_main("p")

        assert entries.on_main("p") == [entry]
        assert entries.on_main("p") == [entry]
        entries.delete(entry)

        assert wrapped.operations[1:] == [
            ("list", "p"),
            ("list", "p"),
            ("delete", 1),
        ]


class TestJobReport:
    def test_a_warning_is_an_annotation_and_a_summary_line(self, tmp_path):
        summary = tmp_path / "summary"
        annotations = tmp_path / "annotations"

        JobReport(summary, annotations).warning(
            "Stale cargo cache", "serde recompiled"
        )

        assert annotations.read_text() == (
            "::warning title=Stale cargo cache::serde recompiled\n"
        )
        assert summary.read_text() == (
            "- **Stale cargo cache**: serde recompiled\n"
        )

    def test_an_error_is_an_annotation_and_a_summary_line(self, tmp_path):
        summary = tmp_path / "summary"
        summary.write_text("earlier\n")
        annotations = tmp_path / "annotations"
        annotations.write_text("::warning title=Earlier::finding\n")

        JobReport(summary, annotations).error(
            "Stale cargo cache", "serde recompiled"
        )

        assert annotations.read_text() == (
            "::warning title=Earlier::finding\n"
            "::error title=Stale cargo cache::serde recompiled\n"
        )
        assert summary.read_text() == (
            "earlier\n- **Stale cargo cache**: serde recompiled\n"
        )

    def test_a_job_log_never_carries_the_workflow_command(
        self, capsys, tmp_path
    ):
        JobReport(None, tmp_path / "annotations").warning(
            "Stale cargo cache", "serde recompiled"
        )

        output = capsys.readouterr()
        assert "::warning" not in output.out + output.err
        assert "Stale cargo cache: serde recompiled" in output.out

    def test_an_annotation_escapes_what_would_end_it(self, tmp_path):
        annotations = tmp_path / "annotations"

        JobReport(None, annotations).warning("a: b, c", "50%\nnext")

        assert annotations.read_text() == (
            "::warning title=a%3A b%2C c::50%25%0Anext\n"
        )

    def test_outside_a_runner_the_annotation_goes_to_stderr(self, capsys):
        JobReport(None, None).warning("Stale cargo cache", "serde recompiled")

        assert capsys.readouterr().err == (
            "::warning title=Stale cargo cache::serde recompiled\n"
        )

    def test_reports_appending_at_once_keep_every_annotation_whole(
        self, tmp_path
    ):
        annotations = tmp_path / "annotations"
        reporters = 8
        message = "x" * 100 * 1024
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "from tasks.shared.cargo_cache_guard import JobReport\n"
            "report = JobReport(None, Path(sys.argv[1]))\n"
            "for _ in range(4):\n"
            "    report.warning(sys.argv[2], sys.argv[3])\n"
        )

        processes = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    script,
                    str(annotations),
                    f"reporter {reporter}",
                    message,
                ],
                cwd=REPO_ROOT,
            )
            for reporter in range(reporters)
        ]
        assert [process.wait() for process in processes] == [0] * reporters

        assert sorted(annotations.read_text().splitlines()) == sorted(
            f"::warning title=reporter {reporter}::{message}"
            for reporter in range(reporters)
            for _ in range(4)
        )


def test_a_failed_resolve_is_an_unavailable_dependency_graph(monkeypatch):
    def fail():
        raise subprocess.CalledProcessError(101, ["cargo", "metadata"])

    monkeypatch.setattr(cargo_cache_guard, "resolved_dependencies", fail)

    with pytest.raises(DependencyGraphUnavailableError):
        load_dependency_graph()


FOR_CI_ENVIRONMENT = {
    "ACCELERATOR_RUST_CACHE_HIT": "true",
    "ACCELERATOR_RUST_CACHE_KEY": MANIFEST_HASH,
    "GITHUB_JOB": "check-cli",
    "GITHUB_REF": "refs/heads/main",
    "RUNNER_OS": "Linux",
    "RUNNER_ARCH": "X64",
}


class TestForCi:
    def test_there_is_no_guard_outside_a_cache_job(self, stub_gh: StubGh):
        assert CacheGuard.for_ci({}) is None
        assert stub_gh.calls == []

    def test_an_incomplete_state_warns_and_gives_no_guard(self):
        environment = {
            **FOR_CI_ENVIRONMENT,
            "ACCELERATOR_RUST_CACHE_KEY": "",
            "RUNNER_TEMP": os.environ["RUNNER_TEMP"],
        }

        assert CacheGuard.for_ci(environment) is None

        [annotation] = _annotations()
        assert "IncompleteCacheStateError" in annotation
        assert "v0-rust" not in annotation

    def test_main_without_the_job_token_warns(self, stub_gh: StubGh):
        guard = CacheGuard.for_ci(
            {**FOR_CI_ENVIRONMENT, "RUNNER_TEMP": os.environ["RUNNER_TEMP"]}
        )

        assert guard is not None
        guard.inspect(_build(CLEAN))

        [annotation] = _annotations()
        assert "MissingJobTokenError" in annotation
        assert stub_gh.calls == []

    def test_main_lists_through_gh_once_per_job(
        self, capsys, stub_gh: StubGh, tmp_path
    ):
        stub_gh.answer("cache list", stdout="[]")
        environment = {
            **FOR_CI_ENVIRONMENT,
            "GH_TOKEN": "token",
            "RUNNER_TEMP": str(tmp_path),
        }

        for _ in range(2):
            guard = CacheGuard.for_ci(environment)
            assert guard is not None
            guard.inspect(_build(CLEAN))

        assert [call[:2] for call in stub_gh.calls] == [["cache", "list"]]
        assert "0 entries on refs/heads/main" in capsys.readouterr().out
