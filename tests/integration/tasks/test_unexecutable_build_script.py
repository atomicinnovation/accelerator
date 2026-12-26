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
from invoke import Config, Context, Result

from tasks.shared.cargo import run_cargo
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.unexecutable_build_script import UnexecutableBuildScript
from tests.support.cache_guards import RecordingGuard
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
def runner_temp_in_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path / "runner-temp"))
    (tmp_path / "runner-temp").mkdir()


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
