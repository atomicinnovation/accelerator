from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import Enum


class Outcome(Enum):
    ALLOWED = "allowed"
    SILENT = "silent"


class Absent(Enum):
    FIELD = "absent"


ABSENT = Absent.FIELD


class FromCommand(Enum):
    TOOL_INPUT = "from command"


FROM_COMMAND = FromCommand.TOOL_INPUT


@dataclass(frozen=True)
class Script:
    path: str
    executable: bool = False


@dataclass(frozen=True)
class Invocation:
    command: object = "python3 {root}/s/scripts/a.py"
    cwd: object = "{project}"
    tool_name: object = "Bash"
    tool_input: object = FROM_COMMAND
    stdin: str | None = None
    environment: Mapping[str, str | None] = field(default_factory=dict)
    extra_arguments: tuple[str, ...] = ()

    def payload(self) -> str | dict:
        if self.stdin is not None:
            return self.stdin
        document = {
            "tool_name": self.tool_name,
            "tool_input": self._tool_input(),
            "cwd": self.cwd,
        }
        return {
            key: value for key, value in document.items() if value is not ABSENT
        }

    def _tool_input(self) -> object:
        if self.tool_input is not FROM_COMMAND:
            return self.tool_input
        if self.command is ABSENT:
            return {}
        return {"command": self.command}


@dataclass(frozen=True)
class Change:
    field: str
    value: object

    def applied_to(self, invocation: Invocation) -> Invocation:
        return replace(invocation, **{self.field: self.value})


@dataclass(frozen=True)
class GateCase:
    name: str
    layout: tuple[Script, ...]
    baseline: Invocation
    expect: Outcome
    change: Change | None = None

    @property
    def invocation(self) -> Invocation:
        if self.change is None:
            return self.baseline
        return self.change.applied_to(self.baseline)


ALLOWED_BASELINE = GateCase(
    name="python3 runs a skill's own script",
    layout=(Script("{root}/s/scripts/a.py"),),
    baseline=Invocation(),
    expect=Outcome.ALLOWED,
)


def refused(name: str, change: Change) -> GateCase:
    return replace(
        ALLOWED_BASELINE, name=name, change=change, expect=Outcome.SILENT
    )


OTHER_SKILLS_ROOT = "{other_project}/.claude/skills"


MALFORMED_INPUT = (
    refused(
        "stdin is not JSON", Change("stdin", "python3 {root}/s/scripts/a.py")
    ),
    refused("stdin is empty", Change("stdin", "")),
    refused("stdin is a JSON array", Change("stdin", "[]")),
    refused(
        "stdin is a JSON string",
        Change("stdin", '"python3 {root}/s/scripts/a.py"'),
    ),
    refused("tool_name is missing", Change("tool_name", ABSENT)),
    refused("tool_name is not a string", Change("tool_name", ["Bash"])),
    refused("tool_name is Read", Change("tool_name", "Read")),
    refused("tool_input is missing", Change("tool_input", ABSENT)),
    refused(
        "tool_input is a string",
        Change("tool_input", "python3 {root}/s/scripts/a.py"),
    ),
    refused(
        "tool_input is a list",
        Change("tool_input", ["python3 {root}/s/scripts/a.py"]),
    ),
    refused("command is missing", Change("command", ABSENT)),
    refused(
        "command is not a string",
        Change("command", ["python3", "{root}/s/scripts/a.py"]),
    ),
    refused("cwd is missing", Change("cwd", ABSENT)),
    refused("cwd is not a string", Change("cwd", ["{project}"])),
    refused("cwd is empty", Change("cwd", "")),
    refused("cwd is relative", Change("cwd", ".")),
    refused(
        "CLAUDE_PROJECT_DIR is unset",
        Change("environment", {"CLAUDE_PROJECT_DIR": None}),
    ),
    refused(
        "CLAUDE_PROJECT_DIR is empty",
        Change("environment", {"CLAUDE_PROJECT_DIR": ""}),
    ),
    refused(
        "CLAUDE_PROJECT_DIR is relative to the gate's own directory",
        Change("environment", {"CLAUDE_PROJECT_DIR": "../project"}),
    ),
    refused(
        "CLAUDE_PROJECT_DIR names a directory that does not exist",
        Change("environment", {"CLAUDE_PROJECT_DIR": "{project}/missing/.."}),
    ),
    GateCase(
        name="an extra argument naming another skills root",
        layout=(
            Script("{root}/s/scripts/a.py"),
            Script(OTHER_SKILLS_ROOT + "/s/scripts/a.py"),
        ),
        baseline=Invocation(extra_arguments=(OTHER_SKILLS_ROOT,)),
        expect=Outcome.ALLOWED,
    ),
    GateCase(
        name="an extra argument does not widen the skills root",
        layout=(Script(OTHER_SKILLS_ROOT + "/s/scripts/a.py"),),
        baseline=Invocation(
            command="python3 " + OTHER_SKILLS_ROOT + "/s/scripts/a.py",
            environment={"CLAUDE_PROJECT_DIR": "{other_project}"},
            extra_arguments=(OTHER_SKILLS_ROOT,),
        ),
        change=Change("environment", {}),
        expect=Outcome.SILENT,
    ),
)


PLAIN_BASELINE = replace(
    ALLOWED_BASELINE,
    baseline=Invocation(command="python3 {root}/s/scripts/a.py x"),
)


def refused_command(name: str, command: str) -> GateCase:
    return replace(
        PLAIN_BASELINE,
        name=name,
        change=Change("command", command),
        expect=Outcome.SILENT,
    )


SHELL_SYNTAX = {
    ";": "a command separator ;",
    "|": "a pipe",
    "&": "a background &",
    "&&": "an and-list",
    "||": "an or-list",
    "$": "a parameter substitution",
    "`": "a backtick substitution",
    ">": "an output redirection",
    "<": "an input redirection",
    "(": "an opening parenthesis",
    ")": "a closing parenthesis",
    "{": "an opening brace",
    "}": "a closing brace",
    "\\": "a backslash",
    "\n": "a newline",
    "\r": "a carriage return",
    "\0": "a NUL",
    "*": "a glob star",
    "?": "a glob question mark",
    "[": "an opening glob bracket",
    "]": "a closing glob bracket",
    "~": "a tilde",
    "#": "a zsh extended glob #",
    "^": "a zsh extended glob ^",
}


def shell_syntax_cases(syntax: str, name: str) -> tuple[GateCase, ...]:
    return (
        refused_command(
            f"{name} as a bare word",
            f"python3 {{root}}/s/scripts/a.py x {syntax}",
        ),
        refused_command(
            f"{name} in single quotes",
            f"python3 {{root}}/s/scripts/a.py 'x{syntax}'",
        ),
        refused_command(
            f"{name} in double quotes",
            f'python3 {{root}}/s/scripts/a.py "x{syntax}"',
        ),
    )


PLAIN_COMMAND = (
    *(
        case
        for syntax, name in SHELL_SYNTAX.items()
        for case in shell_syntax_cases(syntax, name)
    ),
    refused(
        "a trailing comment",
        Change("command", "python3 {root}/s/scripts/a.py # note"),
    ),
    refused_command(
        "an unterminated single quote", "python3 {root}/s/scripts/a.py 'x"
    ),
    refused_command(
        "an unterminated double quote", 'python3 {root}/s/scripts/a.py "x'
    ),
    refused_command("an empty program word", "'' {root}/s/scripts/a.py x"),
    refused_command("a command of only spaces", "   "),
    refused_command(
        "a leading environment assignment",
        "FOO=1 python3 {root}/s/scripts/a.py x",
    ),
    refused_command(
        "a leading environment assignment before a script run directly",
        "NODE_OPTIONS=--require=x {root}/s/scripts/a.py x",
    ),
    refused_command(
        "a bare word starting with =",
        "python3 {root}/s/scripts/a.py x =python3",
    ),
    refused_command(
        "a quoted word starting with =", "python3 {root}/s/scripts/a.py '=x'"
    ),
)


def allowed(name: str, layout: tuple[Script, ...], command: str) -> GateCase:
    return GateCase(
        name=name,
        layout=layout,
        baseline=Invocation(command=command),
        expect=Outcome.ALLOWED,
    )


def refused_from(baseline: GateCase, name: str, change: Change) -> GateCase:
    return replace(baseline, name=name, change=change, expect=Outcome.SILENT)


NODE_BASELINE = allowed(
    "node runs a skill's own script",
    (Script("{root}/s/scripts/a.js"),),
    "node {root}/s/scripts/a.js",
)


DIRECT_LAYOUT = (
    Script("{root}/s/bin/a", executable=True),
    Script("{root}/s/bin/b"),
)


DIRECT_BASELINE = allowed(
    "a skill's own executable runs directly", DIRECT_LAYOUT, "{root}/s/bin/a"
)


RUN_FORMS = (
    allowed(
        "python3 runs a skill's own script with arguments",
        (Script("{root}/s/scripts/a.py"),),
        "python3 {root}/s/scripts/a.py x y",
    ),
    NODE_BASELINE,
    allowed(
        "node runs a script in a skill's bin folder",
        (Script("{root}/s/bin/a.js"),),
        "node {root}/s/bin/a.js",
    ),
    allowed(
        "node runs a script in a skill's tools folder",
        (Script("{root}/s/tools/a.js"),),
        "node {root}/s/tools/a.js",
    ),
    *(
        allowed(
            f"an executable in a skill's {folder} folder runs directly",
            (Script(f"{{root}}/s/{folder}/a", executable=True),),
            f"{{root}}/s/{folder}/a",
        )
        for folder in ("scripts", "bin", "tools")
    ),
    allowed(
        "a quoted concatenation that spells python3",
        (Script("{root}/s/scripts/a.py"),),
        "'pyth''on3' {root}/s/scripts/a.py",
    ),
    *(
        refused(
            f"python3 {option} before the script",
            Change("command", f"python3 {option} {{root}}/s/scripts/a.py"),
        )
        for option in ("-c", "-m", "'-c'", "-I")
    ),
    *(
        refused_from(
            NODE_BASELINE,
            f"node {option} before the script",
            Change("command", f"node {option} {{root}}/s/scripts/a.js"),
        )
        for option in ("-e", "--test", "--require x")
    ),
    *(
        refused(
            f"the interpreter spelt {spelling}",
            Change("command", f"{spelling} {{root}}/s/scripts/a.py"),
        )
        for spelling in ("/usr/bin/python3", "python3.12", "python")
    ),
    refused("python3 alone", Change("command", "python3")),
    refused_from(NODE_BASELINE, "node alone", Change("command", "node")),
    DIRECT_BASELINE,
    refused_from(
        DIRECT_BASELINE,
        "a file without the executable bit run directly",
        Change("command", "{root}/s/bin/b"),
    ),
)


SPACED_SKILLS_ROOT = "{spaced_project}/.claude/skills"


SKILL_SCRIPT_RUN = (
    ALLOWED_BASELINE,
    GateCase(
        name="a quoted script path with a space",
        layout=(Script(SPACED_SKILLS_ROOT + "/s/scripts/a.py"),),
        baseline=Invocation(
            command=f"python3 '{SPACED_SKILLS_ROOT}/s/scripts/a.py'",
            environment={"CLAUDE_PROJECT_DIR": "{spaced_project}"},
        ),
        expect=Outcome.ALLOWED,
    ),
    *RUN_FORMS,
)


GROUPS: dict[str, tuple[GateCase, ...]] = {
    "malformed_input": MALFORMED_INPUT,
    "plain_command": PLAIN_COMMAND,
    "skill_script_run": SKILL_SCRIPT_RUN,
}
