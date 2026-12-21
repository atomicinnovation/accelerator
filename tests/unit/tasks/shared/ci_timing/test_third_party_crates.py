"""Crates compiled from outside the checkout's ``cli/`` workspace.

``third-party-crates/unit-ubuntu.log.gz`` and ``unit-macos.log.gz`` hold
every ``test:unit:cli`` and ``test:unit:visualiser`` line carrying a
``Compiling`` or ``Finished in`` from the ``Run unit tests (ubuntu-latest)``
and ``(macos-latest)`` logs of run 49881498629, taken from its attempt-1 logs
zip (``gh api
repos/atomicinnovation/accelerator/actions/runs/49881498629/attempts/1/logs``)
with ``grep -E '\\[test:unit:(cli|visualiser)\\].*(Compiling |Finished in )'``
and ``gzip -9``.
"""

import gzip
from datetime import UTC, datetime

import pytest

from tasks.shared.build_measurement.timeline import StampedLine, transcripts
from tasks.shared.ci_timing.job_log import read_job_log
from tasks.shared.ci_timing.third_party_crates import third_party_crates
from tasks.shared.paths import REPO_ROOT

FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/third-party-crates"
UBUNTU_CHECKOUT = "/home/runner/work/accelerator/accelerator"
MACOS_CHECKOUT = "/Users/runner/work/accelerator/accelerator"


def _compiling(*crates: str) -> list[StampedLine]:
    return [
        StampedLine(at=float(at), text=f"   Compiling {crate}")
        for at, crate in enumerate(crates)
    ]


def test_a_registry_crate_counts():
    assert third_party_crates(_compiling("serde v1.0.219")) == 1


def test_a_git_crate_counts():
    assert (
        third_party_crates(
            _compiling(
                "gix v0.66.0 (https://github.com/GitoxideLabs/gitoxide#abc1234)"
            )
        )
        == 1
    )


@pytest.mark.parametrize("checkout", [UBUNTU_CHECKOUT, MACOS_CHECKOUT])
def test_a_workspace_crate_does_not_count(checkout):
    assert (
        third_party_crates(
            _compiling(
                f"accelerator-corpus v1.24.0 ({checkout}/cli/corpus-cli)"
            )
        )
        == 0
    )


@pytest.mark.parametrize("path", ["vendor/patched-crate", "cli-extra/helper"])
def test_a_path_crate_outside_the_cli_workspace_counts(path):
    assert (
        third_party_crates(
            _compiling(f"helper v0.1.0 ({UBUNTU_CHECKOUT}/{path})")
        )
        == 1
    )


def test_a_crate_compiled_twice_counts_once():
    assert (
        third_party_crates(
            _compiling("serde v1.0.219", "serde v1.0.219", "serde v1.0.218")
        )
        == 2
    )


def test_a_progress_line_holding_several_units_counts_each():
    line = StampedLine(
        at=0.0,
        text="   Compiling libc v0.2.177\r   Compiling cfg-if v1.0.4",
    )

    assert third_party_crates([line]) == 2


def test_lines_without_a_compiling_unit_count_nothing():
    lines = [
        StampedLine(0.0, "    Checking serde v1.0.219"),
        StampedLine(1.0, "    Finished `dev` profile in 0.53s"),
    ]

    assert third_party_crates(lines) == 0


@pytest.mark.parametrize(
    ("fixture", "cli", "visualiser"),
    [("unit-ubuntu.log.gz", 385, 243), ("unit-macos.log.gz", 393, 240)],
)
def test_the_unit_jobs_of_run_49881498629(fixture, cli, visualiser):
    text = gzip.decompress((FIXTURES / fixture).read_bytes()).decode()
    by_task = transcripts(
        read_job_log(text, datetime(2026, 12, 16, 19, 13, tzinfo=UTC))
    )

    assert third_party_crates(by_task["test:unit:cli"].counted) == cli
    assert (
        third_party_crates(by_task["test:unit:visualiser"].counted)
        == visualiser
    )
