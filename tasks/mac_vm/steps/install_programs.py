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
from .create_account import END_WHAT_IS_LEFT, SIGN_OUT
from .facts import ACCOUNT, ARRIVALS, ROOT
from .our_folders import ARRIVED, PROGRAMS, look_at

_COMMAND = "mise run mac-vm:install-programs"
_PAGE = "https://github.com/atomicinnovation/accelerator"
_PINS = "tasks/mac_vm/pins.toml"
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


def _say_where_the_sums_are(desk: Desk) -> None:
    say = desk.console.say
    commit = desk.work.commit_to_install()
    say("Where to find each sum again, in your browser:")
    say(f"  tart, softnet, python: {_PAGE}/blob/{commit}/{_PINS}")
    say("    and where their makers publish them:")
    for name in _ARCHIVES:
        if name != "program":
            say(f"    {pinned(name).published_in}")
    say("  program: in the pull request that this page names:")
    say(f"    {_PAGE}/commit/{commit}")
    say("  That page must name the branch main and a merged pull request. If")
    say("  it does not, or says that the commit belongs to no branch of this")
    say("  repository, answer no.")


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
        Do("says where to find each sum again", _say_where_the_sums_are),
        Question(
            "Look on GitHub, not in a file on this Mac. The sums of tart, "
            f"softnet and python are in {_PINS} of the commit to install. The "
            "sum of program is in the description of the merged pull request "
            "that brought this commit, the newest one that changes "
            "tasks/mac_vm. Do you find the same four sums there?",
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
        *END_WHAT_IS_LEFT,
        *PROGRAMS.delete(),
        ARRIVED.removal(),
        _DELETE_THE_DOWNLOADS,
    )


def _undo(desk: Desk) -> tuple[Part, ...]:
    return (look_at(PROGRAMS, ARRIVED), *delete_the_programs())


STEP = Step(
    key="install-programs",
    title="install the programs",
    command=_COMMAND,
    changes=(
        "one new folder, /opt/ci-vm, that only root can change",
        "Softnet in it starts with root rights, and only the account ci-vm "
        "may start it",
        "no Homebrew, and nothing that updates itself",
    ),
    needs=(
        "this folder as a jj workspace with the merged main as its parent, "
        "because jj packs our program from its commit. A plain git clone does "
        "not do",
    ),
    minutes="about 15 minutes",
    asks_for_the_password=True,
    undo_text=(
        f"{_COMMAND} --undo deletes /opt/ci-vm. A network setting that "
        "Softnet wrote when it ran stays until mise run "
        "mac-vm:remove-everything"
    ),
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
                == f"{ACCOUNT}:{ACCOUNT}:0755"
            ),
        ),
    ),
)
