import re
import subprocess
import tomllib

import psutil
import pytest
from invoke import Context

from tasks.host import cpu_counts
from tasks.shared.ci_log_contract import LOGICAL_CPUS_LINE
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.cpu_count_report_rules import HOST_TASK, SHELL_FORM
from tests.unit.tasks.mise_task_graph import task_graph


def _report(mocker, capsys, node_parallelism="12\n"):
    context = mocker.MagicMock(spec=Context)
    context.run.return_value.stdout = node_parallelism

    cpu_counts(context)

    return context, capsys.readouterr().out


def _count(report, label):
    match = re.search(rf"^{re.escape(label)}: (\S+)$", report, re.MULTILINE)
    assert match, f"{label} missing from:\n{report}"
    return match.group(1)


def test_it_reports_the_host_counts_that_size_python_workers(mocker, capsys):
    _, report = _report(mocker, capsys)

    for label in (
        "physical cores (psutil)",
        "logical CPUs (psutil)",
        "usable CPUs (os.process_cpu_count)",
    ):
        assert int(_count(report, label)) >= 1


def test_it_reports_the_parallelism_node_gives_playwright(mocker, capsys):
    context, report = _report(mocker, capsys, node_parallelism="12\n")

    assert _count(report, "available parallelism (Node)") == "12"
    assert "availableParallelism()" in context.run.call_args.args[0]


def test_an_unknown_physical_count_is_reported_as_unknown(mocker, capsys):
    mocker.patch("tasks.host.psutil.cpu_count", return_value=None)

    _, report = _report(mocker, capsys)

    assert _count(report, "physical cores (psutil)") == "unknown"


def test_the_logical_cpus_line_is_reported_even_when_node_fails(mocker, capsys):
    context = mocker.MagicMock(spec=Context)
    context.run.side_effect = RuntimeError("node is not installed")

    with pytest.raises(RuntimeError):
        cpu_counts(context)

    assert LOGICAL_CPUS_LINE.search(capsys.readouterr().out) is not None


def test_the_cpu_count_report_needs_only_what_mise_installs():
    assert "deps:install:python" not in task_graph().closure(HOST_TASK)


def _build_group_packages() -> set[str]:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())
    return {
        re.match(r"[A-Za-z0-9_.-]+", requirement)[0].lower()
        for requirement in pyproject["dependency-groups"]["build"]
    }


def test_what_mise_installs_is_enough_to_run_the_cpu_count_report():
    mise = tomllib.loads((REPO_ROOT / "mise.toml").read_text())

    assert "--only-group build" in mise["hooks"]["postinstall"]
    assert {"invoke", "psutil"} <= _build_group_packages()


def test_the_logical_cpus_line_meets_the_contract(mocker, capsys):
    mocker.patch(
        "tasks.host.psutil.cpu_count",
        side_effect=lambda logical=True: 7 if logical else 3,
    )
    mocker.patch("tasks.host.os.process_cpu_count", return_value=5)

    _, report = _report(mocker, capsys)

    match = LOGICAL_CPUS_LINE.search(report)
    assert match is not None, report
    assert match["count"] == "7"


def test_the_shell_form_meets_the_contract_with_the_same_count():
    output = subprocess.run(
        ["bash", "-c", SHELL_FORM], capture_output=True, text=True, check=True
    ).stdout

    match = LOGICAL_CPUS_LINE.fullmatch(output.strip())
    assert match is not None, output
    assert int(match["count"]) == psutil.cpu_count()
