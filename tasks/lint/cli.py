from invoke import Context, Exit, task

from tasks.shared import frontend_dist
from tasks.shared.cargo import run_cargo
from tasks.shared.cargo_command import CargoCommand

_WORKSPACE_LINT = ("--workspace", "--all-targets", "--all-features")


def _clippy(*arguments: str) -> CargoCommand:
    return CargoCommand(("clippy",), (*_WORKSPACE_LINT, *arguments))


@task
def check(context: Context) -> None:
    """Lint the cli/ workspace with clippy (-D warnings, --locked)."""
    with frontend_dist.FRONTEND_DIST.held_for_compiling():
        result = run_cargo(
            context,
            _clippy("--locked", "--", "-D", "warnings"),
            warn=True,
        )
    if result.exited != 0:
        raise Exit(
            "clippy reported findings (or Cargo.lock is out of sync — see "
            "--locked) — run `mise run lint:cli:fix`",
            code=1,
        )


@task
def fix(context: Context) -> None:
    """Apply clippy's machine-applicable fixes to the cli/ workspace.

    Only the machine-rewritable subset is applied; lints such as `unwrap_used`
    cannot be auto-fixed, so `mise run lint:cli:check` must still be run for the
    remainder. --allow-dirty so it runs on an uncommitted tree (VCS revert is
    the recovery path).
    """
    with frontend_dist.FRONTEND_DIST.held_for_compiling():
        run_cargo(
            context,
            _clippy("--fix", "--allow-dirty", "--allow-staged"),
            warn=True,
        )
