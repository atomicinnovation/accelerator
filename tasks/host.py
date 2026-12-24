import os

import psutil
from invoke import Context, task

from tasks.shared.ci_log_contract import LOGICAL_CPUS
from tasks.shared.runner_speed_probe import (
    SHIPPED_WORKLOAD,
    measure_workload,
    not_measured_line,
    probe_line,
)

_NODE_AVAILABLE_PARALLELISM = (
    "node -p \"require('node:os').availableParallelism()\""
)


def _shown(count: int | None) -> str:
    return "unknown" if count is None else str(count)


def _print_counts(counts: dict[str, int | None]) -> None:
    for label, count in counts.items():
        print(f"{label}: {_shown(count)}")


@task(name="cpu-counts")
def cpu_counts(context: Context) -> None:
    """Report the CPU counts that size the parallel test workers.

    pytest-xdist's `-n auto` takes psutil's physical count, and Playwright
    sizes its workers from Node's available parallelism.
    """
    _print_counts(
        {
            "physical cores (psutil)": psutil.cpu_count(logical=False),
            LOGICAL_CPUS: psutil.cpu_count(),
            "usable CPUs (os.process_cpu_count)": os.process_cpu_count(),
        }
    )
    node = context.run(_NODE_AVAILABLE_PARALLELISM, hide=True)
    _print_counts({"available parallelism (Node)": int(node.stdout)})


@task(name="runner-speed")
def probe_runner_speed(context: Context) -> None:
    """Report how fast this runner runs a fixed workload.

    A runner it cannot measure is reported as not measured, never as a
    failure, so the probe never fails the job it runs in.
    """
    try:
        measurement = measure_workload(SHIPPED_WORKLOAD)
    except Exception as error:  # noqa: BLE001
        print(not_measured_line(error))
        return
    print(probe_line(measurement))
