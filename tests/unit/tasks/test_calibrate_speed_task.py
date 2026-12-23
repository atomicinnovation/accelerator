import ast
import dataclasses
from datetime import timedelta
from pathlib import Path
from typing import Self

import pytest
from invoke import Context, Exit

import tasks.measure as measure_module
from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.calibration_runs import CalibrationPorts
from tasks.ci_experiment.history import ExperimentRecord
from tasks.measure import calibrate_speed as calibrate_speed_task
from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing import wiring as ci_timing_wiring
from tasks.shared.ci_timing.calibration_file import load_calibration_file
from tasks.shared.ci_timing.comparison import Stratum
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.record import (
    JobConclusion,
    OperatingSystem,
    ProbeDidNotMeasure,
)
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.ci_experiment.push_world import (
    NOW,
    World,
    generated_workflow,
)
from tests.unit.tasks.shared.ci_timing.calibration_doubles import (
    SLUG,
    part_figure,
    repetition_job,
    speed_of,
    unprobed_job,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    RecordedTransport,
    run_record,
)

GOLDEN = (
    REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/calibration-report-golden"
)
UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)
SAME_COMMIT = ExperimentRecord(base="base", baseline="base", candidate="base")
BASELINE_RUN = 1001
CANDIDATE_RUN = 1002


class Calibration:
    """An A/A experiment of one attempt per arm, and its runs' records."""

    def __init__(self, tmp_path: Path, monkeypatch, repetitions: int) -> None:
        self.world = World(tmp_path)
        self.records: dict[int, object] = {}
        self.read: list[dict] = []
        self.path = tmp_path / "runner_speed_calibration.toml"
        for arm in Arm:
            branch = ExperimentBranch(SLUG, arm, 1)
            commit = self.world.seed(
                branch,
                generated_workflow(branch, 1, repetitions),
                pushed_at=NOW - timedelta(minutes=1),
                record=SAME_COMMIT,
            )
            self.world.github.start_run(branch.name, commit, status="completed")
        ports = self.world.ports()
        monkeypatch.setattr(
            measure_module,
            "live_calibration_ports",
            lambda: CalibrationPorts(
                attempt_branches=self.world.repository,
                run_tracker=ports.run_tracker,
                now=ports.now,
            ),
        )
        monkeypatch.setattr(
            measure_module,
            "local_attempt_history",
            lambda: self.world.repository,
        )
        monkeypatch.setattr(measure_module, "record_for", self._record_for)
        monkeypatch.setattr(
            measure_module, "RUNNER_SPEED_CALIBRATION_FILE", self.path
        )
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", RecordedTransport
        )

    def _record_for(
        self, repository, reference, transport, source, *, offline, signatures
    ):
        self.read.append(
            {
                "repository": repository,
                "reference": str(reference),
                "source": source,
                "offline": offline,
                "signatures": signatures.source.path,
            }
        )
        return self.records[reference.run_id]

    def holding(self, jobs) -> Self:
        """The jobs, each in its arm's run."""
        for run_id, arm in (
            (BASELINE_RUN, "baseline"),
            (CANDIDATE_RUN, "candidate"),
        ):
            self.records[run_id] = run_record(
                run_id, *(job for job in jobs if f" / {arm} / " in job.name)
            )
        return self

    def calibrate(self, **arguments) -> None:
        calibrate_speed_task(
            Context(),
            **{"experiment": SLUG, "os": "ubuntu", **arguments},
        )


def _paired(figures, **keywords):
    """A baseline and a candidate repetition per (release guard, all-core)."""
    return [
        repetition_job(
            number,
            arm,
            release_guard=release_guard,
            all_core=figure,
            spread=0.1,
            **keywords,
        )
        for number, (release_guard, figure) in enumerate(figures, start=1)
        for arm in ("baseline", "candidate")
    ]


def _holds():
    return _paired([(800.0, 1.0), (1000.0, 1.5)] * 5)


def _three_parts(number, arm, release_guard, all_core, single_core, memory):
    return repetition_job(
        number,
        arm,
        release_guard=release_guard,
        speed=speed_of(
            part_figure(ProbePart.ALL_CORE, all_core, 0.1),
            part_figure(ProbePart.SINGLE_CORE, single_core, 0.1),
            part_figure(ProbePart.MEMORY, memory, 0.1),
        ),
    )


def _fails():
    fast = (800.0, 1.0, 1.0, 2.0)
    fast_edge = (800.0, 1.1, 1.0, 2.0)
    slow = (1000.0, 1.05, 1.15, 1.0)
    draw = (fast, slow, fast_edge, fast, slow, fast, slow, fast, slow, fast)
    return [
        _three_parts(number, arm, *figures)
        for number, figures in enumerate(draw, start=1)
        for arm in ("baseline", "candidate")
    ]


def _too_few_warm_yet():
    return [
        unprobed_job(1, "baseline", release_guard=None),
        repetition_job(
            1,
            "candidate",
            release_guard=None,
            speed=ProbeDidNotMeasure(why="timed out after 60 s"),
        ),
        *(
            repetition_job(number, arm, warm=number <= 8)
            for number in range(2, 16)
            for arm in ("baseline", "candidate")
        ),
    ]


def _too_cold():
    return [
        repetition_job(1, "baseline", conclusion=JobConclusion.SKIPPED),
        repetition_job(2, "baseline", conclusion=JobConclusion.CANCELLED),
        *(
            repetition_job(number, arm, warm=number <= 10)
            for number in range(1, 23)
            for arm in ("baseline", "candidate")
            if number > 2 or arm == "candidate"
        ),
    ]


SCENARIOS = {
    "holds": (10, _holds),
    "one-group-observed": (10, lambda: _paired([(900.0, 1.0)] * 10)),
    "fails": (10, _fails),
    "too-few-warm-yet": (15, _too_few_warm_yet),
    "too-cold": (22, _too_cold),
}


@pytest.fixture
def calibration(tmp_path, monkeypatch):
    def made(scenario: str) -> Calibration:
        repetitions, jobs = SCENARIOS[scenario]
        return Calibration(tmp_path, monkeypatch, repetitions).holding(jobs())

    return made


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_the_report_of_each_result_is_unchanged(calibration, capsys, scenario):
    made = calibration(scenario)

    made.calibrate()

    out = capsys.readouterr().out.replace(str(made.path), "<calibration file>")
    assert out == (GOLDEN / f"{scenario}.txt").read_text()


def test_every_settled_run_of_the_slug_is_read_and_listed(calibration, capsys):
    made = calibration("holds")

    made.calibrate()

    assert [each["reference"] for each in made.read] == ["1001", "1002"]
    out = capsys.readouterr().out
    assert "  1001 baseline\n  1002 candidate\n" in out


def test_the_records_are_read_from_the_copies_as_compare_ci_reads_them(
    calibration, tmp_path
):
    made = calibration("holds")
    signatures = tmp_path / "signatures.toml"
    signatures.write_text('[[signature]]\nname = "any"\nstep = "Build"\n')

    made.calibrate(
        copies=str(tmp_path / "kept"),
        signatures=str(signatures),
        repository="o/r",
    )

    [first, _] = made.read
    assert first["repository"] == "o/r"
    assert first["offline"] is False
    assert first["source"] == CopySource(tmp_path / "kept", writable=False)
    assert first["signatures"] == str(signatures)


def test_without_write_nothing_is_written(calibration, capsys):
    made = calibration("holds")

    made.calibrate()

    assert not made.path.exists()
    last = capsys.readouterr().out.splitlines()[-1]
    assert last.startswith("--write would write the ubuntu entry")


def test_with_write_holds_writes_the_entry(calibration, capsys):
    made = calibration("holds")

    made.calibrate(write=True)

    entry = load_calibration_file(made.path).entry_for(UBUNTU)
    assert entry is not None
    assert entry.class_names == ("fast", "slow")
    assert entry.runs == ("1001/1", "1002/1")
    last = capsys.readouterr().out.splitlines()[-1]
    assert last == (
        f"wrote the ubuntu entry to {made.path}; commit it with its "
        f"ledger entry"
    )


@pytest.mark.parametrize(
    ("scenario", "result"),
    [
        ("fails", "fails"),
        ("too-cold", "too cold"),
        ("too-few-warm-yet", "too few warm yet"),
    ],
)
def test_with_write_a_result_without_an_entry_writes_nothing(
    calibration, capsys, scenario, result
):
    made = calibration(scenario)

    made.calibrate(write=True)

    assert not made.path.exists()
    last = capsys.readouterr().out.splitlines()[-1]
    assert last == f"--write: nothing written, because the result is {result}"


def _one_macos_group():
    return _paired([(900.0, 1.0)] * 10, os=OperatingSystem.MACOS, cpus=3)


def test_on_macos_one_group_observed_would_write_nothing_saying_why(
    calibration, capsys
):
    made = calibration("one-group-observed").holding(_one_macos_group())

    made.calibrate(os="macos", cpus="3")

    last = capsys.readouterr().out.splitlines()[-1]
    assert last == (
        "--write would write nothing, because one group observed is not "
        "recorded for a macos stratum"
    )


def test_with_write_on_macos_one_group_observed_says_why_nothing_was_written(
    calibration, capsys
):
    made = calibration("one-group-observed").holding(_one_macos_group())

    made.calibrate(os="macos", cpus="3", write=True)

    assert not made.path.exists()
    last = capsys.readouterr().out.splitlines()[-1]
    assert last == (
        "--write: nothing written, because one group observed is not "
        "recorded for a macos stratum"
    )


def test_with_write_over_an_entry_names_what_it_replaced(calibration, capsys):
    made = calibration("holds")
    made.calibrate(write=True)
    made.holding(_paired([(900.0, 1.0)] * 10))
    capsys.readouterr()

    made.calibrate(write=True)

    last = capsys.readouterr().out.splitlines()[-1]
    assert last.endswith(
        "; replaces holds (fast, slow) with one group observed (one group)"
    )


def test_a_run_named_narrows_the_runs_read(calibration):
    made = calibration("holds")

    made.calibrate(run=["1002/1"])

    assert [each["reference"] for each in made.read] == ["1002/1"]


def test_a_run_that_is_not_the_slugs_exits_one(calibration, capsys):
    made = calibration("holds")

    with pytest.raises(Exit, match="4242") as refusal:
        made.calibrate(run=["4242"])

    assert refusal.value.code == 1
    assert capsys.readouterr().err == "API requests: 0\n"


def test_arms_of_different_commits_exit_one(tmp_path, monkeypatch):
    made = Calibration(tmp_path, monkeypatch, 1)
    remote = made.world.repository.remote
    for name, attempt in remote.items():
        remote[name] = dataclasses.replace(
            attempt, record=ExperimentRecord("base", "base", "candidate")
        )

    with pytest.raises(Exit, match="A/A") as refusal:
        made.calibrate()

    assert refusal.value.code == 1


def test_offline_the_runs_must_be_named(calibration):
    made = calibration("holds")

    with pytest.raises(Exit, match="--run") as refusal:
        made.calibrate(offline=True)

    assert refusal.value.code == 1


def test_offline_the_runs_named_are_read_from_saved_copies(calibration, capsys):
    made = calibration("holds")

    made.calibrate(offline=True, run=["1001/1", "1002/1"])

    assert [each["offline"] for each in made.read] == [True, True]
    assert made.world.request_count() == 0
    assert "  1001/1\n  1002/1\n" in capsys.readouterr().out


def test_offline_no_networked_port_is_built(calibration, monkeypatch):
    made = calibration("holds")

    def networked_ports():
        raise AssertionError("offline built the networked ports")

    monkeypatch.setattr(
        measure_module, "live_calibration_ports", networked_ports
    )

    made.calibrate(offline=True, run=["1001/1", "1002/1"])


def test_offline_too_few_warm_yet_prints_no_push_command(calibration, capsys):
    made = calibration("too-few-warm-yet")

    made.calibrate(offline=True, run=["1001/1", "1002/1"])

    out = capsys.readouterr().out
    assert "ci-experiment:push" not in out
    assert "calibrate online for the push command" in out


@pytest.mark.parametrize(
    ("arguments", "named"),
    [
        ({"experiment": None}, "--experiment"),
        ({"os": None}, "--os"),
        ({"os": "macos"}, "--cpus"),
        ({"run": ["x"]}, "'x'"),
    ],
)
def test_a_refusal_exits_one_reporting_its_requests(
    calibration, capsys, arguments, named
):
    made = calibration("holds")

    with pytest.raises(Exit, match=named) as refusal:
        made.calibrate(**arguments)

    assert refusal.value.code == 1
    assert capsys.readouterr().err.startswith("API requests: ")


def test_mixed_runner_labels_exit_one(calibration):
    made = calibration("holds")
    made.holding(
        [*_holds(), repetition_job(11, "baseline", labels=("ubuntu-24.04",))]
    )

    with pytest.raises(Exit, match="runner labels") as refusal:
        made.calibrate()

    assert refusal.value.code == 1


def test_a_stratum_the_experiment_never_ran_exits_one(calibration):
    with pytest.raises(Exit, match="no repetition of the macos-intel") as (
        refusal
    ):
        calibration("holds").calibrate(os="macos-intel")

    assert refusal.value.code == 1


def test_each_argument_has_help():
    assert set(calibrate_speed_task.help) == {
        "experiment",
        "run",
        "os",
        "cpus",
        "write",
        "offline",
        "copies",
        "signatures",
        "repository",
    }


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    return {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    } | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }


def test_measure_reaches_the_harness_only_through_its_calibration_runs():
    harness = {
        module
        for module in _imported_modules(REPO_ROOT / "tasks/measure.py")
        if module.startswith("tasks.ci_experiment")
    }

    assert harness == {
        "tasks.ci_experiment.calibration_runs",
        "tasks.ci_experiment.refusals",
    }


def test_the_calibration_domain_imports_nothing_from_the_harness():
    imported = _imported_modules(
        REPO_ROOT / "tasks/shared/ci_timing/speed_calibration.py"
    )

    assert not {
        module
        for module in imported
        if module.startswith("tasks.ci_experiment")
    }
