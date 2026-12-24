import dataclasses
import re
import tomllib
from collections.abc import Iterator, Mapping, Sequence
from enum import Enum, StrEnum, unique
from pathlib import Path

import pathspec

from tasks.ci_experiment.job_token import (
    JOB_TOKEN,
    MISE_TOKEN_VARIABLE,
    exports_a_token_off_main,
    hands_mise_the_job_token,
    normalised,
)
from tasks.ci_experiment.workflow import CHECKOUT_ACTION, MISE_ACTION, Step
from tests.unit.tasks.workflow_model import github_env_writes

TOKEN_EXPORTS_AUDITED_AT = "e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"
TOKEN_EXPORTS_AUDITED_WITH_MISE = frozenset({"2026.10.8"})
MISE_CONFIG_PATTERNS = (
    "mise*.toml",
    ".mise*.toml",
    ".config/mise.toml",
    ".config/mise.*.toml",
    ".config/mise/*.toml",
    ".config/mise/conf.d/*.toml",
    "mise/config.toml",
    "mise/config.*.toml",
    "mise/conf.d/*.toml",
    ".mise/config.toml",
    ".mise/config.*.toml",
)
_ENV_LOADING_DIRECTIVES = ("source", "file")
_DECLINES_CREDENTIALS = "false"


@unique
class Rule(StrEnum):
    JOB_TOKEN_NOT_HANDED_TO_MISE = (
        "a mise-action step does not pass the job token explicitly"
    )
    JOB_TOKEN_READABLE_OFF_MAIN = (
        "a step after mise-action can read mise's exported copy of the job "
        "token off main without having been handed it, or passes the token "
        "on to later steps"
    )
    EXPORTED_COPY_WITHDRAWN_ON_MAIN = (
        "a step withdraws mise-action's exported copy of the job token on main"
    )
    JOB_TOKEN_LEFT_IN_GIT_CONFIG_OFF_MAIN = (
        "a checkout leaves the job token in git's config off main, where "
        "every later step of its job can read it"
    )
    MISE_ACTION_NOT_AUDITED = (
        "a mise-action step uses a ref whose token exports were not audited"
    )


@dataclasses.dataclass(frozen=True)
class Finding:
    rule: Rule
    job: str
    step: str


class Reach(Enum):
    RUNS = "runs"
    MAY_RUN = "may run"
    SKIPPED = "skipped"


_EXPRESSION_WRAPPER = re.compile(r"^\$\{\{(?P<expression>.*)\}\}$", re.DOTALL)
_UNARY_NOT = re.compile(r"!(?!=)")
_STATUS_CHECK = re.compile(
    r"\b(?P<function>always|success|failure|cancelled)\(\s*\)", re.IGNORECASE
)
_COPY_ASSIGNMENT = re.compile(
    rf"\b{MISE_TOKEN_VARIABLE}=(?P<value>\"[^\"]*\"|'[^']*'|\S*)"
)
_SHELL_VARIABLE = re.compile(r"^\$\{?(?P<name>[A-Za-z_][A-Za-z0-9_]*)\}?$")
_EXPANSION_OF_THE_COPY = re.compile(rf"\$\{{?{MISE_TOKEN_VARIABLE}\b\}}?")
_REF_COMPARISON = re.compile(
    r"^github\.ref\s*(?P<operator>==|!=)\s*'refs/heads/main'$"
)


@dataclasses.dataclass(frozen=True)
class Run:
    on_main: bool
    install_succeeded: bool

    def reaches(self, step: Step) -> Reach:
        condition = _with_status_checks_spelt_canonically(
            _unwrapped(step.condition)
        )
        if "||" in condition or _UNARY_NOT.search(condition):
            return Reach.MAY_RUN
        terms = [term.strip() for term in condition.split("&&") if term.strip()]
        if not _STATUS_CHECK.search(condition):
            terms.append("success()")
        return _conjunction(self._value_of(term) for term in terms)

    def _value_of(self, term: str) -> Reach:
        succeeded = self.install_succeeded
        match term:
            case "always()":
                return Reach.RUNS
            case "success()":
                return Reach.RUNS if succeeded else Reach.SKIPPED
            case "failure()":
                return Reach.SKIPPED if succeeded else Reach.RUNS
            case "cancelled()":
                return Reach.SKIPPED if succeeded else Reach.MAY_RUN
        if comparison := _REF_COMPARISON.match(term):
            runs_here = (comparison["operator"] == "==") == self.on_main
            return Reach.RUNS if runs_here else Reach.SKIPPED
        return Reach.MAY_RUN


def _unwrapped(condition: object) -> str:
    text = "" if condition is None else str(condition).strip()
    if wrapped := _EXPRESSION_WRAPPER.match(text):
        text = wrapped["expression"].strip()
    return " ".join(text.split())


def _with_status_checks_spelt_canonically(condition: str) -> str:
    return _STATUS_CHECK.sub(
        lambda check: f"{check['function'].lower()}()", condition
    )


def _conjunction(values: Iterator[Reach]) -> Reach:
    reached = set(values)
    if Reach.SKIPPED in reached:
        return Reach.SKIPPED
    if Reach.MAY_RUN in reached:
        return Reach.MAY_RUN
    return Reach.RUNS


OFF_MAIN_AFTER_AN_INSTALL = Run(on_main=False, install_succeeded=True)
OFF_MAIN_AFTER_A_FAILED_INSTALL = Run(on_main=False, install_succeeded=False)
ON_MAIN_AFTER_AN_INSTALL = Run(on_main=True, install_succeeded=True)
ON_MAIN_AFTER_A_FAILED_INSTALL = Run(on_main=True, install_succeeded=False)


OFF_MAIN_RUNS = (OFF_MAIN_AFTER_AN_INSTALL, OFF_MAIN_AFTER_A_FAILED_INSTALL)
ON_MAIN_RUNS = (ON_MAIN_AFTER_AN_INSTALL, ON_MAIN_AFTER_A_FAILED_INSTALL)


@dataclasses.dataclass(frozen=True)
class MiseInstall:
    job: str
    steps: Sequence[Step]
    index: int
    inherited_environment: Mapping

    @property
    def step(self) -> Step:
        return self.steps[self.index]

    @property
    def is_audited(self) -> bool:
        return (
            self.step.ref == TOKEN_EXPORTS_AUDITED_AT
            and self.step.inputs.get("version")
            in TOKEN_EXPORTS_AUDITED_WITH_MISE
        )

    @property
    def is_handed_the_job_token(self) -> bool:
        return hands_mise_the_job_token(self.step)

    @property
    def inherits_a_job_token(self) -> bool:
        return bool(self.inherited_environment.get(MISE_TOKEN_VARIABLE))

    def later_steps(self) -> Iterator[tuple[int, Step]]:
        for index in range(self.index + 1, len(self.steps)):
            step = self.steps[index]
            if step.action == MISE_ACTION:
                return
            yield index, step

    def first_exposure(self, run: Run) -> tuple[int, Step] | None:
        copy_exported = exports_a_token_off_main(self.step)
        for index, step in self.later_steps():
            reach = run.reaches(step)
            if reach is Reach.SKIPPED:
                continue
            token_within_reach = copy_exported or self.inherits_a_job_token
            if is_exposed(step, token_within_reach=token_within_reach):
                return index, step
            if reach is Reach.RUNS and writes_an_empty_copy(step):
                copy_exported = False
        return None

    def withdrawals_on_main(self) -> Iterator[Step]:
        for _, step in self.later_steps():
            reached = {run.reaches(step) for run in ON_MAIN_RUNS}
            if reached != {Reach.SKIPPED} and may_write_an_empty_copy(step):
                yield step

    def finding(self, rule: Rule, step: Step | None = None) -> Finding:
        return Finding(rule, self.job, (step or self.step).name)


def _own_token(step: Step) -> object:
    return (step.definition.get("env") or {}).get(MISE_TOKEN_VARIABLE)


def _is_handed_its_own_token(step: Step) -> bool:
    return normalised(_own_token(step)) == JOB_TOKEN


def is_exposed(step: Step, *, token_within_reach: bool) -> bool:
    return (
        reads_the_exported_copy(step, token_within_reach=token_within_reach)
        or re_exports_the_token(step)
        or passes_its_own_token_on(step)
    )


def reads_the_exported_copy(step: Step, *, token_within_reach: bool) -> bool:
    return (
        token_within_reach
        and _own_token(step) != ""
        and not _is_handed_its_own_token(step)
    )


def _mentions_the_copy_and_github_env(step: Step) -> bool:
    return (
        MISE_TOKEN_VARIABLE in step.run_text and "GITHUB_ENV" in step.run_text
    )


def re_exports_the_token(step: Step) -> bool:
    writes = github_env_writes(step.definition)
    if MISE_TOKEN_VARIABLE in writes:
        return writes[MISE_TOKEN_VARIABLE] != ""
    return _mentions_the_copy_and_github_env(step)


def passes_its_own_token_on(step: Step) -> bool:
    return _is_handed_its_own_token(step) and (
        step.uses is not None
        or "GITHUB_ENV" in step.run_text
        or "GITHUB_OUTPUT" in step.run_text
    )


def writes_an_empty_copy(step: Step) -> bool:
    return github_env_writes(step.definition).get(MISE_TOKEN_VARIABLE) == ""


def may_write_an_empty_copy(step: Step) -> bool:
    writes = github_env_writes(step.definition)
    environment = step.definition.get("env") or {}
    if MISE_TOKEN_VARIABLE in writes:
        return _may_be_empty(writes[MISE_TOKEN_VARIABLE], environment)
    values = [
        assignment["value"].strip("\"'")
        for assignment in _COPY_ASSIGNMENT.finditer(step.run_text)
    ]
    return _names_the_copy_beyond_reading_it(step) and not (
        values
        and not any(_may_be_empty(value, environment) for value in values)
    )


def _may_be_empty(value: str, environment: Mapping) -> bool:
    variable = _SHELL_VARIABLE.match(value)
    if variable is None:
        return value == ""
    name = variable["name"]
    return name != MISE_TOKEN_VARIABLE and not environment.get(name)


def _names_the_copy_beyond_reading_it(step: Step) -> bool:
    beyond_reading = _EXPANSION_OF_THE_COPY.sub("", step.run_text)
    return MISE_TOKEN_VARIABLE in beyond_reading and "GITHUB_ENV" in (
        beyond_reading
    )


def _mise_installs(workflow: Mapping) -> Iterator[MiseInstall]:
    for name, job in (workflow.get("jobs") or {}).items():
        steps = tuple(Step(step) for step in job.get("steps") or [])
        inherited = {**(workflow.get("env") or {}), **(job.get("env") or {})}
        for index, step in enumerate(steps):
            if step.action == MISE_ACTION:
                yield MiseInstall(name, steps, index, inherited)


def job_token_findings(workflow: Mapping) -> list[Finding]:
    return [
        *(
            finding
            for install in _mise_installs(workflow)
            for finding in _install_findings(install)
        ),
        *_checkouts_leaving_the_job_token_in_git_config(workflow),
    ]


def persists_credentials(checkout: Step) -> bool:
    declared = checkout.inputs.get("persist-credentials", True)
    return str(declared).strip().lower() != _DECLINES_CREDENTIALS


def _checkouts_leaving_the_job_token_in_git_config(
    workflow: Mapping,
) -> Iterator[Finding]:
    for name, job in (workflow.get("jobs") or {}).items():
        steps = tuple(Step(step) for step in job.get("steps") or [])
        for index, step in enumerate(steps):
            if (
                step.action == CHECKOUT_ACTION
                and persists_credentials(step)
                and index + 1 < len(steps)
                and any(
                    run.reaches(step) is not Reach.SKIPPED
                    for run in OFF_MAIN_RUNS
                )
            ):
                yield Finding(
                    Rule.JOB_TOKEN_LEFT_IN_GIT_CONFIG_OFF_MAIN, name, step.name
                )


def _install_findings(install: MiseInstall) -> Iterator[Finding]:
    if not install.is_audited:
        yield install.finding(Rule.MISE_ACTION_NOT_AUDITED)
    if not install.is_handed_the_job_token:
        yield install.finding(Rule.JOB_TOKEN_NOT_HANDED_TO_MISE)
    exposures = [
        exposure
        for run in OFF_MAIN_RUNS
        if (exposure := install.first_exposure(run)) is not None
    ]
    if exposures:
        _, earliest = min(exposures, key=lambda exposure: exposure[0])
        yield install.finding(Rule.JOB_TOKEN_READABLE_OFF_MAIN, earliest)
    for withdrawal in install.withdrawals_on_main():
        yield install.finding(Rule.EXPORTED_COPY_WITHDRAWN_ON_MAIN, withdrawal)


def mise_configs_re_exporting_the_job_token(root: Path) -> list[Path]:
    return [
        config
        for config in _mise_configs_not_ignored(root)
        if _re_exports_the_job_token(config.read_text())
    ]


def _mise_configs_not_ignored(root: Path) -> list[Path]:
    gitignore = root / ".gitignore"
    ignored = pathspec.GitIgnoreSpec.from_lines(
        gitignore.read_text().splitlines() if gitignore.is_file() else []
    )
    return sorted(
        {
            config
            for pattern in MISE_CONFIG_PATTERNS
            for config in root.glob(pattern)
            if config.is_file()
            and not ignored.match_file(config.relative_to(root).as_posix())
        }
    )


def _re_exports_the_job_token(text: str) -> bool:
    if "GITHUB_TOKEN" in text:
        return True
    environment = tomllib.loads(text).get("env") or {}
    tables = environment if isinstance(environment, list) else [environment]
    return any(
        directive in (table.get("_") or {})
        for table in tables
        for directive in _ENV_LOADING_DIRECTIVES
    )
