"""A job's logical CPU count, read from the contract line the CI jobs print.

The prefixed and bare forms are captured from run 49881498629's
``Run integration tests (macos-latest)`` log; the shell form is the line
``echo "logical CPUs (psutil): $(getconf _NPROCESSORS_ONLN)"`` prints, whose
header and echoed command also appear in the log.
"""

import re
from datetime import UTC, datetime

import pytest

from tasks.shared import ci_log_contract
from tasks.shared.ci_timing.cpu_count import cpu_count
from tasks.shared.ci_timing.job_log import read_job_log
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reported,
)

STARTED_AT = datetime(2026, 12, 16, 19, 18, 0, tzinfo=UTC)


def _lines(*texts: str):
    return read_job_log(
        "".join(f"2026-12-16T19:19:50.1927110Z {text}\n" for text in texts),
        STARTED_AT,
    )


@pytest.mark.parametrize(
    "line",
    [
        "\x1b[35m\x1b[2m[host:cpu-counts]\x1b[0m logical CPUs (psutil): 3",
        "logical CPUs (psutil): 3",
    ],
)
def test_the_host_task_line_gives_the_count(line):
    assert cpu_count(_lines("physical cores (psutil): 3", line)) == Reported(
        value=3
    )


def test_the_shell_form_gives_the_count_and_its_command_does_not():
    lines = _lines(
        '##[group]Run echo "logical CPUs (psutil): '
        '$(getconf _NPROCESSORS_ONLN)"',
        '\x1b[36;1mecho "logical CPUs (psutil): '
        '$(getconf _NPROCESSORS_ONLN)"\x1b[0m',
        "shell: /usr/bin/bash --noprofile --norc -e -o pipefail {0}",
        "logical CPUs (psutil): 5",
    )

    assert cpu_count(lines) == Reported(value=5)


def test_a_log_without_the_line_does_not_report_a_count():
    assert cpu_count(_lines("physical cores (psutil): 3")) == NotReported(
        reason=NotReportedReason.NO_CPU_COUNT_LINE
    )


def test_the_line_is_matched_by_the_contract(monkeypatch):
    monkeypatch.setattr(
        ci_log_contract,
        "LOGICAL_CPUS_LINE",
        re.compile(r"processors: (?P<count>\d+)"),
    )

    assert cpu_count(_lines("processors: 7")) == Reported(value=7)
