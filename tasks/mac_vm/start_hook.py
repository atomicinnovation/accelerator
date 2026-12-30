"""The few lines of shell that GitHub's runner starts before a job."""

from pathlib import Path

PASSED_ON = (
    "GITHUB_ACTOR_ID",
    "GITHUB_EVENT_NAME",
    "GITHUB_EVENT_PATH",
    "GITHUB_JOB",
    "GITHUB_REPOSITORY",
    "GITHUB_RUN_ATTEMPT",
    "GITHUB_RUN_ID",
    "GITHUB_SHA",
    "GITHUB_WORKFLOW_REF",
)
_HOOK = """\
#!/bin/bash
# A failed script does not stop a step with "if: always()", and a missing
# worker does. So this ends the worker and never returns, unless the check
# says "allowed".
refuse() {{
  trap - EXIT
  trap '' HUP INT TERM
  /bin/echo "This runner refuses the job: $1"
  /bin/sleep {pause}
  /bin/kill -KILL "$PPID"
  /usr/bin/pkill -KILL -x {worker}
  while :; do /bin/sleep 60; done
}}
trap 'refuse "the start check was interrupted"' EXIT HUP INT TERM
answer=$(/usr/bin/env -i \\
{values} \\
  "{python}" -I "{check}" 2>/dev/null) || answer="the start check failed"
if [ "$answer" = "allowed" ]; then
  trap - EXIT HUP INT TERM
  exit 0
fi
refuse "${{answer:-the start check gave no answer}}"
"""


def hook_text(
    folder: Path,
    python: str,
    pause_seconds: int = 2,
    worker: str = "Runner.Worker",
) -> str:
    return _HOOK.format(
        worker=worker,
        pause=pause_seconds,
        values=" \\\n".join(f'  {name}="${name}"' for name in PASSED_ON),
        python=python,
        check=folder / "start_check.py",
    )
