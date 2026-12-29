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
class Link:
    path: str
    target: str


@dataclass(frozen=True)
class HardLink:
    path: str
    target: str


@dataclass(frozen=True)
class Directory:
    path: str


@dataclass(frozen=True)
class Unsearchable:
    path: str


class Precondition(Enum):
    NOT_ROOT = "search permission is not enforced for root"
    CASE_INSENSITIVE = "the filesystem is case-sensitive"
    FIRMLINKED = "no firmlinked data volume"


Step = Script | Link | HardLink | Directory | Unsearchable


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
    layout: tuple[Step, ...]
    baseline: Invocation
    expect: Outcome
    change: Change | None = None
    precondition: Precondition | None = None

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
    refused("HOME is unset", Change("environment", {"HOME": None})),
    refused("HOME is empty", Change("environment", {"HOME": ""})),
    refused("HOME is relative", Change("environment", {"HOME": "home"})),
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


def allowed(name: str, layout: tuple[Step, ...], command: str) -> GateCase:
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


def refused_script(
    name: str, layout: tuple[Step, ...], command: str
) -> GateCase:
    return replace(
        ALLOWED_BASELINE,
        name=name,
        layout=(*ALLOWED_BASELINE.layout, *layout),
        change=Change("command", command),
        expect=Outcome.SILENT,
    )


LINKED_SCRIPT_LAYOUT = (
    Script("{root}/t/scripts/a.py"),
    Link("{root}/s/scripts/a.py", "{root}/t/scripts/a.py"),
)


LINKED_SCRIPT_BASELINE = allowed(
    "a symlink in a gated folder to a script in another skill's gated folder",
    LINKED_SCRIPT_LAYOUT,
    "python3 {root}/s/scripts/a.py",
)


def project_and_script_spelling(project: str, script_project: str) -> GateCase:
    return GateCase(
        name=(
            f"CLAUDE_PROJECT_DIR spelt {project} "
            f"and the script spelt under {script_project}"
        ),
        layout=ALLOWED_BASELINE.layout,
        baseline=Invocation(
            command=f"python3 {script_project}/.claude/skills/s/scripts/a.py",
            environment={"CLAUDE_PROJECT_DIR": project},
        ),
        expect=Outcome.ALLOWED,
    )


SCRIPT_LOCATIONS = (
    allowed(
        "node runs the diagram kit through a sibling skill's folder",
        (
            Directory("{root}/draw-x"),
            Script("{root}/diagram-kit/bin/a.js"),
        ),
        "node {root}/draw-x/../diagram-kit/bin/a.js",
    ),
    LINKED_SCRIPT_BASELINE,
    *(
        project_and_script_spelling(project, script_project)
        for project in ("{project}", "{alias}")
        for script_project in ("{project}", "{alias}")
    ),
    GateCase(
        name="a relative script path",
        layout=ALLOWED_BASELINE.layout,
        baseline=Invocation(cwd="{root}/s"),
        change=Change("command", "python3 scripts/a.py"),
        expect=Outcome.SILENT,
    ),
    refused(
        "a relative script path that reaches the skills root from the gate's "
        "own directory",
        Change("command", "python3 ../project/.claude/skills/s/scripts/a.py"),
    ),
    refused_script(
        "traversal out of a skill folder",
        (Script("{project}/.claude/outside/a.py"),),
        "python3 {root}/s/scripts/../../../outside/a.py",
    ),
    refused_from(
        replace(
            LINKED_SCRIPT_BASELINE,
            layout=(
                *LINKED_SCRIPT_LAYOUT,
                Script("{project}/outside/b.py"),
                Link("{root}/s/scripts/b.py", "{project}/outside/b.py"),
            ),
        ),
        "a symlink in a gated folder to a script outside the skills root",
        Change("command", "python3 {root}/s/scripts/b.py"),
    ),
    refused_script(
        "a symlinked skill directory outside the skills root",
        (
            Script("{project}/elsewhere/u/scripts/a.py"),
            Link("{root}/u", "{project}/elsewhere/u"),
        ),
        "python3 {root}/u/scripts/a.py",
    ),
    refused_script(
        "a script nested below a gated folder",
        (Script("{root}/s/scripts/lib/a.py"),),
        "python3 {root}/s/scripts/lib/a.py",
    ),
    refused_script(
        "a script directly in a skill",
        (Script("{root}/s/a.py"),),
        "python3 {root}/s/a.py",
    ),
    refused_from(
        replace(
            NODE_BASELINE,
            layout=(*NODE_BASELINE.layout, Script("{root}/s/lib/a.js")),
        ),
        "a script in a skill folder that is not gated",
        Change("command", "node {root}/s/lib/a.js"),
    ),
    refused_script(
        "a script in a sibling of the skills root",
        (Script("{project}/.claude/skills-other/s/scripts/a.py"),),
        "python3 {project}/.claude/skills-other/s/scripts/a.py",
    ),
    refused_script(
        "a script outside the skills root",
        (Script("{project}/outside/a.py"),),
        "python3 {project}/outside/a.py",
    ),
    refused_script(
        "a script under a nested checkout's skills root",
        (Script("{project}/workspaces/w/.claude/skills/s/scripts/a.py"),),
        "python3 {project}/workspaces/w/.claude/skills/s/scripts/a.py",
    ),
    refused_script(
        "a script under another project's skills root",
        (Script(OTHER_SKILLS_ROOT + "/s/scripts/a.py"),),
        "python3 " + OTHER_SKILLS_ROOT + "/s/scripts/a.py",
    ),
)


SCRIPT_FILES = (
    refused_script(
        "a directory run by python3",
        (Directory("{root}/s/scripts/d"),),
        "python3 {root}/s/scripts/d",
    ),
    refused_from(
        replace(
            NODE_BASELINE,
            layout=(*NODE_BASELINE.layout, Directory("{root}/s/scripts/d")),
        ),
        "a directory run by node",
        Change("command", "node {root}/s/scripts/d"),
    ),
    refused_from(
        replace(
            DIRECT_BASELINE,
            layout=(*DIRECT_BASELINE.layout, Directory("{root}/s/bin/d")),
        ),
        "a directory run directly",
        Change("command", "{root}/s/bin/d"),
    ),
    refused(
        "a script that does not exist",
        Change("command", "python3 {root}/s/scripts/missing.py"),
    ),
    replace(
        refused_script(
            "a script under a folder without search permission",
            (
                Script("{root}/u/scripts/a.py"),
                Unsearchable("{root}/u/scripts"),
            ),
            "python3 {root}/u/scripts/a.py",
        ),
        precondition=Precondition.NOT_ROOT,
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
    *SCRIPT_LOCATIONS,
    *SCRIPT_FILES,
)


def run_with(arguments: str) -> str:
    return f"python3 {{root}}/s/scripts/a.py {arguments}"


def allowed_arguments(
    name: str,
    arguments: str,
    layout: tuple[Step, ...] = ALLOWED_BASELINE.layout,
    environment: Mapping[str, str | None] | None = None,
) -> GateCase:
    return GateCase(
        name=name,
        layout=layout,
        baseline=Invocation(
            command=run_with(arguments), environment=environment or {}
        ),
        expect=Outcome.ALLOWED,
    )


def refused_arguments(
    baseline: GateCase, name: str, arguments: str
) -> GateCase:
    return refused_from(baseline, name, Change("command", run_with(arguments)))


OUTPUT_OUTSIDE = allowed_arguments(
    "an --out= path outside .claude", "--out={project}/meta/x.json"
)


RELATIVE_OUTPUT_OUTSIDE = allowed_arguments(
    "a relative output path that resolves outside .claude", "out/x.json"
)


TWO_EQUALS_OUTSIDE = allowed_arguments(
    "a word with two = naming a path outside .claude", "a=b={project}/meta/x"
)


def project_and_argument_spelling(
    project: str, argument_project: str
) -> GateCase:
    return refused_arguments(
        allowed_arguments(
            f"CLAUDE_PROJECT_DIR spelt {project} and an argument outside "
            f".claude spelt under {argument_project}",
            f"{argument_project}/meta/x",
            environment={"CLAUDE_PROJECT_DIR": project},
        ),
        f"CLAUDE_PROJECT_DIR spelt {project} and an argument inside .claude "
        f"spelt under {argument_project}",
        f"{argument_project}/.claude/x",
    )


CLAUDE_DIRECTORY_NAMED = (
    OUTPUT_OUTSIDE,
    RELATIVE_OUTPUT_OUTSIDE,
    allowed_arguments(
        "an option value and a list of numbers", "--pass 3 --chapters 1,2"
    ),
    allowed_arguments("a short option", "-v"),
    allowed_arguments(
        "a sibling of .claude whose name extends it",
        "--out={project}/.claude-backup/x",
    ),
    allowed_arguments(
        "a sibling of .claude that shares its prefix",
        "--out={project}/.claudex",
    ),
    TWO_EQUALS_OUTSIDE,
    refused_arguments(
        OUTPUT_OUTSIDE,
        "an absolute argument inside .claude",
        "{project}/.claude/skills/s/scripts/planted.py",
    ),
    refused_arguments(
        RELATIVE_OUTPUT_OUTSIDE,
        "a relative argument inside .claude",
        ".claude/x",
    ),
    refused_arguments(OUTPUT_OUTSIDE, ".claude itself", "{project}/.claude"),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "an --out= value inside .claude",
        "--out={project}/.claude/x",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a key= value inside .claude",
        "key={project}/.claude/x",
    ),
    refused_arguments(
        TWO_EQUALS_OUTSIDE,
        "a word with two = naming a path inside .claude",
        "a=b={project}/.claude/x",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a short option's attached path inside .claude",
        "-o{project}/.claude/x",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a clustered short option's attached path inside .claude",
        "-vo{project}/.claude/x",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a positional path inside .claude holding =",
        "{project}/.claude/skills/s/scripts/p=q.py",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a positional path inside .claude ending in a=/..",
        "{project}/.claude/skills/a=/..",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a .. path that climbs back into .claude",
        "--out={project}/meta/../.claude/x",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a case variant of .claude",
        "--out={project}/.CLAUDE/skills/s/scripts/planted.py",
    ),
    refused_arguments(
        OUTPUT_OUTSIDE,
        "a nested checkout's .claude",
        "{project}/workspaces/w/.claude/skills/s/scripts/planted.py",
    ),
    *(
        project_and_argument_spelling(project, argument_project)
        for project in ("{project}", "{alias}")
        for argument_project in ("{project}", "{alias}")
    ),
)


def outside_beside(
    name: str, *links: Link, arguments: str = "{project}/meta/x"
) -> GateCase:
    return allowed_arguments(
        name, arguments, layout=(*ALLOWED_BASELINE.layout, *links)
    )


LINK_TO_CLAUDE = Link("{project}/link", "{project}/.claude")


OUTSIDE_BESIDE_LINK_TO_CLAUDE = outside_beside(
    "an argument outside .claude beside a symlink to it", LINK_TO_CLAUDE
)


RELATIVE_ARGUMENT = allowed_arguments(
    "a relative argument resolved against cwd outside .claude", "planted.py"
)


OPTION_VALUE = allowed_arguments("an option value", "--pass 3")


CLAUDE_DIRECTORY_RESOLVED = (
    OUTSIDE_BESIDE_LINK_TO_CLAUDE,
    refused_arguments(
        OUTSIDE_BESIDE_LINK_TO_CLAUDE,
        "a path through a symlink to .claude",
        "{project}/link/x",
    ),
    refused_arguments(
        outside_beside(
            "a missing path outside .claude beside a symlink into it",
            Link("{project}/via", "{project}/.claude/skills/s"),
            arguments="{project}/meta/new/file",
        ),
        "a missing path under a symlinked parent inside .claude",
        "{project}/via/new/file",
    ),
    RELATIVE_ARGUMENT,
    refused_from(
        RELATIVE_ARGUMENT,
        "a relative argument with cwd in a skill folder",
        Change("cwd", "{root}/s/scripts"),
    ),
    OPTION_VALUE,
    refused_from(
        OPTION_VALUE,
        "an option value with cwd in a skill folder",
        Change("cwd", "{root}/s/scripts"),
    ),
    refused_arguments(
        outside_beside(
            "an argument outside .claude beside a dangling symlink",
            Link("{project}/dangling", "{project}/nowhere/.claude"),
        ),
        "a path through a dangling symlink to a .claude directory",
        "{project}/dangling/x",
    ),
)


CLAUDE_DIRECTORY_ELSEWHERE = allowed_arguments(
    "an argument outside a .claude that is a symlink elsewhere",
    "{project}/other/settings.json",
    layout=(
        Script("{project}/cfg/skills/s/scripts/a.py"),
        Link("{project}/.claude", "{project}/cfg"),
    ),
)


SKILLS_ROOT_ELSEWHERE = allowed_arguments(
    "an argument outside a skills root that is a symlink elsewhere",
    "{project}/elsewhere/x",
    layout=(
        Script("{project}/elsewhere/skills/s/scripts/a.py"),
        Directory("{project}/.claude"),
        Link("{root}", "{project}/elsewhere/skills"),
    ),
)


def skills_root_elsewhere_spelt(name: str, spelling: str) -> GateCase:
    return refused_arguments(
        SKILLS_ROOT_ELSEWHERE,
        name,
        f"{spelling}/elsewhere/skills/s/scripts/planted.py",
    )


BELOW_A_REGULAR_FILE = allowed_arguments(
    "a path below a regular file outside .claude",
    "{project}/out/a.txt/x",
    layout=(*ALLOWED_BASELINE.layout, Script("{project}/out/a.txt")),
)


PROTECTED_TREE_IDENTITY = (
    CLAUDE_DIRECTORY_ELSEWHERE,
    refused_arguments(
        CLAUDE_DIRECTORY_ELSEWHERE,
        "a path inside a .claude that is a symlink elsewhere",
        "{project}/cfg/settings.json",
    ),
    SKILLS_ROOT_ELSEWHERE,
    skills_root_elsewhere_spelt(
        "a path inside a skills root that is a symlink elsewhere", "{project}"
    ),
    skills_root_elsewhere_spelt(
        "a path inside a skills root elsewhere, through a linked alias",
        "{alias}",
    ),
    replace(
        skills_root_elsewhere_spelt(
            "a path inside a skills root elsewhere, spelt through the data "
            "volume's firmlink",
            "{data_volume}",
        ),
        precondition=Precondition.FIRMLINKED,
    ),
    BELOW_A_REGULAR_FILE,
    refused_arguments(
        outside_beside(
            "an argument outside .claude beside a symlink loop",
            Link("{project}/loop", "{project}/loop"),
        ),
        "a path through a symlink loop, which cannot be resolved or examined",
        "{project}/loop/x",
    ),
    replace(
        refused_arguments(
            outside_beside(
                "an argument outside .claude beside a symlink to .CLAUDE",
                Link("{project}/up", "{project}/.CLAUDE"),
            ),
            "a path through a symlink to a case variant of .claude",
            "{project}/up/x",
        ),
        precondition=Precondition.CASE_INSENSITIVE,
    ),
)


RELATIVE_OUT_OPTION = allowed_arguments(
    "a relative --out= value outside .claude", "--out=out/x"
)


LINKED_RELATIVE_OUT_OPTION = outside_beside(
    "a relative --out= value outside .claude beside a symlink to it",
    LINK_TO_CLAUDE,
    arguments="--out=out/x",
)


AT_PREFIXED_OUTSIDE = outside_beside(
    "an @-prefixed path outside .claude beside a symlink to it",
    LINK_TO_CLAUDE,
    arguments="@{project}/meta/x",
)


LIST_OUTSIDE = outside_beside(
    "a list of a path outside .claude and a word",
    LINK_TO_CLAUDE,
    arguments="--out={project}/out/x,b",
)


SPLIT_VALUES = {
    "--out=.claude/x": "the value after --out=",
    "key=.claude/x": "the value after key=",
    "a=.claude/x=b": "the value after the first =",
    "-o.claude/x": "a short option's attached value",
    "-vo.claude/x": "a clustered short option's attached value",
    "key:.claude/x": "the piece after :",
    "1,.claude/x": "the piece after ,",
    "k:.claude/x:b": "a middle : piece",
    "1,.claude/x,2": "a middle , piece",
    "a:.claude/x,b": "a piece between : and ,",
    "--out=.claude,x": "the leading list piece of the value after --out=",
    "--out=.claude:x": "the leading : piece of the value after --out=",
    "-o.claude,x": "the leading list piece of a short option's value",
}


CLAUDE_DIRECTORY_IN_A_VALUE = (
    RELATIVE_OUT_OPTION,
    *(
        refused_arguments(
            RELATIVE_OUT_OPTION, f"{value} names .claude in {name}", value
        )
        for value, name in SPLIT_VALUES.items()
    ),
    LINKED_RELATIVE_OUT_OPTION,
    refused_arguments(
        LINKED_RELATIVE_OUT_OPTION,
        "the value after --out= through a symlink to .claude",
        "--out=link/x",
    ),
    AT_PREFIXED_OUTSIDE,
    refused_arguments(
        AT_PREFIXED_OUTSIDE,
        "the suffix from the first / through a symlink to .claude",
        "@{project}/link/x",
    ),
    refused_arguments(
        OUTSIDE_BESIDE_LINK_TO_CLAUDE,
        "a clustered short option's path through a symlink to .claude",
        "-vo{project}/link/x",
    ),
    LIST_OUTSIDE,
    refused_arguments(
        LIST_OUTSIDE,
        "a leading list piece through a symlink to .claude",
        "link,b",
    ),
    refused_arguments(
        LIST_OUTSIDE,
        "the leading list piece of an --out= value through a symlink to "
        ".claude",
        "--out=link,b",
    ),
    refused_arguments(
        LIST_OUTSIDE,
        "the leading list piece of a short option's value through a symlink "
        "to .claude",
        "-olink,b",
    ),
)


PTH_LOOKALIKE = allowed_arguments(
    "an --out= path whose name only contains .pth",
    "--out={project}/out/x.pth.txt",
)


CUSTOMIZE_LOOKALIKE = allowed_arguments(
    "a path named customize.py", "{project}/out/customize.py"
)


CONFIG_OUTSIDE_GIT = allowed_arguments(
    "a config file outside .git", "{project}/meta/config"
)


CONFIG_TOML_OUTSIDE_JJ = allowed_arguments(
    "a config.toml outside .jj", "{project}/meta/config.toml"
)


CONFIGX_IN_GIT = allowed_arguments(
    "a file in .git whose name extends config", "{project}/.git/configx"
)


LINK_TO_GIT_CONFIG = outside_beside(
    "a config file outside .git beside a symlink to .git/config",
    Link("{project}/out/link", "{project}/.git/config"),
    arguments="{project}/meta/config",
)


PTH_LINK_TO_TEXT = allowed_arguments(
    "a text file beside a .pth symlink to a text file",
    "{project}/out/z.txt",
    layout=(
        *ALLOWED_BASELINE.layout,
        Script("{project}/out/y.txt"),
        Link("{project}/out/x.pth", "{project}/out/y.txt"),
    ),
)


LIST_OF_PATH_AND_WORD = allowed_arguments(
    "a list of an absolute path and a word", "--out={project}/out/x,b"
)


SELF_RUNNING_FILES = (
    PTH_LOOKALIKE,
    refused_arguments(
        PTH_LOOKALIKE, "a .pth file", "--out={project}/out/x.pth"
    ),
    refused_arguments(
        PTH_LOOKALIKE, "a .PTH file", "--out={project}/out/X.PTH"
    ),
    CUSTOMIZE_LOOKALIKE,
    *(
        refused_arguments(
            CUSTOMIZE_LOOKALIKE, f"a {name} file", f"{{project}}/out/{name}"
        )
        for name in ("sitecustomize.py", "usercustomize.py")
    ),
    CONFIG_OUTSIDE_GIT,
    CONFIG_TOML_OUTSIDE_JJ,
    refused_arguments(
        CONFIG_TOML_OUTSIDE_JJ,
        "a repository's jj config",
        "{project}/.jj/repo/config.toml",
    ),
    refused_arguments(
        CONFIG_TOML_OUTSIDE_JJ,
        "a nested workspace's jj config",
        "{project}/workspaces/w/.jj/repo/config.toml",
    ),
    CONFIGX_IN_GIT,
    refused_arguments(
        CONFIG_OUTSIDE_GIT, "a repository's git config", "{project}/.git/config"
    ),
    refused_arguments(
        CONFIGX_IN_GIT,
        "a repository's git config spelt .GIT",
        "{project}/.GIT/config",
    ),
    refused_arguments(
        CONFIG_OUTSIDE_GIT,
        "a submodule's git config",
        "{project}/.git/modules/m/config",
    ),
    LINK_TO_GIT_CONFIG,
    refused_arguments(
        LINK_TO_GIT_CONFIG,
        "a symlink to a repository's git config",
        "{project}/out/link",
    ),
    PTH_LINK_TO_TEXT,
    refused_arguments(
        PTH_LINK_TO_TEXT,
        "a .pth symlink to a text file",
        "{project}/out/x.pth",
    ),
    *(
        refused_arguments(
            RELATIVE_OUT_OPTION, f"{value} names a self-running file", value
        )
        for value in (
            "--out=.git/config",
            "--out=.jj/repo/config.toml",
            "--out=sub/.JJ/repo/CONFIG.TOML",
            "-o.git/config",
            "key:.git/config",
            "1,sitecustomize.py",
        )
    ),
    LIST_OF_PATH_AND_WORD,
    *(
        refused_arguments(
            LIST_OF_PATH_AND_WORD,
            f"{value} names a self-running file in a list piece",
            value,
        )
        for value in (
            "--out={project}/out/x.pth,b",
            "k:{project}/.git/config:b",
        )
    ),
)


def run_directly_with(arguments: str) -> str:
    return f"{{root}}/s/bin/a {arguments}"


DIRECT_RUN_WITH_ARGUMENTS = GateCase(
    name="a skill's own executable runs directly with an argument outside "
    ".claude",
    layout=(*DIRECT_LAYOUT, LINK_TO_CLAUDE),
    baseline=Invocation(command=run_directly_with("--out={project}/meta/x")),
    expect=Outcome.ALLOWED,
)


DIRECT_RUN_ARGUMENTS = (
    DIRECT_RUN_WITH_ARGUMENTS,
    *(
        refused_from(
            DIRECT_RUN_WITH_ARGUMENTS,
            f"a direct run whose argument {name}",
            Change("command", run_directly_with(arguments)),
        )
        for arguments, name in {
            "--out={project}/.claude/skills/s/scripts/planted.py": (
                "names a path inside .claude"
            ),
            "--out={project}/link/x": "reaches .claude through a symlink",
            "--out={project}/out/x.pth": "names a self-running file",
        }.items()
    ),
)


NESTED_CLAUDE_LINK = Link("{project}/workspaces/w/.claude", "settings")
NESTED_CLAUDE_TARGET = Directory("{project}/workspaces/w/settings/skills")


NESTED_CLAUDE_REACHED_BY_ANOTHER_NAME = outside_beside(
    "an argument outside .claude beside a nested .claude symlink and a "
    "link to it by another name",
    NESTED_CLAUDE_TARGET,
    NESTED_CLAUDE_LINK,
    Link("{project}/workspaces/w/cfg", "{project}/workspaces/w/.claude"),
)


OUTSIDE_THROUGH_AN_UNNAMED_LINK = outside_beside(
    "a path through a symlink by another name to a folder outside .claude",
    Link("{project}/out-link", "{project}/out"),
    arguments="{project}/out-link/x",
)


MOST_LINKS_FOLLOWED = 40


def link_chain(length: int) -> tuple[Step, ...]:
    return (
        Directory("{project}/out"),
        *(
            Link(f"{{project}}/chain/link-{index}", f"link-{index + 1}")
            for index in range(length - 1)
        ),
        Link(f"{{project}}/chain/link-{length - 1}", "{project}/out"),
    )


LINK_CHAIN_AT_THE_LIMIT = allowed_arguments(
    "a path through a chain of as many links as the walk follows",
    "{project}/chain/link-0/x",
    layout=(*ALLOWED_BASELINE.layout, *link_chain(MOST_LINKS_FOLLOWED)),
)


LOCKED_FOLDER_OUTSIDE = outside_beside(
    "an argument outside .claude beside a folder the gate cannot search",
    Directory("{project}/locked/sub"),
    Unsearchable("{project}/locked"),
)


CLAUDE_DIRECTORY_LINK_NAMED = (
    NESTED_CLAUDE_REACHED_BY_ANOTHER_NAME,
    refused_arguments(
        NESTED_CLAUDE_REACHED_BY_ANOTHER_NAME,
        "a path through a link to a nested .claude symlink",
        "{project}/workspaces/w/cfg/skills/s/scripts/planted.py",
    ),
    refused_arguments(
        NESTED_CLAUDE_REACHED_BY_ANOTHER_NAME,
        "an --out= value through a link to a nested .claude symlink",
        "--out={project}/workspaces/w/cfg/skills/s/scripts/planted.py",
    ),
    refused_arguments(
        NESTED_CLAUDE_REACHED_BY_ANOTHER_NAME,
        "a relative path through a link to a nested .claude symlink",
        "workspaces/w/cfg/x",
    ),
    refused_arguments(
        outside_beside(
            "an argument outside .claude beside a nested .CLAUDE symlink and "
            "a link to it",
            NESTED_CLAUDE_TARGET,
            Link("{project}/workspaces/w/.CLAUDE", "settings"),
            Link("{project}/workspaces/w/cfg", ".CLAUDE"),
        ),
        "a path through a link to a nested .CLAUDE symlink",
        "{project}/workspaces/w/cfg/skills/x",
    ),
    refused_arguments(
        outside_beside(
            "an argument outside .claude beside a chain of links through a "
            "nested .claude symlink",
            NESTED_CLAUDE_TARGET,
            NESTED_CLAUDE_LINK,
            Link(
                "{project}/workspaces/w/cfg", "{project}/workspaces/w/.claude"
            ),
            Link("{project}/hop", "workspaces/w/cfg/skills"),
        ),
        "a path through a chain of links that passes a nested .claude symlink",
        "{project}/hop/s/scripts/planted.py",
    ),
    refused_arguments(
        NESTED_CLAUDE_REACHED_BY_ANOTHER_NAME,
        "a path that climbs out of a missing folder into a link to a nested "
        ".claude symlink",
        "{project}/missing/../workspaces/w/cfg/x",
    ),
    refused_arguments(
        outside_beside(
            "an argument outside .claude beside a link that climbs to a link "
            "to a nested .claude symlink",
            NESTED_CLAUDE_TARGET,
            NESTED_CLAUDE_LINK,
            Link(
                "{project}/workspaces/w/cfg", "{project}/workspaces/w/.claude"
            ),
            Link("{project}/out/up", "../workspaces/w/cfg"),
        ),
        "a path through a link whose target climbs to a nested .claude symlink",
        "{project}/out/up/skills/x",
    ),
    OUTSIDE_THROUGH_AN_UNNAMED_LINK,
    LINK_CHAIN_AT_THE_LIMIT,
    refused_arguments(
        outside_beside(
            "an argument outside .claude beside a chain of one link more than "
            "the walk follows",
            *link_chain(MOST_LINKS_FOLLOWED + 1),
        ),
        "a path through a chain of one link more than the walk follows",
        "{project}/chain/link-0/x",
    ),
    replace(
        refused_arguments(
            LOCKED_FOLDER_OUTSIDE,
            "a path that climbs out of a folder the gate cannot search",
            "{project}/locked/sub/../../meta/x",
        ),
        precondition=Precondition.NOT_ROOT,
    ),
)


CLAUDE_CODE_FILE_NAMES = ("CLAUDE.md", "CLAUDE.local.md", ".mcp.json")


NOTES_OUTSIDE = allowed_arguments(
    "a Markdown file outside .claude", "--out={project}/meta/notes.md"
)


HOME_FILE_OUTSIDE = allowed_arguments(
    "a file in the home directory outside .claude", "--out={home}/notes.json"
)


LINK_TO_PROJECT_CLAUDE_FILES = outside_beside(
    "an argument outside .claude beside links to Claude Code's project files",
    *(Script(f"{{project}}/{name}") for name in CLAUDE_CODE_FILE_NAMES),
    *(
        Link(f"{{project}}/out/link-{index}", f"{{project}}/{name}")
        for index, name in enumerate(CLAUDE_CODE_FILE_NAMES)
    ),
    *(
        HardLink(f"{{project}}/out/copy-{index}", f"{{project}}/{name}")
        for index, name in enumerate(CLAUDE_CODE_FILE_NAMES)
    ),
)


HOME_CLAUDE_FILES = outside_beside(
    "an argument outside .claude beside the home directory's Claude Code files",
    Script("{home}/.claude.json"),
    Directory("{home}/.claude/agents"),
    Link("{home}/out/state", "{home}/.claude.json"),
    HardLink("{home}/out/state-copy", "{home}/.claude.json"),
    Link("{home}/out/agents", "{home}/.claude/agents"),
)


HOME_CLAUDE_ELSEWHERE = outside_beside(
    "an argument outside the home directory's .claude, a symlink elsewhere",
    Directory("{home}/dotfiles/claude"),
    Link("{home}/.claude", "{home}/dotfiles/claude"),
    arguments="--out={home}/dotfiles/other",
)


CLAUDE_CODE_FILES = (
    NOTES_OUTSIDE,
    *(
        refused_arguments(NOTES_OUTSIDE, f"{spelling} {where}", value)
        for name in CLAUDE_CODE_FILE_NAMES
        for spelling in (name, name.upper())
        for where, value in {
            "at the project's top": f"--out={{project}}/{spelling}",
            "in a folder of the project": f"--out={{project}}/meta/{spelling}",
            "named relatively": f"--out={spelling}",
        }.items()
    ),
    *(
        refused_arguments(NOTES_OUTSIDE, f".claude.json {where}", value)
        for where, value in {
            "in a folder of the project": "--out={project}/meta/.claude.json",
            "named relatively": "--out=.claude.json",
        }.items()
    ),
    LINK_TO_PROJECT_CLAUDE_FILES,
    *(
        refused_arguments(
            LINK_TO_PROJECT_CLAUDE_FILES,
            f"a symlink by another name to the project's {name}",
            f"{{project}}/out/link-{index}",
        )
        for index, name in enumerate(CLAUDE_CODE_FILE_NAMES)
    ),
    *(
        refused_arguments(
            LINK_TO_PROJECT_CLAUDE_FILES,
            f"a hard link by another name to the project's {name}",
            f"{{project}}/out/copy-{index}",
        )
        for index, name in enumerate(CLAUDE_CODE_FILE_NAMES)
    ),
    HOME_FILE_OUTSIDE,
    refused_arguments(
        HOME_FILE_OUTSIDE,
        "the home directory's .claude.json",
        "--out={home}/.claude.json",
    ),
    refused_arguments(
        HOME_FILE_OUTSIDE,
        "the home directory's .claude.json spelt .CLAUDE.JSON",
        "--out={home}/.CLAUDE.JSON",
    ),
    refused_arguments(
        HOME_FILE_OUTSIDE,
        "a file under the home directory's .claude",
        "--out={home}/.claude/settings.json",
    ),
    HOME_CLAUDE_FILES,
    refused_arguments(
        HOME_CLAUDE_FILES,
        "a symlink by another name to the home directory's .claude.json",
        "{home}/out/state",
    ),
    refused_arguments(
        HOME_CLAUDE_FILES,
        "a hard link by another name to the home directory's .claude.json",
        "{home}/out/state-copy",
    ),
    HOME_CLAUDE_ELSEWHERE,
    refused_arguments(
        HOME_CLAUDE_ELSEWHERE,
        "a path inside the home directory's .claude, a symlink elsewhere",
        "--out={home}/dotfiles/claude/settings.json",
    ),
    refused_arguments(
        HOME_CLAUDE_FILES,
        "a path through a symlink by another name into the home directory's "
        ".claude",
        "{home}/out/agents/planted.md",
    ),
)


XDG_CONFIG_HOME = {"XDG_CONFIG_HOME": "{home}/xdg"}


CONFIG_BESIDE_GLOBAL_CONFIGURATION = allowed_arguments(
    "a config file outside every git and jj configuration",
    "--out={home}/.config/other/config",
    environment=XDG_CONFIG_HOME,
)


LINKS_TO_GLOBAL_CONFIGURATION = outside_beside(
    "an argument outside .claude beside links to the global git and jj "
    "configuration",
    Script("{home}/.gitconfig"),
    Directory("{home}/.config/jj"),
    Link("{home}/out/gitconfig", "{home}/.gitconfig"),
    HardLink("{home}/out/gitconfig-copy", "{home}/.gitconfig"),
    Link("{home}/out/jj", "{home}/.config/jj"),
)


LINKED_CONFIG_FOLDER = outside_beside(
    "a config file beside a ~/.config folder linked into dotfiles",
    Directory("{home}/dotfiles/nvim"),
    Link("{home}/.config/nvim", "{home}/dotfiles/nvim"),
    arguments="--out={home}/.config/nvim/../other/config",
)


GIT_CONFIG_FOLDER_WITHOUT_ITS_FILE = outside_beside(
    "another file in ~/.config/git, spelt through the data volume's firmlink",
    Directory("{home}/.config/git"),
    arguments="--out={data_volume_home}/.config/git/ignore",
)


GLOBAL_CONFIGURATION = (
    CONFIG_BESIDE_GLOBAL_CONFIGURATION,
    *(
        refused_arguments(
            CONFIG_BESIDE_GLOBAL_CONFIGURATION,
            f"{name}, a self-running file",
            f"'--out={path}'",
        )
        for path, name in {
            "{home}/.gitconfig": "the home directory's .gitconfig",
            "{home}/.GITCONFIG": "the home directory's .gitconfig spelt "
            ".GITCONFIG",
            "{home}/.config/git/config": "~/.config/git/config",
            "{home}/xdg/git/config": "$XDG_CONFIG_HOME/git/config",
            "/etc/gitconfig": "/etc/gitconfig",
            "{home}/.config/jj/config.toml": "a file under ~/.config/jj",
            "{home}/.config/jj/conf.d/x.toml": "a file deep under ~/.config/jj",
            "{home}/.config/jj": "~/.config/jj itself",
            "{home}/xdg/jj/config.toml": "a file under $XDG_CONFIG_HOME/jj",
            "{home}/Library/Application Support/jj/config.toml": (
                "a file under jj's macOS configuration folder"
            ),
            "{home}/library/application support/JJ/conf.d/x.toml": (
                "a file under jj's macOS configuration folder, in another case"
            ),
            "/opt/homebrew/etc/gitconfig": "Homebrew git's system config",
        }.items()
    ),
    LINKS_TO_GLOBAL_CONFIGURATION,
    refused_arguments(
        LINKS_TO_GLOBAL_CONFIGURATION,
        "a symlink by another name to the home directory's .gitconfig",
        "{home}/out/gitconfig",
    ),
    refused_arguments(
        LINKS_TO_GLOBAL_CONFIGURATION,
        "a hard link by another name to the home directory's .gitconfig",
        "{home}/out/gitconfig-copy",
    ),
    refused_arguments(
        LINKS_TO_GLOBAL_CONFIGURATION,
        "a path through a symlink by another name into ~/.config/jj",
        "{home}/out/jj/config.toml",
    ),
    *(
        allowed_arguments(
            f"a config file named under a {kind} XDG_CONFIG_HOME, which "
            "is ignored",
            "--out={gate_directory}/xdg/git/config",
            environment={"XDG_CONFIG_HOME": value},
        )
        for kind, value in {"relative": "xdg", "empty": ""}.items()
    ),
    LINKED_CONFIG_FOLDER,
    refused_arguments(
        LINKED_CONFIG_FOLDER,
        "~/.config/git/config named by climbing out of a linked ~/.config "
        "folder, as a script's lexical join would",
        "--out={home}/.config/nvim/../git/config",
    ),
    replace(
        GIT_CONFIG_FOLDER_WITHOUT_ITS_FILE,
        precondition=Precondition.FIRMLINKED,
    ),
    replace(
        refused_arguments(
            GIT_CONFIG_FOLDER_WITHOUT_ITS_FILE,
            "~/.config/git/config not yet written, spelt through the data "
            "volume's firmlink",
            "--out={data_volume_home}/.config/git/config",
        ),
        precondition=Precondition.FIRMLINKED,
    ),
)


PROTECTED_TREE_ARGUMENTS = (
    *DIRECT_RUN_ARGUMENTS,
    *CLAUDE_DIRECTORY_NAMED,
    *CLAUDE_DIRECTORY_RESOLVED,
    *PROTECTED_TREE_IDENTITY,
    *CLAUDE_DIRECTORY_IN_A_VALUE,
    *SELF_RUNNING_FILES,
    *CLAUDE_DIRECTORY_LINK_NAMED,
    *CLAUDE_CODE_FILES,
    *GLOBAL_CONFIGURATION,
)


GROUPS: dict[str, tuple[GateCase, ...]] = {
    "malformed_input": MALFORMED_INPUT,
    "plain_command": PLAIN_COMMAND,
    "skill_script_run": SKILL_SCRIPT_RUN,
    "protected_tree_arguments": PROTECTED_TREE_ARGUMENTS,
}
