import itertools
import shlex
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.generator import experiment_workflow
from tasks.ci_experiment.run_plan import (
    EXPERIMENT_WORKFLOW_FILE,
    RepetitionRange,
)
from tasks.ci_experiment.workflow import Workflow
from tasks.shared.paths import REPO_ROOT

WORKFLOWS = REPO_ROOT / ".github/workflows"
CONTINUING = "--continue-on-error"
CONTINUING_SHORT = "c"
RUNNING_TASKS = {"run", "r"}
END_OF_AN_INVOCATION = {"--", ";", "&&", "||", "|", "&", "(", ")", "\n"}


def _words(command: str) -> list[str]:
    words: list[str] = []
    for line in command.replace("\\\n", " ").splitlines():
        lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        try:
            words.extend(lexer)
        except ValueError:
            words.extend(line.split())
        words.append("\n")
    return words


def _continues(word: str) -> bool:
    if word == CONTINUING or word.startswith(f"{CONTINUING}="):
        return True
    short = word.startswith("-") and not word.startswith("--")
    return short and CONTINUING_SHORT in word[1:].partition("=")[0]


def _continues_past_a_failed_task(command: str) -> bool:
    words = _words(command)
    for start, word in enumerate(words):
        if Path(word).name != "mise":
            continue
        invocation = list(
            itertools.takewhile(
                lambda word: word not in END_OF_AN_INVOCATION,
                words[start + 1 :],
            )
        )
        if RUNNING_TASKS & set(invocation) and any(map(_continues, invocation)):
            return True
    return False


def _pr_and_main_workflows() -> list[str]:
    return sorted(
        path.name
        for path in [*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]
        if path.name != EXPERIMENT_WORKFLOW_FILE
    )


def _load(name: str) -> Workflow:
    return Workflow.load((WORKFLOWS / name).read_text())


@pytest.mark.parametrize(
    "command",
    [
        "mise run -c lint",
        "mise run --continue-on-error lint",
        "mise run --continue-on-error=true lint",
        "mise r -c lint",
        "mise -C . run -c lint",
        "mise run -j 4 -c lint",
        "mise run -qc lint",
        "mise tasks run -c lint",
        "cd cli && mise run -c lint",
        "mise run \\\n  -c lint",
        "/usr/local/bin/mise run -c lint",
    ],
)
def test_a_mise_run_continuing_past_a_failed_task_is_found_however_spelt(
    command,
):
    assert _continues_past_a_failed_task(command)


@pytest.mark.parametrize(
    "command",
    [
        "mise run lint",
        "mise run lint -- -c",
        "mise exec -c 'echo hi'",
        "mise install",
        "echo -c && mise run lint",
        "mise run lint; grep -c x y",
        "mise run lint\ngrep -c x y",
    ],
)
def test_a_mise_run_stopping_at_the_first_failed_task_is_not_flagged(command):
    assert not _continues_past_a_failed_task(command)


def test_every_workflow_but_the_experiments_is_checked():
    assert set(_pr_and_main_workflows()) >= {
        "main.yml",
        "runtime-pin-guard.yml",
    }


@pytest.mark.parametrize("name", _pr_and_main_workflows())
def test_no_pr_or_main_job_continues_past_a_failed_task(name):
    continuing = [
        (job.id, step.name)
        for job, step in _load(name).all_steps()
        if _continues_past_a_failed_task(step.run_text)
    ]

    assert continuing == []


def test_the_experiment_built_from_main_continues_past_a_failed_task():
    experiment = experiment_workflow(
        _load("main.yml"),
        ExperimentDesign(
            branch=ExperimentBranch("probe", Arm.BASELINE, 1),
            job_id="test-integration",
            oses=("ubuntu-latest",),
            repetitions=RepetitionRange(1, 1),
            max_parallel=1,
            timeout_minutes=None,
            cache_policy=CachePolicy.RESTORE_ONLY,
        ),
    )

    task_step = next(
        step
        for job, step in experiment.all_steps()
        if job.id == "test-integration" and step.name == "Run integration tests"
    )
    assert _continues_past_a_failed_task(task_step.run_text)
