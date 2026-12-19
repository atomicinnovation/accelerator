from invoke import Context, Exit, task

from tasks.shared import frontend_dist
from tasks.shared.cargo import run_cargo
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.paths import CLI_DIR
from tasks.shared.rust import RUST_NIGHTLY, pup_mode


@task
def check(context: Context) -> None:
    """Enforce intra-crate module-import rules with cargo-pup (nightly lane).

    Runs on RUST_NIGHTLY because cargo-pup is a compiler plugin. Provisioning is
    guaranteed by the mise `depends` edge on deps:install:pup, so the body just
    runs the tool. Runs from cli/ because pup resolves pup.ron relative to cwd.
    ACCELERATOR_PUP_MODE=warn downgrades a findings failure to advisory
    (local-only; CI always runs the fail-closed deny default).
    """
    with frontend_dist.FRONTEND_DIST.held_for_compiling():
        result = run_cargo(
            context,
            CargoCommand(
                ("pup",),
                toolchain=RUST_NIGHTLY,
                builds_into=CLI_DIR / ".pup",
                manifest=None,
            ),
            cwd=CLI_DIR,
            warn=True,
        )
    if result.exited != 0:
        if pup_mode() == "warn":
            print(
                "WARNING: cargo-pup reported findings (advisory mode, "
                "ACCELERATOR_PUP_MODE=warn — NOT blocking); see output above"
            )
            return
        raise Exit("cargo-pup: module-import rule violation", code=1)
