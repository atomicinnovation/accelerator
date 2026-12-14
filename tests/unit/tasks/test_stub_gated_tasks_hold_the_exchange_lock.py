import contextlib
import fcntl
import os
from pathlib import Path

import pytest
from invoke import Context, Exit, Result, UnexpectedExit

from tasks import pup
from tasks.lint import cli as lint_cli
from tasks.lint import server as lint_server
from tasks.shared.frontend_dist import FrontendDist
from tasks.test import integration as test_integration

_STUB_GATED_TASKS = {
    "lint:server:check": ("lint.server.check", lint_server.check),
    "lint:server:fix": ("lint.server.fix", lint_server.fix),
    "lint:cli:check": ("lint.cli.check", lint_cli.check),
    "lint:cli:fix": ("lint.cli.fix", lint_cli.fix),
    "pup:check": ("pup.check", pup.check),
    "test:integration:pup": ("test.integration.pup", test_integration.pup),
    "test:integration:tracker-contract": (
        "test.integration.tracker-contract",
        test_integration.tracker_contract,
    ),
}


def _exclusive_granted(lock: Path) -> bool:
    lock.parent.mkdir(parents=True, exist_ok=True)
    contender = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    else:
        return True
    finally:
        os.close(contender)


def _succeeding(result: Result) -> Result:
    return result


def _exiting_non_zero(result: Result) -> Result:
    return Result(exited=1)


def _raising_unexpected_exit(result: Result) -> Result:
    raise UnexpectedExit(Result(exited=1))


def test_every_task_gated_on_the_dist_stub_is_one_that_holds_the_lock(mise):
    stub_gated = {
        name
        for name, task in mise["tasks"].items()
        if "build:frontend:stub" in task.get("depends", [])
    }

    assert set(_STUB_GATED_TASKS) == stub_gated
    for mise_task, (invoke_name, _) in _STUB_GATED_TASKS.items():
        assert mise["tasks"][mise_task]["run"].split()[:2] == [
            "invoke",
            invoke_name,
        ]


@pytest.mark.parametrize(
    "command_outcome",
    [_succeeding, _exiting_non_zero, _raising_unexpected_exit],
    ids=["succeeding", "exiting-non-zero", "raising-unexpected-exit"],
)
@pytest.mark.parametrize("mise_task", sorted(_STUB_GATED_TASKS))
def test_a_stub_gated_task_holds_the_exchange_lock_while_its_command_runs(
    mise_task,
    command_outcome,
    frontend_dist_in_tmp: FrontendDist,
    mocker,
    monkeypatch,
):
    monkeypatch.delenv("ACCELERATOR_PUP_MODE", raising=False)
    _, invoke_task = _STUB_GATED_TASKS[mise_task]
    exchange_lock = frontend_dist_in_tmp.exchange_lock
    exclusive_granted_during_command = []

    def run(command: str, **_) -> Result:
        exclusive_granted_during_command.append(
            _exclusive_granted(exchange_lock)
        )
        return command_outcome(Result(exited=0))

    context = mocker.MagicMock(spec=Context)
    context.run.side_effect = run

    with contextlib.suppress(Exit, UnexpectedExit):
        invoke_task(context)

    assert exclusive_granted_during_command == [False]
    assert _exclusive_granted(exchange_lock)
