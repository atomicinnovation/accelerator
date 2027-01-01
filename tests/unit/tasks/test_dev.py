"""Tests for the thin ``@task`` adapters in ``tasks/dev.py``.

The helper/orchestration logic is covered under ``tests/unit/tasks/shared/`` and
``tests/unit/tasks/shared/dev/``; this file covers only the adapter mapping
(printed blocks, exit codes) and the mise-task config shape.
"""

from pathlib import Path

import pytest
from invoke import Context as _Context

from tasks.shared.dev.health import Health
from tasks.shared.dev.lifecycle import StopResult, UpResult
from tasks.shared.dev.ownership import OrphanedGroup

LEFT_RUNNING = (OrphanedGroup(9002, ours=(), strangers=(9004,), unreadable=()),)


def _names_the_group_left_running(out: str) -> bool:
    return "process group 9002" in out and "[9004]" in out


# ─── @task adapter output blocks ─────────────────────────────


class TestUpAdapter:
    def test_started_prints_ready_block(self, mocker, capsys):
        from invoke import Exit  # noqa: F401

        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.bring_up",
            return_value=UpResult(
                "started",
                frontend_url="http://127.0.0.1:54321",
                api_url="http://127.0.0.1:7777",
                api_port=7777,
                dev_dir="/d/dev",
            ),
        )
        dev.up(_Context())
        out = capsys.readouterr().out
        assert "Visualiser dev stack ready." in out
        assert "Frontend: http://127.0.0.1:54321" in out
        assert "API:      http://127.0.0.1:7777" in out
        # server.log is server-owned (the composed visualiser state dir), not
        # under the orchestration dev_dir; frontend.log is orchestration-owned.
        assert f"{dev._SERVER_LOG}" in out
        assert "/d/dev/frontend.log" in out

    def test_reused_prints_changes_not_live_heading(self, mocker, capsys):
        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.bring_up",
            return_value=UpResult(
                "reused",
                frontend_url="http://127.0.0.1:54321",
                api_url="http://127.0.0.1:7777",
                api_port=7777,
                dev_dir="/d/dev",
            ),
        )
        dev.up(_Context())
        out = capsys.readouterr().out
        assert (
            "Dev stack already running (reused) — code changes since it "
            "started are NOT live; run `mise run dev:restart` to apply them."
            in out
        )

    def test_failed_raises_exit(self, mocker):
        from invoke import Exit

        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.bring_up",
            return_value=UpResult("failed", message="boom"),
        )
        with pytest.raises(Exit):
            dev.up(_Context())

    def test_groups_left_running_are_reported(self, mocker, capsys):
        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.bring_up",
            return_value=UpResult(
                "started",
                frontend_url="http://127.0.0.1:54321",
                dev_dir="/d/dev",
                left_running=LEFT_RUNNING,
            ),
        )
        dev.up(_Context())
        assert _names_the_group_left_running(capsys.readouterr().out)


class TestStopAdapter:
    def test_clean_prints_message(self, mocker, capsys):
        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.do_stop",
            return_value=StopResult("clean", message="Dev stack not running."),
        )
        dev.stop(_Context())
        assert "Dev stack not running." in capsys.readouterr().out

    def test_survivor_raises_exit(self, mocker):
        from invoke import Exit

        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.do_stop",
            return_value=StopResult(
                "survivor", pid=9000, message="still alive"
            ),
        )
        with pytest.raises(Exit):
            dev.stop(_Context())

    def test_groups_left_running_are_reported(self, mocker, capsys):
        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.do_stop",
            return_value=StopResult("clean", left_running=LEFT_RUNNING),
        )
        dev.stop(_Context())
        out = capsys.readouterr().out
        assert "Dev stack stopped." in out
        assert _names_the_group_left_running(out)

    def test_a_stranger_is_reported_as_from_outside_the_stack(
        self, mocker, capsys
    ):
        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.do_stop",
            return_value=StopResult("clean", left_running=LEFT_RUNNING),
        )
        dev.stop(_Context())
        out = capsys.readouterr().out
        assert "outside this dev stack [9004]" in out
        assert "could not be read" not in out

    def test_a_group_left_running_is_reported_with_how_to_deal_with_it(
        self, mocker, capsys
    ):
        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.do_stop",
            return_value=StopResult("clean", left_running=LEFT_RUNNING),
        )
        dev.stop(_Context())
        out = capsys.readouterr().out
        assert "`pgrep -lg 9002`" in out
        assert "`kill -TERM -9002`" in out
        assert str(dev._DIAGNOSTIC_LOG) in out

    def test_an_unreadable_member_is_reported_as_unreadable(
        self, mocker, capsys
    ):
        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        unreadable = (
            OrphanedGroup(9002, ours=(9003,), strangers=(), unreadable=(9005,)),
        )
        mocker.patch(
            "tasks.dev.do_stop",
            return_value=StopResult("clean", left_running=unreadable),
        )
        dev.stop(_Context())
        out = capsys.readouterr().out
        assert "could not be read" in out
        assert "[9005]" in out
        assert "outside this dev stack" not in out


class TestRestartAdapter:
    def test_groups_left_running_are_reported_when_the_start_fails(
        self, mocker, capsys
    ):
        from invoke import Exit

        from tasks import dev

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.do_restart",
            return_value=UpResult(
                "failed", message="boom", left_running=LEFT_RUNNING
            ),
        )
        with pytest.raises(Exit):
            dev.restart(_Context())
        assert _names_the_group_left_running(capsys.readouterr().out)


class TestStatusAdapter:
    def test_exits_with_status_code(self, mocker):
        from invoke import Exit

        from tasks import dev
        from tasks.shared.dev.lifecycle import StatusResult

        mocker.patch.object(dev, "_dev_deps", return_value=object())
        mocker.patch(
            "tasks.dev.do_status",
            return_value=StatusResult(Health.PARTIAL, 3, ["Server:   active"]),
        )
        with pytest.raises(Exit) as exc:
            dev.status(_Context())
        assert exc.value.code == 3


# ─── mise config shape (prerequisite-auto-run cannot silently regress) ───────


class TestMiseConfigShape:
    @staticmethod
    def _mise():
        import tomllib

        root = Path(__file__).resolve().parents[3]
        return tomllib.loads((root / "mise.toml").read_text())

    @pytest.mark.parametrize("name", ["dev", "dev:restart"])
    def test_dev_tasks_declare_build_and_deps(self, name):
        depends = self._mise()["tasks"][name]["depends"]
        assert "build:server:dev" in depends
        assert "deps:install:node" in depends

    def test_integration_dev_is_in_the_aggregate(self):
        mise = self._mise()
        assert (
            "test:integration:dev"
            in mise["tasks"]["test:integration-without-browser"]["depends"]
        )
        assert mise["tasks"]["test:integration:dev"]["depends"] == [
            "deps:install:python"
        ]
