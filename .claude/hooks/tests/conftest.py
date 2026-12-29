import importlib.util
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
GATE = TESTS.parent / "skill_script_gate.py"
GATE_INTERPRETER = [sys.executable, "-I", "-S"]
GATE_TIMEOUT_SECONDS = 10
FIRMLINKED_DATA_VOLUME = "/System/Volumes/Data"


def _load_cases():
    spec = importlib.util.spec_from_file_location(
        "skill_script_gate_cases", TESTS / "cases.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cases = _load_cases()

_groups_in_use: set[str] = set()


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "gate_cases(group): parametrise gate_case from a group in cases.py",
    )


def pytest_generate_tests(metafunc):
    if "gate_case" not in metafunc.fixturenames:
        return
    marker = metafunc.definition.get_closest_marker("gate_cases")
    if marker is None:
        raise pytest.UsageError(
            f"{metafunc.definition.nodeid} takes gate_case but has no "
            "gate_cases marker"
        )
    (group,) = marker.args
    group_cases = cases.GROUPS.get(group)
    if not group_cases:
        raise pytest.UsageError(
            f"{metafunc.definition.nodeid} names the unknown or empty gate "
            f"case group {group!r}"
        )
    _groups_in_use.add(group)
    metafunc.parametrize(
        "gate_case", group_cases, ids=[case.name for case in group_cases]
    )


def pytest_collection_finish(session):
    collected_modules = {
        item.path for item in session.items if item.path.parent == TESTS
    }
    if collected_modules != set(TESTS.glob("test_*.py")):
        return
    unused = set(cases.GROUPS) - _groups_in_use
    if unused:
        raise pytest.UsageError(
            f"gate case groups used by no test: {sorted(unused)}"
        )


class SkillProject:
    def __init__(self, base: Path):
        self.directory = base / "project"
        self.other_directory = base / "other-project"
        self.spaced_directory = base / "skill project"
        self.home = base / "home"
        self.gate_directory = base / "gate-working-directory"
        self.directory.mkdir()
        self.home.mkdir()
        self.unsearchable: list[Path] = []
        self.alias = self.linked_alias(base / "alias")

    def linked_alias(self, home: Path) -> Path:
        home.mkdir()
        alias = home / "project"
        alias.symlink_to(self.directory)
        return alias

    @property
    def skills_root(self) -> Path:
        return self.directory / ".claude" / "skills"

    def substitute(self, value):
        if isinstance(value, str):
            for name, path in self._placeholders().items():
                value = value.replace("{" + name + "}", str(path))
            return value
        if isinstance(value, list | tuple):
            return type(value)(self.substitute(item) for item in value)
        if isinstance(value, Mapping):
            return {key: self.substitute(item) for key, item in value.items()}
        return value

    def _placeholders(self) -> dict[str, Path]:
        return {
            "project": self.directory,
            "root": self.skills_root,
            "other_project": self.other_directory,
            "spaced_project": self.spaced_directory,
            "alias": self.alias,
            "home": self.home,
            "gate_directory": self.gate_directory,
            "data_volume_home": Path(
                FIRMLINKED_DATA_VOLUME + os.path.realpath(self.home)
            ),
            "data_volume": self.data_volume_spelling,
        }

    @property
    def data_volume_spelling(self) -> Path:
        return Path(FIRMLINKED_DATA_VOLUME + os.path.realpath(self.directory))

    @property
    def is_case_insensitive(self) -> bool:
        return (self.directory.parent / self.directory.name.upper()).exists()

    def build(self, layout):
        for step in layout:
            adder = getattr(self, f"add_{type(step).__name__.lower()}")
            adder(**asdict(step))

    def add_script(self, path: str, executable: bool = False) -> Path:
        script = Path(self.substitute(path))
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("print('skill script')\n")
        script.chmod(0o755 if executable else 0o644)
        return script

    def add_link(self, path: str, target: str) -> Path:
        link = Path(self.substitute(path))
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(self.substitute(target))
        return link

    def add_hardlink(self, path: str, target: str) -> Path:
        link = Path(self.substitute(path))
        link.parent.mkdir(parents=True, exist_ok=True)
        link.hardlink_to(self.substitute(target))
        return link

    def add_directory(self, path: str) -> Path:
        directory = Path(self.substitute(path))
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def add_unsearchable(self, path: str) -> Path:
        directory = Path(self.substitute(path))
        directory.chmod(0o600)
        self.unsearchable.append(directory)
        return directory

    def restore_search_permission(self):
        for directory in self.unsearchable:
            directory.chmod(0o755)


@dataclass(frozen=True)
class GateVerdict:
    stdout: str

    @property
    def silent(self) -> bool:
        return self.stdout == ""

    @property
    def allowed(self) -> bool:
        return self.reason is not None

    @property
    def outcome(self):
        return cases.Outcome.ALLOWED if self.allowed else cases.Outcome.SILENT

    @property
    def reason(self) -> str | None:
        try:
            document = json.loads(self.stdout)
        except json.JSONDecodeError:
            return None
        if not isinstance(document, dict) or set(document) != {
            "hookSpecificOutput"
        }:
            return None
        output = document["hookSpecificOutput"]
        if not isinstance(output, dict):
            return None
        reason = output.get("permissionDecisionReason")
        expected = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": reason,
        }
        if output != expected or not isinstance(reason, str) or not reason:
            return None
        return reason


class Gate:
    def __init__(self, project: SkillProject, own_directory: Path):
        self.project = project
        self.own_directory = own_directory

    def bash(self, command: str, cwd: Path | str) -> dict:
        return {
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "cwd": str(cwd),
        }

    def run(
        self,
        payload: str | dict,
        environment: Mapping[str, str | None] | None = None,
        extra_arguments: tuple[str, ...] = (),
    ) -> subprocess.CompletedProcess:
        stdin = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run(
            [*GATE_INTERPRETER, str(GATE), *extra_arguments],
            input=stdin,
            capture_output=True,
            text=True,
            cwd=self.own_directory,
            env=self._environment(environment or {}),
            timeout=GATE_TIMEOUT_SECONDS,
            check=False,
        )

    def consider(
        self,
        payload: str | dict,
        environment: Mapping[str, str | None] | None = None,
        extra_arguments: tuple[str, ...] = (),
    ) -> GateVerdict:
        result = self.run(payload, environment, extra_arguments)
        assert result.returncode == 0, result.stderr
        assert result.stderr == ""
        verdict = GateVerdict(result.stdout)
        if not (verdict.silent or verdict.allowed):
            pytest.fail(
                f"the gate printed neither nothing nor an allow: "
                f"{result.stdout!r}"
            )
        return verdict

    def _environment(self, overrides: Mapping[str, str | None]) -> dict:
        environment = {
            "CLAUDE_PROJECT_DIR": str(self.project.directory),
            "HOME": str(self.project.home),
            "SKILL_SCRIPT_GATE_RAISE": "1",
        }
        for name, value in overrides.items():
            if value is None:
                environment.pop(name, None)
            else:
                environment[name] = value
        return environment


@dataclass(frozen=True)
class Judgement:
    baseline: GateVerdict
    case: GateVerdict


@pytest.fixture
def skill_project(tmp_path):
    project = SkillProject(tmp_path)
    yield project
    project.restore_search_permission()


def skip_unless_met(precondition, project: SkillProject):
    unmet = {
        cases.Precondition.NOT_ROOT: lambda: os.geteuid() == 0,
        cases.Precondition.CASE_INSENSITIVE: lambda: (
            not project.is_case_insensitive
        ),
        cases.Precondition.FIRMLINKED: lambda: (
            not project.data_volume_spelling.is_dir()
        ),
    }
    if precondition is not None and unmet[precondition]():
        pytest.skip(precondition.value)


@pytest.fixture
def gate_file() -> Path:
    return GATE


@pytest.fixture
def gate(skill_project, tmp_path) -> Gate:
    skill_project.gate_directory.mkdir()
    return Gate(skill_project, skill_project.gate_directory)


@pytest.fixture
def judge(skill_project, gate):
    def consider(invocation) -> GateVerdict:
        return gate.consider(
            skill_project.substitute(invocation.payload()),
            environment=skill_project.substitute(invocation.environment),
            extra_arguments=skill_project.substitute(
                invocation.extra_arguments
            ),
        )

    def judge_case(gate_case) -> Judgement:
        skip_unless_met(gate_case.precondition, skill_project)
        skill_project.build(gate_case.layout)
        return Judgement(
            baseline=consider(gate_case.baseline),
            case=consider(gate_case.invocation),
        )

    return judge_case
