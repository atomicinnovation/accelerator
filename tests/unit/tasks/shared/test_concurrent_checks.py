import os
import signal
import threading
import time

import pytest

from tasks.shared.concurrent_checks import (
    CHECKS_AT_ONCE,
    Check,
    run_every_check,
)

WAIT_SECONDS = 20


def passing() -> None:
    pass


def failing(error: BaseException):
    def check() -> None:
        raise error

    return check


class Gauge:
    """Counts the checks that run at the same moment."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.running = 0
        self.most = 0

    def check(self) -> None:
        with self._lock:
            self.running += 1
            self.most = max(self.most, self.running)
        time.sleep(0.01)
        with self._lock:
            self.running -= 1


def test_as_many_checks_as_allowed_run_at_once():
    everyone_is_here = threading.Barrier(CHECKS_AT_ONCE)

    run_every_check(
        [
            Check(str(number), lambda: everyone_is_here.wait(WAIT_SECONDS))
            for number in range(CHECKS_AT_ONCE)
        ]
    )


def test_no_more_checks_than_allowed_run_at_once():
    gauge = Gauge()

    run_every_check([Check(str(number), gauge.check) for number in range(40)])

    assert gauge.most <= CHECKS_AT_ONCE


def test_every_check_runs_after_one_has_failed():
    ran = []
    checks = [Check("first", failing(ValueError("bad")))] + [
        Check(str(number), lambda number=number: ran.append(number))
        for number in range(30)
    ]

    with pytest.raises(ValueError, match="bad"):
        run_every_check(checks)

    assert sorted(ran) == list(range(30))


def test_every_failure_is_named_in_the_order_of_the_checks(capsys):
    checks = [
        Check("a", failing(ValueError("bad a"))),
        Check("b", passing),
        Check("c", failing(OSError("bad c"))),
    ]

    with pytest.raises(ValueError, match="bad a"):
        run_every_check(checks)

    assert capsys.readouterr().out.splitlines() == [
        "running 3 checks",
        "a: ValueError: bad a",
        "c: OSError: bad c",
        "2 of 3 checks failed",
    ]


@pytest.mark.parametrize(
    "error", [SystemExit(0), KeyboardInterrupt()], ids=["exit", "interrupt"]
)
def test_a_check_that_ends_its_thread_fails_the_run(error):
    checks = [Check("a", passing), Check("b", failing(error))]

    with pytest.raises(RuntimeError, match="b ended its thread"):
        run_every_check(checks)


def test_an_interrupt_starts_no_further_check():
    started = []
    release = threading.Event()

    def interrupt() -> None:
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(0.3)
        release.set()

    def check() -> None:
        started.append(None)
        if len(started) == CHECKS_AT_ONCE:
            threading.Timer(0.3, interrupt).start()
        release.wait(WAIT_SECONDS)

    with pytest.raises(KeyboardInterrupt):
        run_every_check([Check(str(number), check) for number in range(60)])

    assert len(started) == CHECKS_AT_ONCE
