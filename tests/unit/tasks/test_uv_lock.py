from unittest.mock import MagicMock

import pytest
from invoke import Context, Exit

from tasks.lint import uv_lock
from tasks.shared.sources import repo_root


def _context_exiting(code: int) -> MagicMock:
    context = MagicMock(spec=Context)
    context.run.return_value = MagicMock(exited=code)
    return context


def test_a_lock_that_no_longer_matches_the_manifest_fails_the_check():
    with pytest.raises(Exit) as raised:
        uv_lock.check(_context_exiting(1))
    assert raised.value.code == 1
    assert "run `uv lock`" in raised.value.message


def test_a_check_that_fails_for_another_reason_is_not_called_drift():
    with pytest.raises(Exit) as raised:
        uv_lock.check(_context_exiting(2))
    assert "`uv lock --check` failed" in raised.value.message


def test_a_matching_lock_passes_the_check():
    uv_lock.check(_context_exiting(0))


def test_the_check_asks_uv_whether_the_lock_would_change():
    context = _context_exiting(0)
    uv_lock.check(context)
    assert context.run.call_args.args[0] == "uv lock --check"
    context.cd.assert_called_once_with(str(repo_root()))


def test_the_check_runs_with_frozen_mode_off():
    context = _context_exiting(0)
    uv_lock.check(context)
    assert context.run.call_args.kwargs["env"] == {"UV_FROZEN": "false"}
