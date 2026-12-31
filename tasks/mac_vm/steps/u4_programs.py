from ..pins import pinned
from ..step_runner import (
    Check,
    Command,
    Desk,
    Do,
    Later,
    NotOursError,
    Part,
    Question,
    Step,
    StepStoppedError,
    sudo,
)
from . import facts
from .facts import ACCOUNT, ARRIVALS, ROOT
from .our_folders import ARRIVED, PROGRAMS, look_at
from .u3_account_and_volume import SIGN_OUT
from .u3_account_and_volume import STEP as ACCOUNT_AND_VOLUME

_COMMAND = "mise run mac-vm:u4"
_ARCHIVES = ("tart", "softnet", "python", "program")
_NEW = f"{ARRIVALS}/new"
_IN_ROOTS_FOLDER = tuple(f"{ARRIVALS}/{name}.tar.gz" for name in _ARCHIVES)
_READ_THE_SUMS = sudo("/usr/bin/shasum", "-a", "256", *_IN_ROOTS_FOLDER)

_DELETE_THE_DOWNLOADS = Do(
    "deletes the downloaded archives",
    lambda desk: desk.work.forget_the_downloads(),
)


def _fetch(desk: Desk) -> None:
    desk.found["build"] = desk.work.fetch()


def _fetched(name: str) -> Later:
    return Later(
        f"new folder/{name}.tar.gz",
        lambda desk: f"{desk.found['build']}/{name}.tar.gz",
    )


def _compare_the_sums(desk: Desk) -> None:
    text = desk.mac.output(_READ_THE_SUMS.resolved(desk))
    sums = [line.split()[0] for line in text.splitlines() if line.strip()]
    if len(sums) != len(_ARCHIVES):
        raise StepStoppedError("the sums cannot be read")
    desk.console.say("The sums in the folder that only root can change:")
    for name, found in zip(_ARCHIVES, sums, strict=True):
        desk.console.say(f"    {found}  {name}")
    for name, found in zip(_ARCHIVES, sums, strict=True):
        if name != "program" and found != pinned(name).sha256:
            raise StepStoppedError(f"{name} does not have its pinned sum")


def _own_number(desk: Desk) -> str:
    return desk.mac.output(["/usr/bin/id", "-u"]).strip() + "\n"


def _unpack(name: str, folder: str, *members: str) -> Command:
    return sudo(
        *("/usr/bin/tar", "--no-same-owner", "--no-same-permissions"),
        *("-xzf", f"{ARRIVALS}/{name}.tar.gz"),
        *("-C", folder, *members),
    )


def _stop_if_opt_is_not_roots(desk: Desk) -> None:
    if not facts.folder_of_opt_is_roots(desk):
        raise StepStoppedError("others than root can change the folder /opt")


def _stop_if_the_folder_is_taken(desk: Desk) -> None:
    if desk.mac.exists(f"{ROOT}/program/COMMIT"):
        raise StepStoppedError(
            f"{ROOT} is there and not as it should be. Nothing in it is "
            f"repaired. First run: {_COMMAND} --undo"
        )
    if desk.mac.exists(ROOT):
        raise NotOursError(f"there is a folder {ROOT} that is not ours")


def _parts(desk: Desk) -> tuple[Part, ...]:
    return (
        Do("checks that only root can change /opt", _stop_if_opt_is_not_roots),
        Do(
            f"checks that there is no {ROOT} yet",
            _stop_if_the_folder_is_taken,
        ),
        look_at(ARRIVED),
        Do(
            "downloads Tart, Softnet and Python, packs this program from its "
            "commit, and checks the sums",
            _fetch,
        ),
        ARRIVED.removal(),
        sudo(
            *("/usr/bin/install", "-d", "-o", "root", "-g", "wheel"),
            *("-m", "700", ARRIVALS),
            afterwards=ARRIVED.note,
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
            *("-m", "755", _NEW, f"{_NEW}/bin"),
        ),
        _unpack("tart", _NEW),
        _unpack("python", _NEW),
        _unpack("program", _NEW),
        _unpack("softnet", f"{_NEW}/bin", "softnet"),
        Command(
            ("/usr/bin/sudo", "/usr/bin/tee", f"{_NEW}/maintainer"),
            given=Later("the number of your account", _own_number),
        ),
        sudo("/usr/sbin/chown", "-R", "root:wheel", _NEW),
        sudo("/bin/chmod", "-R", "go-w", _NEW),
        sudo("/usr/sbin/chown", f"root:{ACCOUNT}", f"{_NEW}/bin/softnet"),
        sudo("/bin/chmod", "4750", f"{_NEW}/bin/softnet"),
        sudo(
            *("/usr/bin/install", "-d", "-o", ACCOUNT, "-g", ACCOUNT),
            *("-m", "755", f"{_NEW}/run"),
        ),
        _DELETE_THE_DOWNLOADS,
        sudo("/bin/mv", _NEW, ROOT),
    )


def delete_the_programs() -> tuple[Part, ...]:
    return (
        SIGN_OUT,
        *PROGRAMS.delete(),
        ARRIVED.removal(),
        _DELETE_THE_DOWNLOADS,
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (look_at(PROGRAMS, ARRIVED), *delete_the_programs())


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
    undone=(
        Check("the programs are gone", facts.is_missing(ROOT)),
        Check("no archive is left", facts.is_missing(ARRIVALS)),
    ),
    always_at_the_end=(ARRIVED.removal(),),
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
            lambda desk: (
                facts.owner_and_mode(f"{ROOT}/run")(desk)
                == f"{ACCOUNT}:{ACCOUNT}:755"
            ),
        ),
    ),
)
