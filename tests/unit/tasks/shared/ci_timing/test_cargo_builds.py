"""The cargo builds a task ran, and the workspace crates each compiled.

``cargo-builds/prerelease-prepare.log.gz`` holds every ``prerelease:prepare``
line carrying a ``Compiling`` or ``Finished`` from job 153044823550 (``Create
prerelease`` of run 49681181761), taken with ``gh api
--allow-escape-sequences
repos/atomicinnovation/accelerator/actions/jobs/153044823550/logs``,
``grep -aE '\\[prerelease:prepare\\].*(Compiling|Finished)'`` and
``gzip -9``.
"""

import gzip
from datetime import UTC, datetime

import pytest

from tasks.shared.build_measurement.timeline import StampedLine, transcripts
from tasks.shared.ci_timing.cargo_builds import cargo_builds
from tasks.shared.ci_timing.job_log import read_job_log
from tasks.shared.ci_timing.record import CargoBuild
from tasks.shared.paths import REPO_ROOT

FIXTURE = (
    REPO_ROOT
    / "tests/unit/tasks/fixtures/ci-timing/cargo-builds"
    / "prerelease-prepare.log.gz"
)
CHECKOUT = "/home/runner/work/accelerator/accelerator"


def _lines(*texts: str) -> list[StampedLine]:
    return [
        StampedLine(at=float(at), text=text) for at, text in enumerate(texts)
    ]


def test_a_build_is_timed_by_cargos_finished_line():
    builds = cargo_builds(
        _lines(
            "    Finished `release` profile [optimized] target(s) in 20m 40s"
        )
    )

    assert builds == (
        CargoBuild(profile="release", seconds=1240.0, workspace_crates=()),
    )


def test_a_build_under_a_minute_is_timed_to_the_hundredth():
    builds = cargo_builds(
        _lines("    Finished `test` profile [unoptimized] target(s) in 4.07s")
    )

    assert builds == (
        CargoBuild(profile="test", seconds=4.07, workspace_crates=()),
    )


def test_a_build_names_the_workspace_crates_compiled_since_the_last():
    builds = cargo_builds(
        _lines(
            f"   Compiling kernel v1.0.0 ({CHECKOUT}/cli/kernel)",
            "   Compiling serde v1.0.219",
            "    Finished `release` profile [optimized] target(s) in 1m 24s",
            f"   Compiling accelerator v1.0.0 ({CHECKOUT}/cli/launcher)",
            "    Finished `release` profile [optimized] target(s) in 2m 03s",
        )
    )

    assert [build.workspace_crates for build in builds] == [
        ("kernel",),
        ("accelerator",),
    ]


def test_coloured_lines_are_read_as_plain_ones():
    builds = cargo_builds(
        _lines(
            "\x1b[1m\x1b[32m   Compiling\x1b[0m kernel v1.0.0 "
            f"({CHECKOUT}/cli/kernel)",
            "\x1b[1m\x1b[32m    Finished\x1b[0m `release` profile "
            "[optimized] target(s) in 1m 24s",
        )
    )

    assert builds == (
        CargoBuild(
            profile="release", seconds=84.0, workspace_crates=("kernel",)
        ),
    )


def test_mises_finished_in_line_is_no_cargo_build():
    assert cargo_builds(_lines("Finished in 6094.10s")) == ()


def test_the_cli_cross_compile_of_job_153044823550():
    text = gzip.decompress(FIXTURE.read_bytes()).decode()
    by_task = transcripts(
        read_job_log(text, datetime(2026, 12, 16, 0, 38, tzinfo=UTC))
    )

    builds = cargo_builds(by_task["prerelease:prepare"].counted)

    assert [build.seconds for build in builds] == pytest.approx(
        [84, 76, 166, 163, 1240, 1356, 1422, 1511]
    )
    assert ["accelerator" in build.workspace_crates for build in builds] == [
        False
    ] * 4 + [True] * 4
