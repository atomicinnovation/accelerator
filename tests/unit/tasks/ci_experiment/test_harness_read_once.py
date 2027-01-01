from pathlib import Path

import pytest

from tasks.ci_experiment.commands import push_with
from tasks.ci_experiment.harness import PACKAGE, running_harness
from tasks.ci_experiment.push import ExperimentRequest
from tests.unit.tasks.ci_experiment.harness_read_once import harness_read_once
from tests.unit.tasks.ci_experiment.push_world import World

FIRST_PUSH = ExperimentRequest(
    slug="aa-check-cli",
    base="base",
    candidate="candidate",
    job="check-cli",
    oses=("ubuntu-latest",),
)


@pytest.fixture
def harness_reads(monkeypatch):
    read: list[str] = []
    real_read = Path.read_text

    def recording_read(path, *args, **kwargs):
        if path.parent == PACKAGE:
            read.append(path.name)
        return real_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", recording_read)
    return read


def test_a_push_in_a_later_world_reads_no_file_of_the_harness(harness_reads):
    push_with(FIRST_PUSH, World().ports())
    harness_reads.clear()

    push_with(FIRST_PUSH, World().ports())

    assert harness_reads == []


def test_the_harness_read_once_is_the_running_one():
    assert harness_read_once() == running_harness()


def test_a_change_to_the_harness_read_stays_with_its_reader():
    harness_read_once()["gate.py"] = "changed"

    assert harness_read_once() == running_harness()
