import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[3]
PROJECT_SETTINGS = REPOSITORY / ".claude" / "settings.json"
DECIDED_COMMAND = (
    'python3 -I -S "$CLAUDE_PROJECT_DIR/.claude/hooks/skill_script_gate.py"'
    " || true"
)


def gate_registrations() -> list[dict]:
    settings = json.loads(PROJECT_SETTINGS.read_text())
    return [
        entry
        for entry in settings["hooks"]["PreToolUse"]
        if any(
            "skill_script_gate.py" in hook.get("command", "")
            for hook in entry["hooks"]
        )
    ]


def registered_command() -> str:
    (registration,) = gate_registrations()
    (hook,) = registration["hooks"]
    return hook["command"]


def run_registered_command(
    payload: dict, environment: dict
) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["sh", "-c", registered_command()],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=environment,
        timeout=10,
        check=False,
    )


def test_the_project_settings_register_the_gate_once_for_bash():
    (registration,) = gate_registrations()

    assert registration["matcher"] == "Bash"
    assert registration["hooks"] == [
        {"type": "command", "command": DECIDED_COMMAND, "timeout": 5}
    ]


def test_the_registered_path_is_the_gate_the_tests_run(gate_file):
    registered_path = shlex.split(registered_command())[3]

    resolved = registered_path.replace("$CLAUDE_PROJECT_DIR", str(REPOSITORY))

    assert Path(resolved) == gate_file


def test_the_registered_command_fails_open_without_the_gate_file(
    skill_project, gate, gate_file
):
    project = skill_project.spaced_directory
    script = skill_project.add_script(
        "{spaced_project}/.claude/skills/s/scripts/a.py"
    )
    hooks = project / ".claude" / "hooks"
    hooks.mkdir()
    (hooks / "skill_script_gate.py").symlink_to(gate_file)
    payload = gate.bash(f"python3 '{script}'", cwd=project)
    environment = {
        "CLAUDE_PROJECT_DIR": str(project),
        "HOME": str(skill_project.home),
        "PATH": os.pathsep.join(
            [str(Path(sys.executable).parent), os.environ["PATH"]]
        ),
    }

    with_gate = run_registered_command(payload, environment)
    (hooks / "skill_script_gate.py").unlink()
    without_gate = run_registered_command(payload, environment)

    assert with_gate.returncode == 0
    decision = json.loads(with_gate.stdout)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "allow"
    assert without_gate.returncode == 0
    assert without_gate.stdout == ""
