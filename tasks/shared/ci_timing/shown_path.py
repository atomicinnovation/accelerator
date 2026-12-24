from pathlib import Path

from tasks.shared.paths import REPO_ROOT


def shown_path(path: Path) -> str:
    resolved = path.resolve()
    if resolved.is_relative_to(REPO_ROOT.resolve()):
        return str(resolved.relative_to(REPO_ROOT.resolve()))
    return str(resolved)
