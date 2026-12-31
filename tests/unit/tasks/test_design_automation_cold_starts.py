import json
import os
import re
import subprocess

import pytest
from invoke import Context, Exit, Result

from tasks.shared.paths import REPO_ROOT
from tasks.shared.workflow_annotations import annotations_file
from tasks.test import integration
from tasks.test.cold_starts import (
    SLOW_MEDIAN_COLD_START_MS,
    finished_cold_starts_ms,
)
from tasks.test.design_automation import PLAYWRIGHT_DIR

_BREAKDOWN = "(playwright-core load 9ms, launch 9ms, page setup 9ms)"


def _warm_up(cold_start_ms=3000):
    return Result(
        stdout="design-automation: Chromium warm-up: "
        f"cold start {cold_start_ms}ms {_BREAKDOWN}\n"
    )


def _suites(*cold_starts_ms, failed=0):
    return Result(
        stdout="".join(
            f"ok {number} - a command\n# cold start {ms}ms {_BREAKDOWN}\n"
            for number, ms in enumerate(cold_starts_ms, start=1)
        )
        + f"# pass {40 - failed}\n# fail {failed}\n# skipped 0\n",
        exited=1 if failed else 0,
    )


@pytest.fixture
def run_lane(mocker, monkeypatch, tmp_path):
    monkeypatch.setenv("ACCELERATOR_TREE_DRIVER", str(tmp_path))
    monkeypatch.setenv("ACCELERATOR_TREE_BROWSER", str(tmp_path))

    def run(suites, warm_up=None, filter_=None):
        context = mocker.MagicMock(spec=Context)
        context.run.side_effect = [warm_up or _warm_up(), suites]
        integration.design_automation(context, filter_=filter_)

    return run


def _annotations_file():
    path = annotations_file(os.environ)
    assert path is not None
    return path


def _warning_of(median, count):
    return (
        "::warning title=Chromium cold starts are slow in the "
        "design-automation lane::"
        f"The median of {count} cold starts was {median}ms, above 10000ms.\n"
    )


@pytest.mark.parametrize(
    ("cold_starts_ms", "median"),
    [
        ((3000, 10001, 25000), "10001"),
        ((3000, 9000, 12000, 25000), "10500"),
        ((10000, 10001), "10000.5"),
    ],
    ids=["odd-count", "even-count", "just-above"],
)
def test_a_slow_median_cold_start_warns_once_and_the_lane_passes(
    run_lane, cold_starts_ms, median
):
    run_lane(_suites(*cold_starts_ms))

    assert _annotations_file().read_text() == _warning_of(
        median, len(cold_starts_ms)
    )


def test_a_lane_that_fails_still_warns_of_a_slow_median(run_lane):
    with pytest.raises(
        Exit, match=r"^1 design-automation runtime test\(s\) failed$"
    ):
        run_lane(_suites(12000, failed=1))

    assert _annotations_file().read_text() == _warning_of(12000, 1)


@pytest.mark.parametrize(
    "lane_run",
    [
        {"suites": _suites(3000, 10000, 25000)},
        {"suites": _suites(*[3000] * 20, 30000)},
        {"suites": _suites(12000), "filter_": "a command"},
        {"suites": _suites()},
        {"suites": _suites(3000), "warm_up": _warm_up(60000)},
    ],
    ids=[
        "a-median-at-the-threshold",
        "one-slow-cold-start-among-many",
        "a-filtered-run",
        "no-finished-cold-start",
        "a-slow-warm-up",
    ],
)
def test_no_warning_is_raised_after(run_lane, lane_run):
    run_lane(**lane_run)

    assert not _annotations_file().exists()


@pytest.mark.parametrize("failed", [0, 1], ids=["passing", "failing"])
def test_a_warning_that_cannot_be_written_leaves_the_lane_s_result(
    run_lane, capsys, failed
):
    _annotations_file().mkdir()

    if failed:
        with pytest.raises(Exit, match="1 design-automation runtime test"):
            run_lane(_suites(12000, failed=failed))
    else:
        run_lane(_suites(12000))

    assert (
        'could not write the annotation "Chromium cold starts are slow'
        in capsys.readouterr().err
    )


def test_the_lane_reads_the_line_the_supervisor_renders():
    module = REPO_ROOT / PLAYWRIGHT_DIR / "request-phase-diagnosis.js"
    cold_start = {
        "totalMs": 2424,
        "loadMs": 1747,
        "launchMs": 497,
        "pageSetupMs": 180,
    }
    rendered = subprocess.run(
        ["node", "--input-type=module"],
        input=(
            f"import {{ describeColdStart }} from {json.dumps(module.as_uri())}"
            f";console.log(describeColdStart({json.dumps(cold_start)}));"
        ),
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert finished_cold_starts_ms(f"# {rendered}") == [2424]


def test_the_documented_threshold_is_the_one_the_lane_warns_at():
    documented = re.search(
        r"`SLOW_MEDIAN_COLD_START_MS`,\s+(\d+)\s+s\b",
        (REPO_ROOT / "tasks/README.md").read_text(),
    )

    assert documented, "tasks/README.md states no threshold in seconds"
    assert int(documented[1]) * 1000 == SLOW_MEDIAN_COLD_START_MS
