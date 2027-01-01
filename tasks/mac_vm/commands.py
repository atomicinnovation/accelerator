import os
from collections.abc import Callable
from typing import NoReturn

from invoke import Collection, Context, Exit, Task, task

from .fetching import sum_of
from .layout import Layout
from .setup_steps import STEPS, main, overview
from .setup_work import LiveWork, live_desk
from .step_runner import Step, StepStoppedError


@task(default=True)
def setup(context: Context) -> None:
    """Show all set-up steps, their state and the next one."""
    print(overview(live_desk()))


@task
def fetch(context: Context) -> None:
    """Download the pinned programs, pack ours, and print the four sums."""
    from pathlib import Path

    settings = Path.home() / ".config/accelerator-mac-vm"
    try:
        folder = Path(LiveWork(Layout(), settings).fetch())
    except StepStoppedError as error:
        raise Exit(f"It failed: {error}", code=1) from None
    print(f"The archives are in {folder}")
    for archive in sorted(folder.glob("*.tar.gz")):
        print(f"{sum_of(archive)}  {archive.name.removesuffix('.tar.gz')}")


_REGISTRAR = Layout().root / "program/registrar"


def _become_the_registrar(*words: str) -> NoReturn:
    """Give way to the installed program, which only root can change."""
    if not _REGISTRAR.exists():
        raise Exit(
            "The installed program cannot serve yet. Upgrade it first: mise "
            "run mac-vm:upgrade-programs",
            code=1,
        )
    os.execv(_REGISTRAR, [str(_REGISTRAR), *words])  # noqa: S606


@task(help={"hours": "How long this Mac serves, from 1 to 12 whole hours."})
def start(context: Context, hours: str) -> None:
    """Let test jobs of the maintainer's pull requests run on this Mac."""
    _become_the_registrar("start", "--hours", hours)


@task(help={"now": "Delete the machine of a running job at once."})
def stop(context: Context, now: bool = False) -> None:
    """Clear the switch on GitHub and let a running job finish."""
    _become_the_registrar("stop", *(["--now"] if now else []))


def _task_for(step: Step) -> Task[Callable[..., None]]:
    def run(
        context: Context,
        check: bool = False,
        print_: bool = False,
        undo: bool = False,
    ) -> None:
        chosen = {"--check": check, "--print": print_, "--undo": undo}
        code = main(step.key, [flag for flag, on in chosen.items() if on])
        if code:
            raise Exit(code=code)

    run.__doc__ = step.title
    return task(name=step.key)(run)


ns = Collection("mac-vm")
ns.add_task(setup)
ns.add_task(fetch)
ns.add_task(start)
ns.add_task(stop)
for _step in STEPS:
    ns.add_task(_task_for(_step))
