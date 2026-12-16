from invoke import Context, Exit, task

from tasks.shared import frontend_dist
from tasks.shared.paths import CARGO_TOML


@task
def check(context: Context) -> None:
    """Lint the visualiser with clippy under its default features.

    The default `embed-dist` configuration compiles the embedded-frontend
    arms of `src/assets.rs`, which `lint:cli:check`'s workspace-wide
    `--all-features` pass compiles out. That pass already lints the
    `dev-frontend` arms.
    """
    with frontend_dist.FRONTEND_DIST.held_for_compiling():
        result = context.run(
            f"cargo clippy --manifest-path {CARGO_TOML} --all-targets "
            "-- -D warnings",
            warn=True,
            pty=False,
        )
    if result.exited != 0:
        raise Exit("clippy reported findings", code=1)


@task
def fix(context: Context) -> None:
    """Apply clippy's machine-applicable fixes (default features only).

    Machine-applicable only (no --unsafe); --allow-dirty so it runs on an
    uncommitted tree (VCS revert is the recovery path). The all-features /
    dev-frontend arms surface via `cli:check` and may need manual fixes.
    """
    with frontend_dist.FRONTEND_DIST.held_for_compiling():
        context.run(
            f"cargo clippy --fix --allow-dirty --manifest-path {CARGO_TOML} "
            f"--all-targets",
            warn=True,
            pty=False,
        )
