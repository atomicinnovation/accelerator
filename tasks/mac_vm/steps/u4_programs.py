from ..pins import pinned
from ..step_runner import (
    Check,
    Command,
    Context,
    Do,
    Later,
    Part,
    Question,
    Step,
    StepStoppedError,
    sudo,
)
from . import facts
from .facts import ACCOUNT, ARRIVALS, ROOT, SOFTNET
from .u3_account_and_volume import STEP as ACCOUNT_AND_VOLUME

_COMMAND = "mise run mac-vm:u4"
_ARCHIVES = ("tart", "softnet", "python", "program")
_IN_ROOTS_FOLDER = tuple(f"{ARRIVALS}/{name}.tar.gz" for name in _ARCHIVES)
_READ_THE_SUMS = sudo("/usr/bin/shasum", "-a", "256", *_IN_ROOTS_FOLDER)

_DELETE_THE_DOWNLOADS = Do(
    "deletes the downloaded archives",
    lambda context: context.work.forget_the_downloads(),
)


def _fetch(context: Context) -> None:
    context.found["build"] = context.work.fetch()


def _fetched(name: str) -> Later:
    return Later(
        f"new folder/{name}.tar.gz",
        lambda context: f"{context.found['build']}/{name}.tar.gz",
    )


def _compare_the_sums(context: Context) -> None:
    text = context.mac.output(_READ_THE_SUMS.resolved(context))
    sums = [line.split()[0] for line in text.splitlines() if line.strip()]
    if len(sums) != len(_ARCHIVES):
        raise StepStoppedError("the sums cannot be read")
    context.console.say("The sums in the folder that only root can change:")
    for name, found in zip(_ARCHIVES, sums, strict=True):
        context.console.say(f"    {found}  {name}")
    for name, found in zip(_ARCHIVES, sums, strict=True):
        if name != "program" and found != pinned(name).sha256:
            raise StepStoppedError(f"{name} does not have its pinned sum")


def _own_number(context: Context) -> str:
    return context.mac.output(["/usr/bin/id", "-u"]).strip() + "\n"


def _remove_arrivals() -> Command:
    return sudo("/bin/rm", "-rf", ARRIVALS, unless=facts.is_missing(ARRIVALS))


def _unpack(name: str, folder: str, *members: str) -> Command:
    return sudo(
        *("/usr/bin/tar", "-xzf", f"{ARRIVALS}/{name}.tar.gz"),
        *("-C", folder, *members),
    )


def _stop_if_opt_is_not_roots(context: Context) -> None:
    if not facts.folder_of_opt_is_roots(context):
        raise StepStoppedError("others than root can change the folder /opt")


def _parts(context: Context) -> tuple[Part, ...]:
    return (
        Do("checks that only root can change /opt", _stop_if_opt_is_not_roots),
        Do(
            "downloads Tart, Softnet and Python, packs this program from its "
            "commit, and checks the sums",
            _fetch,
        ),
        _remove_arrivals(),
        sudo(
            *("/usr/bin/install", "-d", "-o", "root", "-g", "wheel"),
            *("-m", "700", ARRIVALS),
        ),
        sudo("/bin/cp", *map(_fetched, _ARCHIVES), f"{ARRIVALS}/"),
        Do(
            "reads the four sums again in that folder",
            _compare_the_sums,
            (_READ_THE_SUMS,),
        ),
        Question(
            "Open the description of the reviewed pull request on GitHub, not "
            "a file on this Mac. Does it show the same four sums?",
            "the sums differ, so nothing was installed",
        ),
        sudo(
            *("/usr/bin/install", "-d", "-o", "root", "-g", "wheel"),
            *("-m", "755", ROOT, f"{ROOT}/bin"),
        ),
        _unpack("tart", ROOT),
        _unpack("python", ROOT),
        _unpack("program", ROOT),
        _unpack("softnet", f"{ROOT}/bin", "softnet"),
        Command(
            ("/usr/bin/sudo", "/usr/bin/tee", f"{ROOT}/maintainer"),
            given=Later("the number of your account", _own_number),
        ),
        sudo("/usr/sbin/chown", "-R", "root:wheel", ROOT),
        sudo("/bin/chmod", "-R", "go-w", ROOT),
        sudo("/usr/sbin/chown", f"root:{ACCOUNT}", SOFTNET),
        sudo("/bin/chmod", "4750", SOFTNET),
        sudo(
            *("/usr/bin/install", "-d", "-o", ACCOUNT, "-g", ACCOUNT),
            *("-m", "755", f"{ROOT}/run"),
        ),
        _DELETE_THE_DOWNLOADS,
    )


def delete_the_programs() -> tuple[Part, ...]:
    return (
        sudo("/bin/rm", "-rf", ROOT, unless=facts.is_missing(ROOT)),
        _remove_arrivals(),
        _DELETE_THE_DOWNLOADS,
    )


def _undo(context: Context) -> tuple[Part, ...]:
    return delete_the_programs()


STEP = Step(
    key="u4",
    title="Install the pinned programs",
    command=_COMMAND,
    changes=(
        "one new folder, /opt/ci-vm, that only root can change",
        "Softnet in it starts with root rights, and only the account ci-vm "
        "may start it",
        "no Homebrew, and nothing that updates itself",
    ),
    minutes="about 15 minutes",
    asks_for_the_password=True,
    undo_text=f"{_COMMAND} --undo deletes /opt/ci-vm",
    before=ACCOUNT_AND_VOLUME,
    parts=_parts,
    undo=_undo,
    always_at_the_end=(_remove_arrivals(),),
    checks=(
        Check(
            "only root can change the programs",
            facts.only_root_can_change_the_programs,
        ),
        Check(
            "Softnet has root's right for the account ci-vm alone",
            facts.softnet_starts_as_root_for_the_account_alone,
        ),
        Check(
            "this program is installed",
            facts.exists(f"{ROOT}/program/COMMIT"),
        ),
        Check(
            "the folder for the keeper's socket belongs to ci-vm",
            lambda context: (
                facts.owner_and_mode(f"{ROOT}/run")(context)
                == f"{ACCOUNT}:{ACCOUNT}:755"
            ),
        ),
    ),
)
