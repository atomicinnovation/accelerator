"""Time the compiles of the two Rust unit lanes, in pairs on one runner."""

import multiprocessing
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

LINES = {"CARGO_PROFILE_DEV_DEBUG": "line-tables-only"}
CLI = [
    sys.executable,
    "-c",
    "from invoke import Context; from tasks.test import cli; c = Context();"
    " cli._build_the_tests(c, cli._instrumented_environment(c))",
]
VISUALISER = ["invoke", "test.unit.visualiser"]
ROUNDS = [
    ("full", "together"),
    ("lines", "together"),
    ("full", "in turn"),
    ("lines", "together"),
    ("full", "together"),
]


def spin():
    while True:
        pass


def touch_our_crates():
    for source in Path("cli").rglob("*.rs"):
        if "target" not in source.parts:
            source.touch()


def cpu_seconds():
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime


def main():
    for number, (debug, order) in enumerate(ROUNDS, 1):
        touch_our_crates()
        environment = {**os.environ, **(LINES if debug == "lines" else {})}
        beside = multiprocessing.Process(target=spin, daemon=True)
        beside.start()
        cpu, start = cpu_seconds(), time.monotonic()
        visualiser = subprocess.Popen(VISUALISER, env=environment)
        if order == "in turn":
            visualiser.wait()
        cli_start = time.monotonic()
        cli = subprocess.Popen(CLI, env=environment)
        running = {"visualiser": visualiser, "cli": cli}
        ended = {}
        while running:
            for name, process in list(running.items()):
                if process.poll() is not None:
                    ended[name] = time.monotonic() - start
                    if process.returncode:
                        sys.exit(f"{name} failed")
                    del running[name]
            time.sleep(0.1)
        print(
            f"PROBE round={number} debug={debug} order={order!r}"
            f" visualiser_end={ended['visualiser']:.1f}"
            f" cli_end={ended['cli']:.1f}"
            f" cli_start={cli_start - start:.1f}"
            f" cpu={cpu_seconds() - cpu:.1f}",
            flush=True,
        )
        beside.terminate()
        beside.join()
        subprocess.run(["df", "-h", "."], check=True)


if __name__ == "__main__":
    main()
