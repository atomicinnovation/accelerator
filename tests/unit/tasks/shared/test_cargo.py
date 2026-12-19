import io
import json
import os
import shlex
from pathlib import Path

import pytest
from invoke import Exit, UnexpectedExit

from tasks.shared import cargo_cache_guard
from tasks.shared.cargo import (
    UNGUARDED_CALLS,
    HumanReadableEcho,
    UnknownCargoCallError,
    run_cargo,
)
from tasks.shared.cargo_cache_guard import GuardedBuild, StaleCacheEntryError
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.cargo_metadata import DependencyGraph
from tasks.shared.paths import CLI_DIR, CLI_WORKSPACE_CARGO_TOML, REPO_ROOT
from tasks.shared.workflow_annotations import ANNOTATIONS_FILE_NAME
from tests.unit.tasks import recording_context
from tests.unit.tasks.stub_gh import StubGh

CARGO_FORMAT = "--message-format=json-render-diagnostics"
FORWARDED_FORMAT = "--cargo-message-format=json-render-diagnostics"
SERDE = "registry+https://github.com/rust-lang/crates.io-index#serde@1.0.0"
MANIFEST_HASH = (
    "9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e"
)


def _artefact(package_id: str, *, fresh: bool) -> str:
    return json.dumps(
        {
            "reason": "compiler-artifact",
            "package_id": package_id,
            "fresh": fresh,
        }
    )


RECOMPILES_SERDE = _artefact(SERDE, fresh=False) + "\n"
CLEAN = _artefact(SERDE, fresh=True) + "\n"


class RecordingGuard:
    def __init__(self, fault: Exception | None = None):
        self.builds: list[GuardedBuild] = []
        self.fault = fault

    def inspect(self, build: GuardedBuild) -> None:
        self.builds.append(build)
        if self.fault:
            raise self.fault


class RecordingContext(recording_context.RecordingContext):
    def __init__(self, stdout: str = CLEAN, exited: int = 0):
        super().__init__(stdout=stdout, exited=exited)


def _argv(context: RecordingContext) -> list[str]:
    return shlex.split(context.only_call[0])


@pytest.mark.parametrize(
    "subcommand", ["build", "check", "clippy", "test", "zigbuild", "pup"]
)
def test_a_cargo_subcommand_prints_cargos_messages(subcommand):
    context = RecordingContext()

    run_cargo(
        context,
        CargoCommand((subcommand,), ("--locked", "--", "-D", "warnings")),
        guard=RecordingGuard(),
    )

    assert _argv(context)[-5:] == [
        "--locked",
        CARGO_FORMAT,
        "--",
        "-D",
        "warnings",
    ]


def test_nextest_forwards_cargos_messages():
    context = RecordingContext()

    run_cargo(
        context,
        CargoCommand(("nextest", "run"), ("--workspace", "--", "filter")),
        guard=RecordingGuard(),
    )

    assert _argv(context) == [
        "cargo",
        "nextest",
        "run",
        "--manifest-path",
        str(CLI_WORKSPACE_CARGO_TOML),
        "--workspace",
        FORWARDED_FORMAT,
        "--",
        "filter",
    ]


def test_llvm_cov_nextest_forwards_cargos_messages():
    context = RecordingContext()

    run_cargo(
        context, CargoCommand(("llvm-cov", "nextest")), guard=RecordingGuard()
    )

    assert _argv(context)[-1] == FORWARDED_FORMAT


def test_cargo_pup_runs_from_its_directory_with_no_manifest_or_target():
    context = RecordingContext()

    run_cargo(
        context,
        CargoCommand(
            ("pup",),
            toolchain="nightly-2026-01-22",
            builds_into=Path(".pup"),
            manifest=None,
        ),
        cwd=CLI_DIR,
        guard=RecordingGuard(),
    )

    command, cwd, _ = context.only_call
    assert shlex.split(command) == [
        "cargo",
        "+nightly-2026-01-22",
        "pup",
        CARGO_FORMAT,
    ]
    assert cwd == str(CLI_DIR)


def test_an_unknown_compiling_call_is_refused():
    with pytest.raises(UnknownCargoCallError, match="doc"):
        run_cargo(RecordingContext(), CargoCommand(("doc",)))


def test_the_unguarded_calls_are_exactly_the_reviewed_ones():
    assert UNGUARDED_CALLS == {
        ("nextest", "list"): (
            "its stdout must be the one JSON document nextest prints for the "
            "listing, so cargo's messages cannot share it"
        ),
        ("public-api",): (
            "its stdout is the rendered API compared byte for byte with the "
            "snapshot, and it passes no message format to its rustdoc build"
        ),
    }


@pytest.mark.parametrize("subcommand", sorted(UNGUARDED_CALLS))
def test_an_unguarded_call_runs_as_given_and_is_never_inspected(subcommand):
    context = RecordingContext(stdout="{}")
    guard = RecordingGuard()

    result = run_cargo(
        context, CargoCommand(subcommand, ("--x",)), hide="out", guard=guard
    )

    command, _, kwargs = context.only_call
    assert shlex.split(command)[-1] == "--x"
    assert "out_stream" not in kwargs
    assert kwargs["hide"] == "out"
    assert guard.builds == []
    assert result.stdout == "{}"


def test_keeps_the_callers_environment_pty_hide_and_warn():
    context = RecordingContext(exited=1)

    result = run_cargo(
        context,
        CargoCommand(("build",)),
        environment={"CARGO_TARGET_DIR": "cli/target/x"},
        pty=True,
        hide="err",
        warn=True,
        guard=RecordingGuard(),
    )

    _, _, kwargs = context.only_call
    assert kwargs["env"]["CARGO_TARGET_DIR"] == "cli/target/x"
    assert kwargs["replace_env"] is True
    assert kwargs["pty"] is True
    assert kwargs["hide"] == "err"
    assert result.exited == 1


@pytest.mark.parametrize("pty", [False, True])
@pytest.mark.parametrize(
    ("hide", "echoes"), [(None, True), ("out", False), (True, False)]
)
def test_echoes_through_the_message_free_stream_unless_stdout_is_hidden(
    pty, hide, echoes
):
    context = RecordingContext(stdout=RECOMPILES_SERDE)

    result = run_cargo(
        context,
        CargoCommand(("build",)),
        pty=pty,
        hide=hide,
        guard=RecordingGuard(),
    )

    _, _, kwargs = context.only_call
    assert isinstance(kwargs.get("out_stream"), HumanReadableEcho) is echoes
    assert kwargs["pty"] is pty
    assert result.stdout == RECOMPILES_SERDE


def test_a_guarded_call_is_inspected_as_it_ran():
    context = RecordingContext(stdout=RECOMPILES_SERDE)
    guard = RecordingGuard()

    run_cargo(
        context,
        CargoCommand(("build",)),
        environment={"CARGO_TARGET_DIR": "cli/target/llvm-cov-target"},
        cwd=REPO_ROOT,
        guard=guard,
    )

    [build] = guard.builds
    assert build.command.argv()[-1] == CARGO_FORMAT
    assert build.environment["CARGO_TARGET_DIR"] == "cli/target/llvm-cov-target"
    assert build.target_directory == CLI_DIR / "target/llvm-cov-target"
    assert build.output == RECOMPILES_SERDE
    assert build.succeeded


def test_a_failing_guarded_call_is_inspected_then_raises():
    context = RecordingContext(exited=101)
    guard = RecordingGuard()

    with pytest.raises(UnexpectedExit):
        run_cargo(context, CargoCommand(("build",)), guard=guard)

    [build] = guard.builds
    assert not build.succeeded
    assert context.only_call[2]["warn"] is True


def test_a_failing_guarded_call_returns_when_the_caller_warns():
    context = RecordingContext(exited=101)

    result = run_cargo(
        context, CargoCommand(("build",)), warn=True, guard=RecordingGuard()
    )

    assert result.exited == 101


def test_a_stale_cache_entry_ends_the_task_with_the_guards_message():
    guard = RecordingGuard(fault=StaleCacheEntryError("serde recompiled"))

    with pytest.raises(Exit) as raised:
        run_cargo(RecordingContext(), CargoCommand(("build",)), guard=guard)

    assert raised.value.message == "serde recompiled"
    assert raised.value.code == 1


def test_nothing_is_inspected_outside_a_cache_job(capsys, stub_gh: StubGh):
    run_cargo(
        RecordingContext(stdout=RECOMPILES_SERDE), CargoCommand(("build",))
    )

    assert capsys.readouterr().out == ""
    assert stub_gh.calls == []


JOB_TOKENS = {
    "GH_TOKEN": "gh",
    "GITHUB_TOKEN": "github",
    "MISE_GITHUB_TOKEN": "mise",
}


@pytest.mark.parametrize(
    "command",
    [CargoCommand(("build",)), CargoCommand(("public-api",))],
    ids=["guarded", "unguarded"],
)
def test_cargo_runs_without_the_job_token(monkeypatch, command):
    for name, value in JOB_TOKENS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("ACCELERATOR_PROBE", "kept")
    context = RecordingContext()

    run_cargo(
        context,
        command,
        environment={**JOB_TOKENS, "CARGO_PROFILE": "dev"},
        guard=RecordingGuard(),
    )

    environment = context.only_call[2]["env"]
    assert not set(JOB_TOKENS) & set(environment)
    assert environment["ACCELERATOR_PROBE"] == "kept"
    assert environment["CARGO_PROFILE"] == "dev"


def test_cargo_inherits_only_the_environment_it_is_given(monkeypatch):
    monkeypatch.setenv("ACCELERATOR_HANDED_OVER", "from-outside")
    monkeypatch.setenv("GH_TOKEN", "github")
    context = RecordingContext()

    run_cargo(
        context,
        CargoCommand(("build",)),
        inherited={"PATH": "/bin", "GH_TOKEN": "github"},
        environment={"CARGO_PROFILE": "dev"},
        guard=RecordingGuard(),
    )

    assert context.only_call[2]["env"] == {
        "PATH": "/bin",
        "CARGO_PROFILE": "dev",
    }


class TestTheRealGuardOnAPullRequest:
    @pytest.fixture
    def pull_request_job(self, monkeypatch):
        for name, value in {
            "ACCELERATOR_RUST_CACHE_HIT": "true",
            "ACCELERATOR_RUST_CACHE_KEY": MANIFEST_HASH,
            "GITHUB_JOB": "check-cli",
            "GITHUB_REF": "refs/pull/306/merge",
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "X64",
        }.items():
            monkeypatch.setenv(name, value)

    @pytest.fixture
    def graph_loads(self, monkeypatch) -> list[int]:
        loads: list[int] = []

        def resolve() -> DependencyGraph:
            loads.append(1)
            return DependencyGraph({})

        monkeypatch.setattr(cargo_cache_guard, "resolved_dependencies", resolve)
        return loads

    @pytest.mark.usefixtures("pull_request_job")
    def test_a_recompile_warns_once_per_build_and_loads_the_graph_once(
        self, capsys, stub_gh: StubGh, graph_loads
    ):
        for _ in range(2):
            run_cargo(
                RecordingContext(stdout=RECOMPILES_SERDE),
                CargoCommand(("build",)),
            )

        output = capsys.readouterr().out
        annotations = Path(os.environ["RUNNER_TEMP"]) / ANNOTATIONS_FILE_NAME
        assert output.count("job cache prefix v0-rust-") == 2
        assert (
            annotations.read_text().count(
                "::warning title=Stale cargo cache entry::"
            )
            == 2
        )
        assert graph_loads == [1]
        assert stub_gh.calls == []

    @pytest.mark.usefixtures("pull_request_job")
    def test_an_incomplete_state_warns_once_per_process(
        self, capsys, monkeypatch
    ):
        monkeypatch.delenv("ACCELERATOR_RUST_CACHE_KEY")

        for _ in range(2):
            run_cargo(RecordingContext(), CargoCommand(("build",)))

        output = capsys.readouterr().out
        assert output.count("IncompleteCacheStateError") == 1


class TestHumanReadableEcho:
    def test_writes_each_line_as_soon_as_it_ends(self):
        sink = io.StringIO()
        echo = HumanReadableEcho(sink)

        echo.write("   Compi")
        assert sink.getvalue() == ""
        echo.write("ling serde\n   Fini")

        assert sink.getvalue() == "   Compiling serde\n"

    def test_never_writes_a_cargo_message(self):
        sink = io.StringIO()
        echo = HumanReadableEcho(sink)

        echo.write('test a ... ok\n{"reason":"compiler-')
        echo.write('artifact"}\r\nwarning: unused\r\n')

        assert sink.getvalue() == "test a ... ok\nwarning: unused\r\n"

    def test_a_trailing_line_is_written_when_the_echo_finishes(self):
        sink = io.StringIO()
        echo = HumanReadableEcho(sink)
        echo.write("no newline")

        echo.finish()

        assert sink.getvalue() == "no newline"

    def test_a_trailing_cargo_message_is_never_written(self):
        sink = io.StringIO()
        echo = HumanReadableEcho(sink)
        echo.write('{"reason":"build-finished"}')

        echo.finish()

        assert sink.getvalue() == ""
