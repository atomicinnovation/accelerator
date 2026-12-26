"""Real cargo over a probe crate whose build script has been zero-filled.

Apple's ``posix_spawnp`` hands a file the kernel refuses with ``ENOEXEC``
to ``/bin/sh``; that fallback is what prints the signature, so the tests
run only on macOS.
"""

import json
import sys
import uuid
from pathlib import Path

import pytest
from invoke import Config, Context, Result, UnexpectedExit

from tasks.shared.build_script_evidence import (
    BuildScriptEvidence,
    examine_build_script,
)
from tasks.shared.build_script_retry import (
    RETRY_ANNOTATION_TITLE,
    run_cargo_retrying_an_unexecutable_build_script,
)
from tasks.shared.cargo import run_cargo
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.unexecutable_build_script import UnexecutableBuildScript
from tasks.shared.workflow_annotations import ANNOTATIONS_FILE_NAME
from tests.support.cache_guards import (
    RecordingGuard,
    guarding_every_cargo_call,
)
from tests.support.tools import require

pytestmark = pytest.mark.skipif(
    sys.platform != "darwin",
    reason="only macOS's posix_spawnp falls back to /bin/sh on ENOEXEC",
)

PROBE_BUILD_SCRIPT_SOURCE = """\
fn main() {
    println!("cargo:rerun-if-env-changed=PROBE_RUN");
    println!("cargo:warning=probe build script ran");
}
"""


@pytest.fixture(autouse=True)
def annotations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    runner_temp = tmp_path / "runner-temp"
    runner_temp.mkdir()
    monkeypatch.setenv("RUNNER_TEMP", str(runner_temp))
    return runner_temp / ANNOTATIONS_FILE_NAME


@pytest.fixture
def probe(tmp_path: Path) -> Path:
    require("cargo")
    crate = tmp_path / "probe"
    (crate / "src").mkdir(parents=True)
    (crate / "Cargo.toml").write_text(
        '[package]\nname = "probe"\nversion = "0.1.0"\nedition = "2021"\n\n'
        "[workspace]\n"
    )
    (crate / "build.rs").write_text(PROBE_BUILD_SCRIPT_SOURCE)
    (crate / "src" / "lib.rs").write_text("")
    return crate


def a_quiet_context() -> Context:
    return Context(Config(overrides={"run": {"in_stream": False}}))


class CountingContext(Context):
    def __init__(self):
        super().__init__(Config(overrides={"run": {"in_stream": False}}))
        self.runs = 0

    def run(self, command, **kwargs):
        self.runs += 1
        return super().run(command, **kwargs)


def build_probe(
    probe: Path, run: str, context: Context | None = None, **options
) -> Result:
    return run_cargo(
        context or a_quiet_context(),
        CargoCommand(("build",), manifest=probe / "Cargo.toml"),
        environment={
            "CARGO_TARGET_DIR": str(probe / "target"),
            "PROBE_RUN": run,
        },
        guard=RecordingGuard(),
        hide=True,
        **options,
    )


def a_new_run() -> str:
    return uuid.uuid4().hex


def the_probes_build_script(probe: Path) -> Path:
    [script] = (probe / "target" / "debug" / "build").glob(
        "probe-*/build-script-build"
    )
    return script


def the_probes_build_script_original(probe: Path) -> Path:
    script = the_probes_build_script(probe)
    [original] = (
        sibling
        for sibling in script.parent.glob("build_script_build-*")
        if sibling.suffix != ".d"
    )
    return original


def inject_unexecutable_build_script(probe: Path) -> bytes:
    original = the_probes_build_script_original(probe)
    executable = original.read_bytes()
    with original.open("r+b") as file:
        file.write(bytes(len(executable)))
    return executable


def restore_build_script(probe: Path, executable: bytes) -> None:
    original = the_probes_build_script_original(probe)
    fresh = original.with_name(f"{original.name}.restored")
    fresh.write_bytes(executable)
    fresh.chmod(original.stat().st_mode)
    fresh.replace(original)


def build_script_executed(stdout: str) -> bool:
    return any(
        json.loads(line).get("reason") == "build-script-executed"
        for line in stdout.splitlines()
        if line.startswith("{")
    )


def test_real_cargo_reports_an_injected_build_script_as_unexecutable(probe):
    build_probe(probe, a_new_run())
    inject_unexecutable_build_script(probe)

    result = build_probe(probe, a_new_run(), warn=True)

    assert result.failed
    assert UnexecutableBuildScript.reported_in(
        result.stderr
    ) == UnexecutableBuildScript(
        package="probe", path=the_probes_build_script(probe)
    )


def test_real_cargo_reruns_a_restored_build_script_with_nothing_changed(probe):
    build_probe(probe, a_new_run())
    original = inject_unexecutable_build_script(probe)
    failed_run = a_new_run()
    build_probe(probe, failed_run, warn=True)
    restore_build_script(probe, original)

    result = build_probe(probe, failed_run)

    assert build_script_executed(result.stdout)
    assert "probe build script ran" in result.stderr


@pytest.fixture
def retrying_build_of(monkeypatch: pytest.MonkeyPatch):
    guarding_every_cargo_call(monkeypatch, RecordingGuard())

    def build(
        probe: Path,
        run: str,
        context: Context,
        examination=examine_build_script,
    ) -> Result:
        monkeypatch.setenv("CARGO_TARGET_DIR", str(probe / "target"))
        monkeypatch.setenv("PROBE_RUN", run)
        return run_cargo_retrying_an_unexecutable_build_script(
            context,
            CargoCommand(("build",), manifest=probe / "Cargo.toml"),
            examination=examination,
        )

    return build


def test_a_build_script_that_reads_back_valid_on_the_retry_runs(
    probe, annotations, capsys, retrying_build_of
):
    build_probe(probe, a_new_run())
    executable = inject_unexecutable_build_script(probe)

    def examine_then_read_back_valid(path: Path) -> BuildScriptEvidence:
        evidence = examine_build_script(path)
        restore_build_script(probe, executable)
        return evidence

    context = CountingContext()
    result = retrying_build_of(
        probe, a_new_run(), context, examine_then_read_back_valid
    )

    assert context.runs == 2
    assert result.ok
    assert build_script_executed(result.stdout)
    assert "probe build script ran" in result.stderr
    assert "0000 0000 0000 0000" in capsys.readouterr().err
    assert RETRY_ANNOTATION_TITLE in annotations.read_text()


def test_a_build_script_still_invalid_on_the_retry_fails_after_one_retry(
    probe, retrying_build_of
):
    build_probe(probe, a_new_run())
    inject_unexecutable_build_script(probe)

    context = CountingContext()
    with pytest.raises(UnexpectedExit) as failure:
        retrying_build_of(probe, a_new_run(), context)

    assert context.runs == 2
    assert UnexecutableBuildScript.reported_in(failure.value.result.stderr)


@pytest.mark.parametrize(
    "build_script",
    [
        "fn main() { std::process::exit(126); }\n",
        "fn main() { this does not compile }\n",
    ],
    ids=["exits 126 itself", "fails to compile"],
)
def test_a_build_script_failing_for_itself_is_never_retried(
    probe, annotations, capsys, build_script, retrying_build_of
):
    (probe / "build.rs").write_text(build_script)

    context = CountingContext()
    with pytest.raises(UnexpectedExit):
        retrying_build_of(probe, a_new_run(), context)

    assert context.runs == 1
    assert not annotations.exists()
    assert "Retrying" not in capsys.readouterr().err
