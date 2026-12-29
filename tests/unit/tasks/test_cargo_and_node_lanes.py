import json
import os
import re
import shlex
import subprocess
import sys
import textwrap
import tomllib
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import NamedTuple

import pytest
from invoke import Context, Exit, Result, UnexpectedExit

from tasks.shared.ci_log_contract import LIBTEST_PASS_LINE
from tasks.shared.paths import (
    CARGO_TOML,
    CLI_WORKSPACE_CARGO_TOML,
    FRONTEND,
    REPO_ROOT,
)
from tasks.shared.playwright import resolved_playwright_version
from tasks.shared.selection import Selection
from tasks.test import e2e, integration, unit
from tasks.test.cli import ALL_BUT_THE_VISUALISER
from tasks.test.design_automation import PLAYWRIGHT_DIR
from tests.unit.tasks.design_automation_lane_runs import suite_run

_NO_TESTS = (
    "running 0 tests\n"
    "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; "
    "12 filtered out; finished in 0.00s\n"
)
_SOME_TESTS = (
    "running 0 tests\n"
    "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; "
    "12 filtered out; finished in 0.00s\n"
    "running 3 tests\n"
    "test result: ok. 2 passed; 0 failed; 1 ignored; 0 measured; "
    "9 filtered out; finished in 0.01s\n"
)
_ONLY_IGNORED_TESTS = (
    "running 2 tests\n"
    "test result: ok. 0 passed; 0 failed; 2 ignored; 0 measured; "
    "10 filtered out; finished in 0.00s\n"
)

_LIBTEST_LANES = {
    "test:unit:visualiser": unit.visualiser,
    "test:integration:visualiser": integration.visualiser,
}


@pytest.fixture
def context(mocker):
    context = mocker.MagicMock(spec=Context)
    context.run.return_value = Result(stdout=_SOME_TESTS)
    return context


_CARGO_FORMAT = "--message-format=json-render-diagnostics"
_FORWARDED_FORMAT = "--cargo-message-format=json-render-diagnostics"


def _commands_run(context):
    return [call.args[0] for call in context.run.call_args_list]


def _cargo_words(command: str, message_format: str) -> list[str]:
    words = shlex.split(command)
    assert message_format in words
    return [word for word in words if word != message_format]


def test_the_unit_visualiser_lane_runs_both_feature_sets_unchanged(context):
    unit.visualiser(context)

    assert [
        _cargo_words(command, _CARGO_FORMAT)[-1]
        for command in _commands_run(context)
    ] == ["dev-frontend", "--lib"]


def _echoing(*outputs):
    echoed = iter(outputs)

    def run(command, **kwargs):
        kwargs["out_stream"].write(next(echoed))
        return Result(stdout=_SOME_TESTS)

    return run


def test_the_unit_visualiser_lane_names_each_pass_before_its_tests(
    context, capsys
):
    context.run.side_effect = _echoing("first run\n", "second run\n")

    unit.visualiser(context)

    assert capsys.readouterr().out == (
        "libtest pass: dev-frontend\n"
        "first run\n"
        "libtest pass: embed-dist\n"
        "second run\n"
    )


def test_the_integration_visualiser_lane_names_its_pass(context, capsys):
    context.run.side_effect = _echoing("its run\n")

    integration.visualiser(context)

    assert capsys.readouterr().out == ("libtest pass: dev-frontend\nits run\n")


def test_the_os_watcher_lane_names_its_pass(context, capsys):
    context.run.side_effect = _echoing("its run\n")

    integration.visualiser_os_watcher(context)

    assert capsys.readouterr().out == ("libtest pass: dev-frontend\nits run\n")


_A_PASS_WHOSE_CARGO_WRITES_STRAIGHT_TO_STDERR = textwrap.dedent(
    """
    import subprocess

    from invoke import Context

    from tasks.shared.cargo_command import CargoCommand
    from tasks.test import filters

    filters.run_cargo = lambda context, command, environment: subprocess.run(
        ["sh", "-c", "echo 'Compiling visualiser' >&2"]
    )
    filters.run_libtest_pass(
        Context(), filters.LibtestPass("dev-frontend", CargoCommand(("test",)))
    )
    """
)


def test_a_pass_heading_reaches_a_piped_log_before_cargo_s_own_output():
    log = subprocess.run(
        [sys.executable, "-c", _A_PASS_WHOSE_CARGO_WRITES_STRAIGHT_TO_STDERR],
        cwd=REPO_ROOT,
        env={
            name: value
            for name, value in os.environ.items()
            if name != "PYTHONUNBUFFERED"
        },
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=True,
    ).stdout

    assert log == "libtest pass: dev-frontend\nCompiling visualiser\n"


def _features_built_by(command: str) -> set[str]:
    words = shlex.split(command)
    cargo_arguments = words[: words.index("--")] if "--" in words else words
    features = (
        set()
        if "--no-default-features" in cargo_arguments
        else set(tomllib.loads(CARGO_TOML.read_text())["features"]["default"])
    )
    if "--features" in cargo_arguments:
        features |= set(
            cargo_arguments[cargo_arguments.index("--features") + 1].split(",")
        )
    return features


_EVERY_LIBTEST_PASS_RUNNER = {
    **_LIBTEST_LANES,
    "test:integration:visualiser-os-watcher": (
        integration.visualiser_os_watcher
    ),
}


@pytest.mark.parametrize("mise_task", sorted(_EVERY_LIBTEST_PASS_RUNNER))
def test_each_libtest_pass_is_named_for_the_features_it_builds(
    context, capsys, mise_task
):
    headings_and_commands = []

    def run(command, **kwargs):
        heading = capsys.readouterr().out.rstrip("\n").rpartition("\n")[2]
        headings_and_commands.append((heading, command))
        return Result(stdout=_SOME_TESTS)

    context.run.side_effect = run

    _EVERY_LIBTEST_PASS_RUNNER[mise_task](context)

    assert headings_and_commands
    for heading, command in headings_and_commands:
        named = LIBTEST_PASS_LINE.fullmatch(heading)
        assert named is not None, heading
        assert _features_built_by(command) == {named["feature_set"]}


def test_the_unit_visualiser_lane_ends_both_runs_with_the_filter(context):
    unit.visualiser(context, filter_="path_normalisation")

    commands = _commands_run(context)
    assert len(commands) == 2
    for command in commands:
        assert _cargo_words(command, _CARGO_FORMAT)[-1] == "path_normalisation"


def test_the_integration_visualiser_lane_runs_its_command_unchanged(context):
    integration.visualiser(context)

    assert (
        _cargo_words(_commands_run(context)[0], _CARGO_FORMAT)[-1]
        == "dev-frontend"
    )


def test_the_integration_visualiser_filter_follows_its_test_targets(context):
    integration.visualiser(context, filter_="spa serving")

    tokens = _cargo_words(_commands_run(context)[0], _CARGO_FORMAT)
    assert tokens[-1] == "spa serving"
    assert tokens.index("--test") < len(tokens) - 1


def test_a_libtest_lane_counts_its_tests_among_cargos_messages(context):
    context.run.return_value = Result(
        stdout='{"reason":"compiler-artifact","fresh":true}\n'
        + _NO_TESTS
        + '{"reason":"build-finished","success":true}\n'
        + _SOME_TESTS
    )

    unit.visualiser(context, filter_="embed")


def test_the_os_watcher_lane_prints_cargos_messages_before_libtest_s_flags(
    context,
):
    integration.visualiser_os_watcher(context)

    [command] = _commands_run(context)
    words = shlex.split(command)
    assert words[:2] == ["cargo", "test"]
    assert (
        words.index(_CARGO_FORMAT)
        < words.index("--")
        < words.index("--include-ignored")
    )


@pytest.mark.parametrize("mise_task", sorted(_LIBTEST_LANES))
def test_a_filtered_libtest_lane_running_no_test_names_the_lane(
    context, mise_task
):
    context.run.return_value = Result(stdout=_NO_TESTS)

    with pytest.raises(Exit) as exc_info:
        _LIBTEST_LANES[mise_task](context, filter_="x")

    assert str(exc_info.value) == Selection("x").nothing_selected(mise_task)
    assert exc_info.value.code == 1


@pytest.mark.parametrize("mise_task", sorted(_LIBTEST_LANES))
def test_a_filtered_libtest_lane_selecting_only_ignored_tests_names_the_lane(
    context, mise_task
):
    context.run.return_value = Result(stdout=_ONLY_IGNORED_TESTS)

    with pytest.raises(Exit) as exc_info:
        _LIBTEST_LANES[mise_task](context, filter_="x")

    assert str(exc_info.value) == Selection("x").nothing_selected(mise_task)


@pytest.mark.parametrize("mise_task", sorted(_LIBTEST_LANES))
def test_a_filtered_libtest_lane_running_some_test_passes(context, mise_task):
    _LIBTEST_LANES[mise_task](context, filter_="x")


@pytest.mark.parametrize("mise_task", sorted(_LIBTEST_LANES))
def test_an_unfiltered_libtest_lane_is_never_checked_for_tests_run(
    context, mise_task
):
    context.run.return_value = Result(stdout=_NO_TESTS)

    _LIBTEST_LANES[mise_task](context)


def test_the_unit_visualiser_lane_counts_tests_across_both_runs(context):
    context.run.side_effect = [
        Result(stdout=_NO_TESTS),
        Result(stdout=_SOME_TESTS),
    ]

    unit.visualiser(context, filter_="embed")


@pytest.mark.parametrize("mise_task", sorted(_LIBTEST_LANES))
def test_a_libtest_lane_s_help_names_libtest_s_substring(mise_task):
    assert "libtest substring" in _LIBTEST_LANES[mise_task].help["filter_"]


@pytest.mark.parametrize("mise_task", sorted(_LIBTEST_LANES))
def test_an_empty_filter_runs_no_libtest_lane(context, mise_task):
    with pytest.raises(Exit, match=r"^--filter needs an expression$"):
        _LIBTEST_LANES[mise_task](context, filter_="")

    context.run.assert_not_called()


def test_the_integration_visualiser_lane_keeps_its_environment(context):
    integration.visualiser(context, filter_="x")

    assert "env" in context.run.call_args.kwargs


_TRACKER_CONTRACT = [
    "cargo",
    "nextest",
    "run",
    "--manifest-path",
    str(CLI_WORKSPACE_CARGO_TOML),
    "--profile",
    "contract",
    *ALL_BUT_THE_VISUALISER,
]


def test_the_tracker_contract_lane_runs_its_command_unchanged(context):
    integration.tracker_contract(context)

    [command] = _commands_run(context)
    assert _cargo_words(command, _FORWARDED_FORMAT) == _TRACKER_CONTRACT
    assert context.run.call_args.kwargs["pty"] is True


def test_the_tracker_contract_lane_intersects_the_filter_with_its_profile(
    context,
):
    integration.tracker_contract(context, filter_="test(a b)")

    [command] = _commands_run(context)
    assert _cargo_words(command, _FORWARDED_FORMAT) == [
        *_TRACKER_CONTRACT,
        "-E",
        "test(a b)",
    ]


def test_a_filtered_tracker_contract_run_with_no_tests_names_the_lane(
    context,
):
    context.run.return_value = Result(exited=4)

    with pytest.raises(Exit) as exc_info:
        integration.tracker_contract(context, filter_="test(x)")

    assert str(exc_info.value) == Selection("test(x)").nothing_selected(
        "test:integration:tracker-contract"
    )
    assert exc_info.value.code == 1


@pytest.mark.parametrize(
    ("filter_", "exit_code"), [("test(x)", 100), (None, 4)]
)
def test_the_tracker_contract_lane_reports_other_failures_as_they_are(
    context, filter_, exit_code
):
    context.run.return_value = Result(exited=exit_code)

    with pytest.raises(UnexpectedExit) as exc_info:
        integration.tracker_contract(context, filter_=filter_)

    assert exc_info.value.result.exited == exit_code


def test_the_tracker_contract_lane_keeps_its_environment(context):
    integration.tracker_contract(context, filter_="test(x)")

    assert (
        context.run.call_args.kwargs["env"]["ACCELERATOR_TRACKER_CONTRACT"]
        == "1"
    )


def test_the_arxiv_queue_stress_lane_prints_cargos_messages_through_a_pty(
    context,
):
    integration.arxiv_queue_stress(context)

    [command] = _commands_run(context)
    words = _cargo_words(command, _FORWARDED_FORMAT)
    assert words[:3] == ["cargo", "nextest", "run"]
    assert words[-2:] == ["-E", "binary(=arxiv_queue_stress)"]
    assert context.run.call_args.kwargs["pty"] is True


def test_the_tracker_contract_help_names_nextest_s_filterset():
    assert "nextest filterset" in integration.tracker_contract.help["filter_"]


def test_an_empty_filter_runs_no_tracker_contract(context):
    with pytest.raises(Exit, match=r"^--filter needs an expression$"):
        integration.tracker_contract(context, filter_="")

    context.run.assert_not_called()


_VITEST_NOTHING_RAN = (
    " Test Files  126 skipped (126)\n      Tests  2697 skipped (2697)\n"
)
_VITEST_SOME_RAN = (
    " Test Files  1 passed | 125 skipped (126)\n"
    "      Tests  4 passed | 2693 skipped (2697)\n"
)
_VITEST_COLOURED_SOME_RAN = (
    "\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m4 passed\x1b[39m\x1b[22m"
    "\x1b[2m | \x1b[22m\x1b[33m2693 skipped\x1b[39m\x1b[90m (2697)\x1b[39m\n"
)
_VITEST_COLOURED_NOTHING_RAN = (
    "\x1b[2m      Tests \x1b[22m \x1b[33m2697 skipped\x1b[39m"
    "\x1b[90m (2697)\x1b[39m\n"
)


_REPORTER_CAPTURES = Path(__file__).parent / "fixtures/test-reporters"
_VITEST_VERBOSE_SOME_RAN = (
    _REPORTER_CAPTURES / "vitest-verbose-some-ran.txt"
).read_text(encoding="utf-8")
_VITEST_VERBOSE_NOTHING_RAN = (
    _REPORTER_CAPTURES / "vitest-verbose-nothing-ran.txt"
).read_text(encoding="utf-8")
_VITEST_VERBOSE_TEST_NAME = re.compile(
    r"^ [✓×] (?P<name>.+?)(?: \d+ms)?$", re.MULTILINE
)


def _frontend_command():
    return f"npm --prefix {FRONTEND} run test"


def test_the_frontend_lane_names_each_test_it_runs(context):
    unit.frontend(context)

    assert _commands_run(context) == [
        f"{_frontend_command()} -- --reporter=verbose"
    ]


def test_the_frontend_lane_passes_the_filter_to_vitest_after_npm_s_separator(
    context,
):
    context.run.return_value = Result(stdout=_VITEST_SOME_RAN)

    unit.frontend(context, filter_="copy text")

    [command] = _commands_run(context)
    assert shlex.split(command) == [
        *shlex.split(_frontend_command()),
        "--",
        "--reporter=verbose",
        "-t",
        "copy text",
    ]


@pytest.mark.parametrize(
    "output",
    [
        _VITEST_NOTHING_RAN,
        _VITEST_COLOURED_NOTHING_RAN,
        _VITEST_VERBOSE_NOTHING_RAN,
    ],
)
def test_a_filtered_frontend_run_with_no_test_names_the_lane(context, output):
    context.run.return_value = Result(stdout=output)

    with pytest.raises(Exit) as exc_info:
        unit.frontend(context, filter_="x")

    assert str(exc_info.value) == Selection("x").nothing_selected(
        "test:unit:frontend"
    )
    assert exc_info.value.code == 1


@pytest.mark.parametrize(
    "output",
    [_VITEST_SOME_RAN, _VITEST_COLOURED_SOME_RAN, _VITEST_VERBOSE_SOME_RAN],
)
def test_a_filtered_frontend_run_with_some_test_passes(context, output):
    context.run.return_value = Result(stdout=output)

    unit.frontend(context, filter_="x")


def test_vitest_s_verbose_reporter_names_each_parametrised_case_apart():
    names = [
        test["name"]
        for test in _VITEST_VERBOSE_TEST_NAME.finditer(_VITEST_VERBOSE_SOME_RAN)
    ]

    assert names
    assert len(names) == len(set(names))


def test_the_vitest_captures_were_taken_with_the_locked_vitest():
    lockfile = json.loads((FRONTEND / "package-lock.json").read_text())
    locked = lockfile["packages"]["node_modules/vitest"]["version"]

    for capture in ("vitest-verbose-some-ran", "vitest-verbose-nothing-ran"):
        version = _REPORTER_CAPTURES / f"{capture}.version"
        assert version.read_text().strip() == locked


def test_a_filtered_frontend_run_without_a_summary_fails(context):
    context.run.return_value = Result(stdout="")

    with pytest.raises(Exit, match="no 'Tests' summary line"):
        unit.frontend(context, filter_="x")


def test_an_unfiltered_frontend_run_is_never_checked_for_tests_run(context):
    context.run.return_value = Result(stdout="")

    unit.frontend(context)


def test_the_frontend_help_names_vitest_s_test_name_regex():
    assert "Vitest -t test-name regex" in unit.frontend.help["filter_"]


def test_an_empty_filter_runs_no_frontend_test(context):
    with pytest.raises(Exit, match=r"^--filter needs an expression$"):
        unit.frontend(context, filter_="")

    context.run.assert_not_called()


_PLAYWRIGHT_ROOT = (
    Path(__file__).resolve().parents[3]
    / "skills/design/inventory-design/scripts/playwright"
)
_UNIT_SUITES = sorted((_PLAYWRIGHT_ROOT / "lib").glob("*.test.js"))
_RUNTIME_SUITES = [
    _PLAYWRIGHT_ROOT / "test-run.js",
    _PLAYWRIGHT_ROOT / "daemon-runtime.test.js",
]
_DESIGN_AUTOMATION_FLOORS_SKIPPED = (
    "design-automation: pass-count and skip floors skipped for a filtered run"
)


def _tap(points, *, passed, failed=0, skipped=0):
    lines = [f"ok {number} - {name}" for number, name in enumerate(points, 1)]
    return "\n".join(
        [
            "TAP version 13",
            *lines,
            f"# pass {passed}",
            f"# fail {failed}",
            f"# skipped {skipped}",
            "",
        ]
    )


@pytest.fixture
def runtime_trees(monkeypatch, tmp_path):
    monkeypatch.setenv("ACCELERATOR_TREE_DRIVER", str(tmp_path))
    monkeypatch.setenv("ACCELERATOR_TREE_BROWSER", str(tmp_path))


class DesignAutomationLane(NamedTuple):
    task: Callable[..., None]
    suites: list[Path]
    runner_options: list[str]


_DESIGN_AUTOMATION_LANES = {
    "test:unit:design-automation": DesignAutomationLane(
        unit.design_automation,
        _UNIT_SUITES,
        [f"--test-concurrency={len(_UNIT_SUITES)}"],
    ),
    "test:integration:design-automation": DesignAutomationLane(
        integration.design_automation,
        _RUNTIME_SUITES,
        [],
    ),
}


def _run_design_automation(context, mise_task, tap, **kwargs):
    lane = _DESIGN_AUTOMATION_LANES[mise_task]
    context.run.return_value = Result(stdout=tap)
    lane.task(context, **kwargs)


def _suite_command(context):
    return suite_run(context).args[0]


def _filtered_tap_ran_some(mise_task):
    suites = _DESIGN_AUTOMATION_LANES[mise_task].suites
    return _tap(
        ["a selected test", "another", "a third", *map(str, suites[1:])],
        passed=3 + len(suites) - 1,
        skipped=102,
    )


def _filtered_tap_ran_nothing(mise_task):
    suites = _DESIGN_AUTOMATION_LANES[mise_task].suites
    return _tap(list(map(str, suites)), passed=len(suites))


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_a_design_automation_lane_runs_its_command_with_its_runner_options(
    context, mise_task
):
    lane = _DESIGN_AUTOMATION_LANES[mise_task]

    every_floor_met = max(
        unit._EXPECTED_DESIGN_AUTOMATION_CASES,
        integration._EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES,
    )
    _run_design_automation(
        context,
        mise_task,
        _tap(["t"] * every_floor_met, passed=every_floor_met),
    )

    assert shlex.split(_suite_command(context)) == [
        "node",
        "--test",
        "--test-reporter=tap",
        *lane.runner_options,
        *map(str, lane.suites),
    ]


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_a_design_automation_filter_comes_before_the_first_suite(
    context, mise_task
):
    lane = _DESIGN_AUTOMATION_LANES[mise_task]

    _run_design_automation(
        context,
        mise_task,
        _filtered_tap_ran_some(mise_task),
        filter_="ping: exits 0",
    )

    assert shlex.split(_suite_command(context)) == [
        "node",
        "--test",
        "--test-reporter=tap",
        *lane.runner_options,
        "--test-name-pattern",
        "ping: exits 0",
        *map(str, lane.suites),
    ]


def test_the_unit_design_automation_lane_starts_every_discovered_suite_at_once(
    context, monkeypatch, tmp_path
):
    suite_count = len(_UNIT_SUITES) + 2
    lib = tmp_path / PLAYWRIGHT_DIR / "lib"
    lib.mkdir(parents=True)
    for number in range(suite_count):
        (lib / f"suite-{number}.test.js").write_text("test('t', () => {});\n")
    monkeypatch.setattr(unit, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(unit, "_EXPECTED_DESIGN_AUTOMATION_SUITES", suite_count)
    context.run.return_value = Result(
        stdout=_tap(
            ["t"] * unit._EXPECTED_DESIGN_AUTOMATION_CASES,
            passed=unit._EXPECTED_DESIGN_AUTOMATION_CASES,
        )
    )

    unit.design_automation(context)

    assert f"--test-concurrency={suite_count}" in shlex.split(
        _suite_command(context)
    )


def test_the_unit_design_automation_lane_refuses_fewer_suites_than_its_floor(
    context, monkeypatch, tmp_path
):
    lib = tmp_path / PLAYWRIGHT_DIR / "lib"
    lib.mkdir(parents=True)
    for number in range(unit._EXPECTED_DESIGN_AUTOMATION_SUITES - 1):
        (lib / f"suite-{number}.test.js").write_text("test('t', () => {});\n")
    monkeypatch.setattr(unit, "repo_root", lambda: tmp_path)

    with pytest.raises(Exit, match="a suite has gone missing"):
        unit.design_automation(context)

    context.run.assert_not_called()


def test_the_unit_design_automation_suite_floor_counts_every_suite_file():
    assert len(_UNIT_SUITES) == unit._EXPECTED_DESIGN_AUTOMATION_SUITES


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_a_filtered_design_automation_run_skips_its_floors_and_says_so(
    context, mise_task, capsys
):
    _run_design_automation(
        context, mise_task, _filtered_tap_ran_some(mise_task), filter_="x"
    )

    assert capsys.readouterr().out.splitlines() == [
        _DESIGN_AUTOMATION_FLOORS_SKIPPED
    ]


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_a_filtered_design_automation_failure_still_fails(context, mise_task):
    with pytest.raises(Exit, match=r"1 design-automation .*failed"):
        _run_design_automation(
            context,
            mise_task,
            _tap(["a selected test"], passed=0, failed=1),
            filter_="x",
        )


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_a_filtered_design_automation_run_of_no_test_names_the_lane(
    context, mise_task
):
    with pytest.raises(Exit) as exc_info:
        _run_design_automation(
            context,
            mise_task,
            _filtered_tap_ran_nothing(mise_task),
            filter_="x",
        )

    assert str(exc_info.value) == Selection("x").nothing_selected(mise_task)
    assert exc_info.value.code == 1


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
@pytest.mark.parametrize(
    "directive", ["# SKIP", "# SKIP not on this host", "# TODO"]
)
def test_a_filtered_design_automation_run_of_only_unrun_tests_names_the_lane(
    context, mise_task, directive
):
    suites = _DESIGN_AUTOMATION_LANES[mise_task].suites
    tap = _tap(
        [f"a selected test {directive}", *map(str, suites[1:])],
        passed=len(suites) - 1,
        skipped=1,
    )

    with pytest.raises(Exit) as exc_info:
        _run_design_automation(context, mise_task, tap, filter_="x")

    assert str(exc_info.value) == Selection("x").nothing_selected(mise_task)


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_an_unfiltered_design_automation_run_keeps_its_floors(
    context, mise_task
):
    with pytest.raises(Exit, match="skipped"):
        _run_design_automation(
            context, mise_task, _filtered_tap_ran_some(mise_task)
        )


@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_a_design_automation_lane_s_help_names_node_s_pattern(mise_task):
    lane = _DESIGN_AUTOMATION_LANES[mise_task]

    assert "node --test-name-pattern regex" in lane.task.help["filter_"]


@pytest.mark.usefixtures("runtime_trees")
@pytest.mark.parametrize("mise_task", sorted(_DESIGN_AUTOMATION_LANES))
def test_an_empty_filter_runs_no_design_automation_suite(context, mise_task):
    lane = _DESIGN_AUTOMATION_LANES[mise_task]

    with pytest.raises(Exit, match=r"^--filter needs an expression$"):
        lane.task(context, filter_="")

    context.run.assert_not_called()


def _playwright_found_no_tests():
    return UnexpectedExit(
        Result(
            exited=1,
            stdout="Running 0 tests\n",
            stderr="Error: No tests found\n",
        )
    )


def _playwright_list_found_no_tests():
    return UnexpectedExit(
        Result(
            exited=1,
            stdout=(
                _REPORTER_CAPTURES / "playwright-list-no-tests.stdout.txt"
            ).read_text(encoding="utf-8"),
            stderr=(
                _REPORTER_CAPTURES / "playwright-list-no-tests.stderr.txt"
            ).read_text(encoding="utf-8"),
        )
    )


def test_the_playwright_captures_were_taken_with_the_pinned_playwright():
    version = _REPORTER_CAPTURES / "playwright-list-no-tests.version"

    assert version.read_text().strip() == resolved_playwright_version()


def test_the_host_e2e_lane_names_each_test_it_runs(context):
    e2e.visualiser(context)

    assert _commands_run(context) == [
        f"npm --prefix {FRONTEND} run test:e2e -- --reporter=list"
    ]


def test_the_host_e2e_lane_passes_grep_after_npm_s_separator(context):
    e2e.visualiser(context, filter_="kanban renders")

    [command] = _commands_run(context)
    assert shlex.split(command) == [
        *shlex.split(f"npm --prefix {FRONTEND} run test:e2e"),
        "--",
        "--reporter=list",
        "--grep",
        "kanban renders",
    ]
    assert "E2E_HEALTH_PORT" in context.run.call_args.kwargs["env"]


@pytest.fixture
def docker_lane(mocker, tmp_path):
    server_bin = tmp_path / "accelerator-visualiser"
    server_bin.touch()
    mocker.patch.object(e2e, "SERVER_BIN", server_bin)
    mocker.patch.object(e2e, "playwright_image", return_value="image")
    mocker.patch.object(
        e2e,
        "run_against_host_server",
        side_effect=lambda server_bin, on_ready: on_ready("7799"),
    )


def _docker_lane_failing_with(context, failure):
    context.run.side_effect = [Result(exited=0), failure]


_PLAYWRIGHT_LANES = {
    "test:e2e:visualiser": e2e.visualiser,
    "test:e2e:visualiser:docker": e2e.visualiser_docker,
    "test:e2e:visualiser:docker:update": partial(
        e2e.visualiser_docker, update=True
    ),
}


def _fail_playwright_run(context, mise_task, failure):
    if mise_task == "test:e2e:visualiser":
        context.run.side_effect = failure
    else:
        _docker_lane_failing_with(context, failure)


@pytest.mark.usefixtures("docker_lane")
@pytest.mark.parametrize("mise_task", sorted(_PLAYWRIGHT_LANES))
@pytest.mark.parametrize(
    "found_no_tests",
    [_playwright_found_no_tests, _playwright_list_found_no_tests],
    ids=["hand-written", "list-reporter-capture"],
)
def test_a_filtered_playwright_run_that_finds_no_tests_names_the_lane(
    context, mise_task, found_no_tests
):
    _fail_playwright_run(context, mise_task, found_no_tests())

    with pytest.raises(Exit) as exc_info:
        _PLAYWRIGHT_LANES[mise_task](context, filter_="x")

    assert str(exc_info.value) == Selection("x").nothing_selected(mise_task)
    assert exc_info.value.code == 1


@pytest.mark.usefixtures("docker_lane")
@pytest.mark.parametrize("mise_task", sorted(_PLAYWRIGHT_LANES))
@pytest.mark.parametrize(
    ("filter_", "failure"),
    [
        ("x", UnexpectedExit(Result(exited=1, stderr="1 failed\n"))),
        (None, _playwright_found_no_tests()),
    ],
)
def test_a_playwright_lane_reports_other_failures_as_they_are(
    context, mise_task, filter_, failure
):
    _fail_playwright_run(context, mise_task, failure)

    with pytest.raises(UnexpectedExit) as exc_info:
        _PLAYWRIGHT_LANES[mise_task](context, filter_=filter_)

    assert exc_info.value is failure


@pytest.mark.usefixtures("docker_lane")
@pytest.mark.parametrize("update", [False, True])
def test_the_docker_lanes_pass_grep_into_the_container(context, update):
    e2e.visualiser_docker(context, update=update, filter_="chip showcase")

    payload = shlex.split(_commands_run(context)[-1])[-1]
    assert shlex.split(payload)[-2:] == ["--grep", "chip showcase"]


@pytest.mark.parametrize(
    "lane", [e2e.visualiser, e2e.visualiser_docker], ids=["host", "docker"]
)
def test_a_playwright_lane_s_help_names_playwright_s_grep(lane):
    assert "Playwright --grep regex" in lane.help["filter_"]


@pytest.mark.usefixtures("docker_lane")
@pytest.mark.parametrize("mise_task", sorted(_PLAYWRIGHT_LANES))
def test_an_empty_filter_runs_no_playwright_lane(context, mise_task):
    with pytest.raises(Exit, match=r"^--filter needs an expression$"):
        _PLAYWRIGHT_LANES[mise_task](context, filter_="")

    context.run.assert_not_called()
