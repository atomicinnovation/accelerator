from pathlib import Path

import pytest
from invoke import Context, Exit, Result
from invoke.exceptions import CommandTimedOut

from tasks.shared.cargo_command import JOB_TOKEN_VARIABLES
from tasks.shared.paths import CLI_TARGET_DIR
from tasks.shared.vendor import pins
from tasks.test import integration, runtime_trees
from tasks.test.helpers import accelerator_env
from tests.unit.tasks.design_automation_lane_runs import (
    suite_run,
    warm_up_run,
)

_TAP = "# pass 40\n# fail 0\n# skipped 0\n"
_WARMED_UP = Result(stdout="design-automation: Chromium warm-up: cold start\n")
_WARM_UP_FAILED = Result(stdout="", exited=1)
_COLD_SUITES_NOTICE = (
    "design-automation: the Chromium warm-up did not complete (see above); "
    "the suites run on a cold browser"
)


@pytest.fixture
def context(mocker):
    return mocker.MagicMock(spec=Context)


@pytest.fixture(autouse=True)
def _no_kept_archives(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_trees, "BUILT_ARCHIVES", tmp_path / "kept")


@pytest.fixture
def trees(tmp_path):
    driver = tmp_path / "driver"
    browser = tmp_path / "browser"
    driver.mkdir()
    browser.mkdir()
    return driver, browser


def _suite_environment(context):
    return suite_run(context).kwargs["env"]


def _trees_handed_to_the_suites(context):
    return {
        variable: path
        for variable, path in _suite_environment(context).items()
        if variable.startswith("ACCELERATOR_TREE_")
    }


def _ensured(driver, browser):
    return Result(
        stdout=(
            f"driver\t{driver}\t{driver}.lease\n"
            f"browser\t{browser}\t{browser}.lease\n"
        ),
        exited=0,
    )


def test_exported_trees_are_handed_to_the_suites(context, monkeypatch, trees):
    driver, browser = trees
    monkeypatch.setenv("ACCELERATOR_TREE_DRIVER", str(driver))
    monkeypatch.setenv("ACCELERATOR_TREE_BROWSER", str(browser))
    context.run.return_value = Result(stdout=_TAP)

    integration.design_automation(context)

    assert _trees_handed_to_the_suites(context) == {
        "ACCELERATOR_TREE_DRIVER": str(driver),
        "ACCELERATOR_TREE_BROWSER": str(browser),
    }


def test_unexported_trees_are_ensured_together_by_the_dev_launcher(
    context, monkeypatch, trees
):
    driver, browser = trees
    monkeypatch.delenv("ACCELERATOR_TREE_DRIVER", raising=False)
    monkeypatch.delenv("ACCELERATOR_TREE_BROWSER", raising=False)
    monkeypatch.setenv("ACCELERATOR_BIN", "/dev/launcher")
    context.run.side_effect = [
        _ensured(driver, browser),
        _WARMED_UP,
        Result(stdout=_TAP),
    ]

    integration.design_automation(context)

    ensure = context.run.call_args_list[0]
    assert ensure.args[0] == "/dev/launcher cache ensure driver browser"
    assert ensure.kwargs["env"].items() >= accelerator_env().items()


def test_the_trees_are_materialised_outside_the_shipped_bin(
    context, monkeypatch, trees
):
    driver, browser = trees
    monkeypatch.delenv("ACCELERATOR_TREE_DRIVER", raising=False)
    monkeypatch.delenv("ACCELERATOR_TREE_BROWSER", raising=False)
    context.run.side_effect = [
        _ensured(driver, browser),
        _WARMED_UP,
        Result(stdout=_TAP),
    ]

    integration.design_automation(context)

    cache = Path(
        context.run.call_args_list[0].kwargs["env"]["ACCELERATOR_CACHE_DIR"]
    )
    assert cache.is_relative_to(CLI_TARGET_DIR)
    assert _trees_handed_to_the_suites(context) == {
        "ACCELERATOR_TREE_DRIVER": str(driver),
        "ACCELERATOR_TREE_BROWSER": str(browser),
    }


def test_a_tree_the_ensure_step_does_not_report_refuses_the_lane(
    context, monkeypatch, trees
):
    driver, _ = trees
    monkeypatch.delenv("ACCELERATOR_TREE_DRIVER", raising=False)
    monkeypatch.delenv("ACCELERATOR_TREE_BROWSER", raising=False)
    context.run.return_value = Result(
        stdout=f"driver\t{driver}\t{driver}.lease\n", exited=0
    )

    with pytest.raises(Exit, match="reported no browser tree"):
        integration.design_automation(context)


def test_a_reported_tree_that_does_not_exist_refuses_the_lane(
    context, monkeypatch, trees, tmp_path
):
    driver, _ = trees
    monkeypatch.delenv("ACCELERATOR_TREE_DRIVER", raising=False)
    monkeypatch.delenv("ACCELERATOR_TREE_BROWSER", raising=False)
    context.run.return_value = _ensured(driver, tmp_path / "absent")

    with pytest.raises(Exit, match="reported no browser tree"):
        integration.design_automation(context)


def _failed_ensure(monkeypatch, context, stderr):
    monkeypatch.delenv("ACCELERATOR_TREE_DRIVER", raising=False)
    monkeypatch.delenv("ACCELERATOR_TREE_BROWSER", raising=False)
    context.run.return_value = Result(stdout="", stderr=stderr, exited=1)


def test_a_failed_ensure_step_shows_the_launcher_s_reason(context, monkeypatch):
    _failed_ensure(monkeypatch, context, "artefact host unreachable\n")

    with pytest.raises(Exit, match="artefact host unreachable"):
        integration.design_automation(context)


def test_a_failed_ensure_step_points_back_at_the_lane(context, monkeypatch):
    _failed_ensure(monkeypatch, context, "artefact host unreachable\n")

    with pytest.raises(Exit) as exc_info:
        integration.design_automation(context)

    message = str(exc_info.value)
    assert "mise run test:integration:design-automation" in message
    assert "accelerator cache ensure" not in message


def _commands(context):
    return [call.args[0] for call in context.run.call_args_list]


def _exported(monkeypatch, trees):
    driver, browser = trees
    monkeypatch.setenv("ACCELERATOR_TREE_DRIVER", str(driver))
    monkeypatch.setenv("ACCELERATOR_TREE_BROWSER", str(browser))


@pytest.mark.parametrize("filter_", [None, "ping"])
def test_the_browser_warms_up_before_the_suites_against_the_same_trees(
    context, monkeypatch, trees, filter_
):
    _exported(monkeypatch, trees)
    context.run.side_effect = [
        _WARMED_UP,
        Result(stdout=f"ok 1 - ping\n{_TAP}"),
    ]

    integration.design_automation(context, filter_=filter_)

    warm_up, suites = _commands(context)
    assert warm_up.startswith("node ")
    assert warm_up.endswith("/run-browser-warm-up.js")
    assert suites.startswith("node --test")
    assert warm_up_run(context).kwargs["env"] == _suite_environment(context)
    assert warm_up_run(context).kwargs["warn"] is True


_PASSING_SUITES = Result(stdout=_TAP)
_FAILING_SUITES = Result(stdout="# pass 39\n# fail 1\n# skipped 0\n")


@pytest.mark.parametrize(
    ("warm_up", "notice_expected"),
    [(_WARMED_UP, False), (_WARM_UP_FAILED, True)],
    ids=["warmed-up", "warm-up-failed"],
)
@pytest.mark.parametrize(
    ("suites", "lane_fails"),
    [(_PASSING_SUITES, False), (_FAILING_SUITES, True)],
    ids=["suites-pass", "suites-fail"],
)
def test_only_the_suites_decide_the_lane_whatever_the_warm_up_did(
    context,
    monkeypatch,
    trees,
    capsys,
    warm_up,
    notice_expected,
    suites,
    lane_fails,
):
    _exported(monkeypatch, trees)
    context.run.side_effect = [warm_up, suites]

    if lane_fails:
        with pytest.raises(Exit, match="1 design-automation runtime test"):
            integration.design_automation(context)
    else:
        integration.design_automation(context)

    printed = capsys.readouterr().out.splitlines()
    assert (_COLD_SUITES_NOTICE in printed) is notice_expected


def test_every_node_process_in_the_lane_shares_one_lane_owned_compile_cache(
    context, monkeypatch, trees
):
    _exported(monkeypatch, trees)
    context.run.side_effect = [_WARMED_UP, _PASSING_SUITES]

    integration.design_automation(context)

    shared = warm_up_run(context).kwargs["env"]["NODE_COMPILE_CACHE"]
    assert Path(shared).is_relative_to(CLI_TARGET_DIR)
    assert _suite_environment(context)["NODE_COMPILE_CACHE"] == shared


def test_every_node_process_in_the_lane_is_told_which_node_is_pinned(
    context, monkeypatch, trees
):
    _exported(monkeypatch, trees)
    monkeypatch.setattr(pins, "node_version", lambda: "26.15.1")
    context.run.side_effect = [_WARMED_UP, _PASSING_SUITES]

    integration.design_automation(context)

    for run in (warm_up_run(context), suite_run(context)):
        assert run.kwargs["env"]["ACCELERATOR_PINNED_NODE"] == "26.15.1"


def test_no_node_process_in_the_lane_gets_the_job_s_token(
    context, monkeypatch, trees
):
    _exported(monkeypatch, trees)
    context.run.side_effect = [_WARMED_UP, _PASSING_SUITES]

    integration.design_automation(context)

    for run in (warm_up_run(context), suite_run(context)):
        assert {
            variable: run.kwargs["env"].get(variable)
            for variable in JOB_TOKEN_VARIABLES
        } == dict.fromkeys(JOB_TOKEN_VARIABLES, "")


def test_a_lane_one_case_short_of_the_suites_fails(context, monkeypatch, trees):
    _exported(monkeypatch, trees)
    context.run.side_effect = [
        _WARMED_UP,
        Result(stdout="# pass 39\n# fail 0\n# skipped 0\n"),
    ]

    with pytest.raises(Exit, match="expected at least 40"):
        integration.design_automation(context)


def test_a_warm_up_past_its_deadline_is_cut_off_and_the_suites_decide(
    context, monkeypatch, trees, capsys
):
    warm_up_deadline_and_sigkill_grace_s = 120 + 5
    _exported(monkeypatch, trees)
    context.run.side_effect = [
        CommandTimedOut(_WARM_UP_FAILED, timeout=1),
        _PASSING_SUITES,
    ]

    integration.design_automation(context)

    assert (
        warm_up_run(context).kwargs["timeout"]
        > warm_up_deadline_and_sigkill_grace_s
    )
    assert _COLD_SUITES_NOTICE in capsys.readouterr().out.splitlines()
    assert suite_run(context)
