import re
import shlex
from collections.abc import Iterator, Mapping

from tasks.ci_experiment.job_token import MISE_TOKEN_VARIABLE
from tasks.ci_experiment.workflow import Job, Step, Workflow
from tests.unit.tasks.workflow_model import variables_set_by

IDENTITY_SCOPE = "id-token"
PLAIN_SHELL_COMMANDS = frozenset({"[", "cat", "echo", "getconf"})
READABLE_SHELLS = (None, "bash")
MISE_SETTING_PREFIX = "MISE_"

_KEYWORDS_BEFORE_A_COMMAND = frozenset(
    {"!", "{", "}", "do", "done", "elif", "else", "fi", "if", "then", "while"}
)
_INNERMOST_SUBSTITUTION = re.compile(r"\$\(([^()]*)\)")
_LINE_CONTINUATION = "\\\n"
_OPERATOR_CHARACTERS = "\n;&|()<>"
_REDIRECTION_CHARACTERS = frozenset("<>")


class UnreadableCommandsError(ValueError):
    pass


def identity_findings(workflows: Mapping[str, Workflow]) -> list[str]:
    return [
        f"{file_name} {job.id}{finding}"
        for file_name, workflow in workflows.items()
        for job in workflow.jobs.values()
        if job.effective_permissions.writes(IDENTITY_SCOPE)
        for finding in _job_findings(workflow, job)
    ]


def _job_findings(workflow: Workflow, job: Job) -> Iterator[str]:
    for setting in _settings_that_redirect_steps(workflow.document):
        yield f": its workflow sets {setting}"
    for setting in _settings_that_redirect_steps(job.definition):
        yield f": sets {setting}"
    for step in job.steps:
        for finding in _step_findings(step):
            yield f", {step.name!r}: {finding}"


def _settings_that_redirect_steps(
    definition: Mapping[str, object],
) -> Iterator[str]:
    for key in ("defaults", "working-directory"):
        if key in definition:
            yield key
    for name in sorted(variables_set_by(definition)):
        if name.startswith(MISE_SETTING_PREFIX) and name != MISE_TOKEN_VARIABLE:
            yield name


def _step_findings(step: Step) -> Iterator[str]:
    for setting in _settings_that_redirect_steps(step.definition):
        yield f"sets {setting}"
    try:
        for command in _commands_of(step):
            if not (_starts_through_mise(command) or _is_plain_shell(command)):
                yield f"{' '.join(command)!r} starts outside mise"
    except UnreadableCommandsError:
        yield "its commands cannot be read"


def _starts_through_mise(command: list[str]) -> bool:
    match command:
        case ["mise", "run", task, *_]:
            return not task.startswith("-")
        case ["mise", "exec", "--", _, *_]:
            return True
    return False


def _is_plain_shell(command: list[str]) -> bool:
    return command[0] in PLAIN_SHELL_COMMANDS


def _commands_of(step: Step) -> list[list[str]]:
    if step.definition.get("shell") not in READABLE_SHELLS:
        raise UnreadableCommandsError
    script = step.run_text.replace(_LINE_CONTINUATION, " ")
    if "`" in script:
        raise UnreadableCommandsError
    commands: list[list[str]] = []
    while substitution := _INNERMOST_SUBSTITUTION.search(script):
        commands.extend(_commands_in(substitution[1]))
        script = (
            f"{script[: substitution.start()]}SUBSTITUTED"
            f"{script[substitution.end() :]}"
        )
    if "$(" in script:
        raise UnreadableCommandsError
    return [*commands, *_commands_in(script)]


def _commands_in(script: str) -> Iterator[list[str]]:
    command: list[str] = []
    words = iter(_words_of(script))
    for word in words:
        if set(word) <= set(_OPERATOR_CHARACTERS):
            if set(word) & _REDIRECTION_CHARACTERS and "(" not in word:
                next(words, None)
                continue
            if command:
                yield command
            command = []
        elif command or word not in _KEYWORDS_BEFORE_A_COMMAND:
            command.append(word)
    if command:
        yield command


def _words_of(script: str) -> list[str]:
    lexer = shlex.shlex(
        script, posix=True, punctuation_chars=_OPERATOR_CHARACTERS
    )
    lexer.whitespace = " \t"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError as error:
        raise UnreadableCommandsError from error
