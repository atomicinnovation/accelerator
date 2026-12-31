import ast
import dataclasses
import functools
import itertools
import multiprocessing
import os
import socket
import subprocess
import sys
import time
import tracemalloc

import pytest
from invoke import Context

from tasks.host import probe_runner_speed
from tasks.shared import runner_speed_probe
from tasks.shared.ci_log_contract import (
    PINNED_CHECKSUM,
    RUNNER_SPEED_COMMAND,
    RUNNER_SPEED_LINE,
    RUNNER_SPEED_PART,
    RUNNER_SPEED_TASK,
    ProbePart,
)
from tasks.shared.paths import REPO_ROOT
from tasks.shared.runner_speed_probe import (
    REPEATS,
    SHIPPED_WORKLOAD,
    WARM_UP_REPEATS,
    MemorySweep,
    PartProfile,
    ProbeUnits,
    Sha256Chain,
    Spread,
    WorkerPool,
    measure_part,
    measure_workload,
    workload_checksum,
)
from tests.unit.tasks.mise_task_graph import task_graph

REDUCED_UNITS = ProbeUnits(
    all_core=Sha256Chain(rounds=1_000),
    single_core=Sha256Chain(rounds=1_000),
    memory=MemorySweep(passes=2, buffer_mebibytes=1),
)


class _Ready:
    def __init__(self, digests):
        self._digests = digests

    def get(self, timeout):
        return self._digests


class _NeverReady:
    def get(self, timeout):
        time.sleep(timeout)
        raise multiprocessing.TimeoutError


class _ReadyAfter:
    def __init__(self, seconds, digests):
        self._seconds = seconds
        self._digests = digests

    def get(self, timeout):
        if timeout < self._seconds:
            time.sleep(timeout)
            raise multiprocessing.TimeoutError
        time.sleep(self._seconds)
        return self._digests


class _InProcessPool:
    def __init__(self, repeat=None):
        self._repeat = repeat or (lambda unit: _Ready([unit()] * 2))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def run(self, profile):
        return self._repeat(profile.unit)


class _RecordingPool(_InProcessPool):
    def __init__(self):
        super().__init__()
        self.runs = set()

    def run(self, profile):
        self.runs.add(profile)
        return super().run(profile)


def _report(mocker, capsys, **measuring):
    mocker.patch(
        "tasks.host.measure_workload",
        functools.partial(
            measure_workload,
            units=measuring.pop("units", REDUCED_UNITS),
            **measuring,
        ),
    )

    probe_runner_speed(mocker.MagicMock(spec=Context))

    return capsys.readouterr().out


def _not_measured(report):
    assert RUNNER_SPEED_LINE.search(report) is None, report
    assert report.startswith("runner speed: not measured ("), report
    return report


def test_a_part_takes_the_median_repeat_as_its_figure():
    repeats = iter([3.0, 1.0, 2.0])

    measurement = measure_part(
        ProbePart.ALL_CORE,
        timed_repeat=lambda: next(repeats),
        repeats=3,
        warm_up=0,
    )

    assert (measurement.figure, measurement.lowest, measurement.highest) == (
        2.0,
        1.0,
        3.0,
    )


def test_the_warm_up_repeat_is_timed_and_discarded():
    repeats = itertools.chain([99.0], itertools.cycle([1.0, 2.0, 3.0]))
    calls = 0

    def timed_repeat():
        nonlocal calls
        calls += 1
        return next(repeats)

    measurement = measure_part(ProbePart.ALL_CORE, timed_repeat=timed_repeat)

    assert 99.0 not in {
        measurement.figure,
        measurement.lowest,
        measurement.highest,
    }
    assert calls == WARM_UP_REPEATS + REPEATS


def test_the_probe_prints_one_contract_line_from_its_spawned_workers(
    mocker, capsys
):
    report = _report(mocker, capsys)

    line = RUNNER_SPEED_LINE.fullmatch(report.strip())
    assert line is not None, report
    parts = list(RUNNER_SPEED_PART.finditer(line["parts"]))
    assert [part["part"] for part in parts] == list(SHIPPED_WORKLOAD)
    for part in parts:
        lowest, figure, highest = (
            float(part[name]) for name in ("lowest", "figure", "highest")
        )
        assert lowest <= figure <= highest
    assert line["checksum"] == workload_checksum(
        SHIPPED_WORKLOAD, units=REDUCED_UNITS
    )
    assert multiprocessing.active_children() == []


def test_each_part_runs_its_own_unit_on_every_cpu_or_on_one():
    assert [REDUCED_UNITS.profile_of(part) for part in ProbePart] == [
        PartProfile(REDUCED_UNITS.all_core, Spread.EVERY_CPU),
        PartProfile(REDUCED_UNITS.single_core, Spread.ONE_CPU),
        PartProfile(REDUCED_UNITS.memory, Spread.ONE_CPU),
    ]


def test_a_part_the_probe_does_not_know_has_no_profile():
    with pytest.raises(AssertionError):
        REDUCED_UNITS.profile_of("network")


@pytest.mark.parametrize("part", list(ProbePart))
def test_the_task_runs_each_part_as_its_profile_says(part):
    pool = _RecordingPool()

    measure_workload((part,), units=REDUCED_UNITS, pool_factory=lambda: pool)

    assert pool.runs == {REDUCED_UNITS.profile_of(part)}


@pytest.mark.parametrize(
    ("spread", "runs"), [(Spread.EVERY_CPU, 2), (Spread.ONE_CPU, 1)]
)
def test_the_pool_runs_a_unit_once_a_cpu_or_once(mocker, spread, runs):
    mocker.patch(
        "tasks.shared.runner_speed_probe.psutil.cpu_count", return_value=2
    )
    unit = Sha256Chain(rounds=1)

    with WorkerPool() as pool:
        digests = pool.run(PartProfile(unit, spread)).get(timeout=30)

    assert digests == [unit()] * runs


@dataclasses.dataclass(frozen=True)
class _WorkerProcess:
    def __call__(self):
        time.sleep(0.2)
        return os.getpid()


def test_the_pool_runs_every_one_cpu_unit_in_the_same_worker(mocker):
    mocker.patch(
        "tasks.shared.runner_speed_probe.psutil.cpu_count", return_value=2
    )
    profile = PartProfile(_WorkerProcess(), Spread.ONE_CPU)

    with WorkerPool() as pool:
        pending = [pool.run(profile) for _ in range(4)]
        workers = {pid for run in pending for pid in run.get(timeout=30)}

    assert len(workers) == 1


def test_a_memory_sweep_always_gives_the_same_digest():
    sweep = MemorySweep(passes=3, buffer_mebibytes=1)

    assert sweep() == sweep() == sweep()


def test_a_sweep_gives_the_digest_of_a_fresh_worker_after_other_sweeps(
    mocker,
):
    mocker.patch(
        "tasks.shared.runner_speed_probe.psutil.cpu_count", return_value=1
    )
    sweep = MemorySweep(passes=3, buffer_mebibytes=1)
    MemorySweep(passes=2, buffer_mebibytes=1)()
    MemorySweep(passes=5, buffer_mebibytes=1)()

    with WorkerPool() as pool:
        fresh = pool.run(PartProfile(sweep, Spread.ONE_CPU)).get(timeout=30)

    assert [sweep()] == fresh


def test_a_repeated_memory_sweep_allocates_no_buffer():
    sweep = MemorySweep(passes=2, buffer_mebibytes=1)
    sweep()

    tracemalloc.start()
    try:
        sweep()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 2**20 // 16


@pytest.mark.parametrize(
    "another_sweep",
    [
        MemorySweep(passes=3, buffer_mebibytes=1),
        MemorySweep(passes=2, buffer_mebibytes=2),
    ],
)
def test_a_memory_sweep_digest_differs_with_its_size(another_sweep):
    assert MemorySweep(passes=2, buffer_mebibytes=1)() != another_sweep()


@dataclasses.dataclass(eq=False)
class _CountedUnit:
    digest: bytes
    calls: int = 0

    def __call__(self):
        self.calls += 1
        return self.digest


def test_the_task_computes_each_distinct_unit_once_to_check_the_workers():
    compute = _CountedUnit(b"compute digest")
    memory = _CountedUnit(b"memory digest")

    measure_workload(
        tuple(ProbePart),
        units=ProbeUnits(all_core=compute, single_core=compute, memory=memory),
        pool_factory=lambda: _InProcessPool(lambda unit: _Ready([unit.digest])),
    )

    assert (compute.calls, memory.calls) == (1, 1)


def test_workers_spawned_by_the_task_runner_can_load_the_workload(tmp_path):
    loaded_as_invoke_loads_it = f"""
from invoke import FilesystemLoader
FilesystemLoader(start={str(REPO_ROOT)!r}).load()
from tasks.shared.runner_speed_probe import (
    SHIPPED_WORKLOAD, MemorySweep, ProbeUnits, Sha256Chain, measure_workload,
    probe_line,
)
measurement = measure_workload(
    SHIPPED_WORKLOAD, units={REDUCED_UNITS!r}, deadline=60
)
print(probe_line(measurement))
"""
    environment = {
        name: value
        for name, value in os.environ.items()
        if name != "PYTHONPATH"
    }

    probe = subprocess.run(
        [sys.executable, "-c", loaded_as_invoke_loads_it],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert RUNNER_SPEED_LINE.fullmatch(probe.stdout.strip()), probe.stderr


def test_the_shipped_workload_runs_every_probe_part_in_order():
    assert tuple(ProbePart) == SHIPPED_WORKLOAD


def test_the_checksum_tells_apart_parts_that_run_the_same_unit():
    assert REDUCED_UNITS.all_core == REDUCED_UNITS.single_core
    assert workload_checksum(
        (ProbePart.ALL_CORE, ProbePart.SINGLE_CORE), units=REDUCED_UNITS
    ) != workload_checksum(
        (ProbePart.SINGLE_CORE, ProbePart.ALL_CORE), units=REDUCED_UNITS
    )


def test_the_shipped_workload_has_the_pinned_checksum():
    assert workload_checksum(SHIPPED_WORKLOAD) == PINNED_CHECKSUM


def test_the_probe_reads_nothing_from_the_repository_or_the_network(
    mocker, capsys, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    mocker.patch.object(
        socket, "socket", side_effect=OSError("the network is off")
    )

    report = _report(mocker, capsys, pool_factory=_InProcessPool)

    line = RUNNER_SPEED_LINE.fullmatch(report.strip())
    assert line is not None, report
    assert line["checksum"] == workload_checksum(
        SHIPPED_WORKLOAD, units=REDUCED_UNITS
    )


def test_a_repeat_that_fails_is_reported_as_not_measured(mocker, capsys):
    def failing_repeat(unit):
        raise OSError("cannot start a worker")

    report = _report(
        mocker,
        capsys,
        pool_factory=lambda: _InProcessPool(failing_repeat),
    )

    assert "cannot start a worker" in _not_measured(report)


def test_a_worker_digest_that_disagrees_is_reported_as_not_measured(
    mocker, capsys
):
    def disagreeing_repeat(unit):
        return _Ready([unit(), b"another digest"])

    report = _report(
        mocker,
        capsys,
        pool_factory=lambda: _InProcessPool(disagreeing_repeat),
    )

    assert "digest" in _not_measured(report)


def _failing_only_the_memory_part(failure, *, others_take=0.0):
    def repeat(unit):
        if unit == REDUCED_UNITS.memory:
            return failure(unit)
        return _ReadyAfter(others_take, [unit()])

    return repeat


def test_a_memory_digest_that_disagrees_is_reported_as_not_measured(
    mocker, capsys
):
    repeat = _failing_only_the_memory_part(
        lambda unit: _Ready([b"another digest"])
    )

    report = _report(
        mocker, capsys, pool_factory=lambda: _InProcessPool(repeat)
    )

    assert "digest" in _not_measured(report)


def test_a_memory_part_that_never_returns_times_the_probe_out(mocker, capsys):
    repeat = _failing_only_the_memory_part(
        lambda unit: _NeverReady(), others_take=0.05
    )

    started = time.monotonic()
    report = _report(
        mocker,
        capsys,
        pool_factory=lambda: _InProcessPool(repeat),
        deadline=1.0,
    )

    assert "timed out after 1 s" in _not_measured(report)
    assert time.monotonic() - started < 1.5


def test_a_worker_that_never_returns_times_the_probe_out(mocker, capsys):
    report = _report(
        mocker,
        capsys,
        pool_factory=lambda: _InProcessPool(lambda unit: _NeverReady()),
        deadline=0.1,
    )

    assert "timed out after 0.1 s" in _not_measured(report)


def test_the_deadline_bounds_the_whole_measurement_not_each_repeat(
    mocker, capsys
):
    def slow_repeat(unit):
        return _ReadyAfter(0.4, [unit()])

    started = time.monotonic()
    report = _report(
        mocker,
        capsys,
        pool_factory=lambda: _InProcessPool(slow_repeat),
        deadline=1.0,
    )

    assert "timed out after 1 s" in _not_measured(report)
    assert time.monotonic() - started < 2.0


def test_an_unknown_cpu_count_is_reported_as_not_measured(mocker, capsys):
    mocker.patch(
        "tasks.shared.runner_speed_probe.psutil.cpu_count", return_value=None
    )

    report = _report(mocker, capsys)

    assert "CPU count" in _not_measured(report)


def test_a_timed_out_probe_leaves_no_worker_running(mocker, capsys):
    started = time.monotonic()

    report = _report(
        mocker,
        capsys,
        units=ProbeUnits(all_core=Sha256Chain(rounds=10**12)),
        pool_factory=WorkerPool,
        deadline=0.1,
    )

    assert "timed out" in _not_measured(report)
    assert time.monotonic() - started < 5.0
    assert multiprocessing.active_children() == []


def test_the_probe_needs_only_what_mise_installs():
    assert "deps:install:python" not in task_graph().closure(RUNNER_SPEED_TASK)


def _top_level_imports(path):
    tree = ast.parse(path.read_text())
    return {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }


def test_the_workload_imports_only_the_stdlib_psutil_and_the_contract():
    imports = _top_level_imports(
        REPO_ROOT / "tasks/shared/runner_speed_probe.py"
    )

    beyond_the_stdlib = {
        module
        for module in imports
        if module.partition(".")[0] not in sys.stdlib_module_names
    }
    assert beyond_the_stdlib == {"psutil", "tasks.shared.ci_log_contract"}


def test_the_task_imports_names_from_the_workload_never_the_module():
    tree = ast.parse((REPO_ROOT / "tasks/host.py").read_text())

    assert not any(
        isinstance(node, ast.ImportFrom)
        and node.module == "tasks.shared"
        and any(alias.name == "runner_speed_probe" for alias in node.names)
        for node in ast.walk(tree)
    )
    assert runner_speed_probe.__name__ in {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }


def test_the_probe_command_runs_the_probe_task():
    assert f"mise run {RUNNER_SPEED_TASK}" == RUNNER_SPEED_COMMAND


@pytest.mark.parametrize(
    "part", ["all-core", "single-core", "memory", "network"]
)
def test_the_contract_line_accepts_only_probe_parts(part):
    line = (
        f"runner speed: {part} 1.2345 s (lowest 1.2001 s, highest 1.3002 s);"
        " checksum 9f86d081884c7d65"
    )

    assert (RUNNER_SPEED_LINE.fullmatch(line) is not None) == (
        part in set(ProbePart)
    )
