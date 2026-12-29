import re

from tasks.shared.sources import repo_root

UNFROZEN_UV_RUN = re.compile(r"\buv run\b(?! --frozen\b)")


def test_no_task_runs_uv_without_freezing_the_lock():
    root = repo_root()
    unfrozen = [
        f"{path.relative_to(root)}:{number}"
        for path in sorted((root / "tasks").rglob("*.py"))
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if UNFROZEN_UV_RUN.search(line)
    ]
    assert unfrozen == [], (
        "these `uv run`s re-lock a drifted tree; add `--frozen`: "
        + ", ".join(unfrozen)
    )
