import tomllib

from tasks.shared.paths import REPO_ROOT


def load_mise_config() -> dict:
    return tomllib.loads((REPO_ROOT / "mise.toml").read_text())
