from invoke import Context, Exit, task

from tasks.shared.sources import repo_root

_FROZEN_MODE_OFF = {"UV_FROZEN": "false"}


@task
def check(context: Context) -> None:
    """Fail if ``uv.lock`` no longer matches ``pyproject.toml``."""
    with context.cd(str(repo_root())):
        result = context.run(
            "uv lock --check", env=_FROZEN_MODE_OFF, warn=True, pty=False
        )
    if result.exited != 0:
        raise Exit(
            "`uv lock --check` failed — if it says that uv.lock needs to be "
            "updated, run `uv lock` and commit the result",
            code=1,
        )
