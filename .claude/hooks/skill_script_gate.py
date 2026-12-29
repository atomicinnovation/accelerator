import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Project:
    skills_root: Path

    @classmethod
    def from_environment(cls, environment: dict[str, str]) -> Project | None:
        directory = Path(environment.get("CLAUDE_PROJECT_DIR", ""))
        if not directory.is_absolute() or not directory.is_dir():
            return None
        return cls(
            skills_root=Path(os.path.realpath(directory / ".claude" / "skills"))
        )

    def vouches_for(self, script: str) -> bool:
        return Path(os.path.realpath(script)).is_relative_to(self.skills_root)


@dataclass(frozen=True)
class HookPayload:
    tool_name: str
    command: str
    cwd: Path

    @classmethod
    def parse(cls, text: str) -> HookPayload | None:
        try:
            document = json.loads(text)
        except json.JSONDecodeError:
            return None
        if not isinstance(document, dict):
            return None
        tool_name = document.get("tool_name")
        tool_input = document.get("tool_input")
        cwd = document.get("cwd")
        if not isinstance(tool_name, str) or not isinstance(tool_input, dict):
            return None
        if not isinstance(cwd, str) or not Path(cwd).is_absolute():
            return None
        command = tool_input.get("command")
        if not isinstance(command, str):
            return None
        return cls(tool_name=tool_name, command=command, cwd=Path(cwd))

    @property
    def is_bash_command(self) -> bool:
        return self.tool_name == "Bash"


def allow_decision(script: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "permissionDecisionReason": (
                    f"{script} is a local skill's own script, run plainly"
                ),
            }
        }
    )


def decision_for(payload_text: str, environment: dict[str, str]) -> str | None:
    payload = HookPayload.parse(payload_text)
    project = Project.from_environment(environment)
    if payload is None or project is None or not payload.is_bash_command:
        return None
    script = payload.command.split()[1]
    if not project.vouches_for(script):
        return None
    return allow_decision(script)


def main() -> int:
    decision = decision_for(sys.stdin.read(), dict(os.environ))
    if decision is not None:
        sys.stdout.write(decision)
    return 0


if __name__ == "__main__":
    sys.exit(main())
