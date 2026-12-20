from pathlib import Path

import pytest
from invoke import Exit

from tasks.ci_experiment.branches import SLUG_PATTERN
from tasks.ci_experiment.commands import generate_with
from tasks.ci_experiment.workflow import Workflow

REPO_ROOT = Path(__file__).resolve().parents[4]
MAIN = Workflow.load((REPO_ROOT / ".github/workflows/main.yml").read_text())


def _generate(**options) -> str:
    chosen = {
        "slug": "probe",
        "arm": "baseline",
        "attempt": 1,
        "job": "test-unit",
        "oses": ["ubuntu-latest"],
        "first_repetition": 1,
        "last_repetition": 5,
        "max_parallel": None,
        "timeout_minutes": 60,
    } | options
    return generate_with(MAIN, **chosen)


def _strategy(text: str, job: str) -> dict:
    return Workflow.load(text).document["jobs"][job]["strategy"]


def test_generating_prints_the_workflow_for_every_os_given():
    text = _generate(oses=["ubuntu-latest", "macos-latest"])

    assert _strategy(text, "test-unit")["matrix"]["os"] == [
        "ubuntu-latest",
        "macos-latest",
    ]
    assert Workflow.load(text).document["run-name"] == (
        "probe / baseline / attempt 1"
    )


def test_generating_writes_the_repetition_range_given():
    text = _generate(first_repetition=6, last_repetition=7)

    assert _strategy(text, "test-unit")["matrix"]["rep"] == [6, 7]


@pytest.mark.parametrize(
    ("oses", "max_parallel"),
    [(["ubuntu-latest"], 2), (["ubuntu-latest", "macos-latest"], 1)],
)
def test_without_a_max_parallel_the_default_for_the_oses_applies(
    oses, max_parallel
):
    text = _generate(oses=oses)

    assert _strategy(text, "test-unit")["max-parallel"] == max_parallel


def test_a_max_parallel_given_is_used():
    text = _generate(max_parallel=4)

    assert _strategy(text, "test-unit")["max-parallel"] == 4


@pytest.mark.parametrize(
    ("options", "named"),
    [
        ({"job": "release", "oses": ["macos-latest"]}, ["release", "publish"]),
        ({"slug": "Probe"}, [SLUG_PATTERN]),
        ({"arm": "control"}, ["control"]),
        ({"attempt": 0}, ["attempt 0"]),
        ({"first_repetition": 0}, ["0"]),
        ({"oses": ["windows-latest"]}, ["windows-latest"]),
        ({"oses": []}, ["--os"]),
    ],
)
def test_a_refused_generation_exits_1_naming_the_cause(options, named):
    with pytest.raises(Exit) as refused:
        _generate(**options)

    assert refused.value.code == 1
    assert all(name in str(refused.value.message) for name in named)
