"""What the steps ask about the Mac."""

import plistlib
from collections.abc import Callable

from ..host_state import is_vm_network
from ..step_runner import (
    Command,
    Desk,
    Do,
    Fact,
    StepStoppedError,
    sudo,
)

ACCOUNT = "ci-vm"
ROOT = "/opt/ci-vm"
OLD_ROOT = "/opt/ci-vm-old"
LEAVING = "/opt/ci-vm-leaving"
ARRIVALS = "/opt/ci-vm-install"
VOLUME = "/Volumes/ci-vm"
HOME = "/Users/ci-vm"
BASE = f"{ROOT}/run/base.json"
IMAGE = f"{ROOT}/run/image.json"
SOFTNET = f"{ROOT}/bin/softnet"


def exists(path: str) -> Fact:
    return lambda desk: desk.mac.exists(path)


def is_missing(path: str) -> Fact:
    return lambda desk: not desk.mac.exists(path)


def surely(fact: Fact) -> Fact:
    """Take what cannot be read for a no."""

    def holds(desk: Desk) -> bool:
        try:
            return fact(desk)
        except StepStoppedError:
            return False

    return holds


def names_of_the_person(desk: Desk) -> set[str]:
    own = desk.mac.output(["/usr/bin/id", "-un"]).split()
    return {*own, *desk.mac.output(["/usr/bin/id", "-Gn"]).split()}


def negated(fact: Fact) -> Fact:
    return lambda desk: not fact(desk)


def groups_of_the_account(desk: Desk) -> set[str]:
    return set(desk.mac.output(["/usr/bin/id", "-Gn", ACCOUNT]).split())


def group_number(desk: Desk) -> str:
    text = desk.mac.output(
        ["/usr/bin/dscl", ".", "-read", f"/Groups/{ACCOUNT}", "PrimaryGroupID"]
    )
    _, _, number = text.partition("PrimaryGroupID:")
    return number.strip()


def account_number(desk: Desk) -> str:
    return desk.mac.output(["/usr/bin/id", "-u", ACCOUNT]).strip()


def account_exists(desk: Desk) -> bool:
    return bool(account_number(desk))


def account_is_set_apart(desk: Desk) -> bool:
    groups = groups_of_the_account(desk)
    return bool(groups) and not groups & {"staff", "admin"}


def account_cannot_unlock_the_disk(desk: Desk) -> bool:
    return "DISABLED" in desk.mac.output(
        ["/usr/sbin/sysadminctl", "-secureTokenStatus", ACCOUNT]
    )


def programs_of(account: str, desk: Desk) -> list[str]:
    listed = desk.mac.ask(["/bin/ps", "-axo", "ruser=,user=,comm="])
    if not listed.worked:
        raise StepStoppedError("the list of programs cannot be read")
    rows = [line.split(maxsplit=2) for line in listed.text.splitlines()]
    return [" ".join(row[2:]) for row in rows if account in row[:2]]


def account_runs_nothing(desk: Desk) -> bool:
    return not programs_of(ACCOUNT, desk)


_FOLDERS_OF_MACOS = ("/System/Library/", "/usr/libexec/", "/usr/sbin/")
_SIGNS_OF_USE = ("/loginwindow.app/", "/Virtualization.framework/")


def _runs_without_a_session(program: str) -> bool:
    return program.startswith(_FOLDERS_OF_MACOS) and not any(
        sign in program for sign in _SIGNS_OF_USE
    )


def account_is_signed_out(desk: Desk) -> bool:
    """Leave out what macOS runs for an account that nobody signed in to."""
    return all(map(_runs_without_a_session, programs_of(ACCOUNT, desk)))


def keeper_answers(desk: Desk) -> bool:
    return desk.work.keeper_answers()


def owner_and_mode(path: str) -> Callable[[Desk], str]:
    return lambda desk: desk.mac.output(
        ["/usr/bin/stat", "-f", "%Su:%Sg:%Mp%Lp", path]
    ).strip()


def volume_belongs_to_the_account(desk: Desk) -> bool:
    found = owner_and_mode(VOLUME)(desk)
    return found == f"{ACCOUNT}:{ACCOUNT}:0700"


def volume_is_left_out_of_backups(desk: Desk) -> bool:
    return "[Excluded]" in desk.mac.output(
        ["/usr/bin/tmutil", "isexcluded", VOLUME]
    )


_BACKUP_SETTINGS = "/Library/Preferences/com.apple.TimeMachine.plist"


def has_full_disk_access(desk: Desk) -> bool | None:
    """Try a file that macOS shows only with this right, if there is one."""
    if not desk.mac.exists(_BACKUP_SETTINGS):
        return None
    return desk.mac.ask(["/usr/bin/plutil", "-lint", _BACKUP_SETTINGS]).worked


def device_of(path: str, desk: Desk) -> str:
    return desk.mac.output(["/usr/bin/stat", "-L", "-f", "%Sd", path]).strip()


def softnet_starts_as_root_for_the_account_alone(desk: Desk) -> bool:
    found = owner_and_mode(SOFTNET)(desk)
    return found == f"root:{ACCOUNT}:4750"


def only_root_can_change_the_programs(desk: Desk) -> bool:
    if not desk.mac.exists(ROOT):
        return False
    changeable = desk.mac.ask(
        [
            "/usr/bin/find",
            ROOT,
            *("-path", f"{ROOT}/run", "-prune", "-o"),
            *("!", "-type", "l", "("),
            *("!", "-user", "root", "-o", "-perm", "+022", ")", "-print"),
        ]
    )
    return changeable.worked and not changeable.text.strip()


def folder_of_opt_is_roots(desk: Desk) -> bool:
    if not desk.mac.exists("/opt"):
        return True
    owner, _, mode = owner_and_mode("/opt")(desk).rpartition(":")
    return owner.startswith("root:") and not int(mode or "777", 8) & 0o022


def _leads_out(route: str) -> bool:
    # macOS keeps routes of version 6 through its own tunnels without a network.
    match route.split():
        case ["default", _, _, interface, *_]:
            return not (
                interface.startswith("utun") or is_vm_network(interface)
            )
        case _:
            return False


def _has_a_way_out_of_version_4(desk: Desk) -> bool:
    told = desk.mac.output(["/sbin/route", "-n", "get", "default"])
    _, _, interface = told.partition("interface:")
    return bool(interface) and not is_vm_network(interface.split()[0])


def is_offline(desk: Desk) -> bool:
    if _has_a_way_out_of_version_4(desk):
        return False
    version_6 = desk.mac.ask(["/usr/sbin/netstat", "-rn", "-f", "inet6"])
    return version_6.worked and not any(
        map(_leads_out, version_6.text.splitlines())
    )


_SHARING = (
    "/Library/Preferences/SystemConfiguration/"
    "com.apple.InternetSharing.default.plist"
)
_SOFTNETS_LEASE_SECONDS = 600


def _lease_time_in_softnets_form(desk: Desk) -> int | None:
    exported = desk.mac.ask(["/usr/bin/defaults", "export", _SHARING, "-"])
    try:
        settings = plistlib.loads(exported.text.encode()).get("bootpd")
    except (ValueError, plistlib.InvalidFileException) as error:
        raise StepStoppedError("the network setting cannot be read") from error
    match settings:
        case {
            "DHCPLeaseTimeSecs": int(seconds),
            "dhcp_ignore_client_identifier": _,
            **others,
        } if not others:
            return seconds
        case _:
            return None


def has_softnets_setting(desk: Desk) -> bool:
    return _lease_time_in_softnets_form(desk) is not None


def _ask_about_an_odd_lease_time(desk: Desk) -> None:
    seconds = _lease_time_in_softnets_form(desk)
    if seconds is None or seconds == _SOFTNETS_LEASE_SECONDS:
        return
    may_go = desk.console.confirm(
        f"The network setting has Softnet's form, but a lease time of "
        f"{seconds} seconds. These programs write {_SOFTNETS_LEASE_SECONDS}. "
        "Perhaps a program in the account ci-vm changed it. Shall it be "
        "deleted?"
    )
    desk.found["odd lease time"] = "goes" if may_go else "stays"


def _setting_stays(desk: Desk) -> bool:
    return (
        not has_softnets_setting(desk)
        or desk.found.get("odd lease time") == "stays"
    )


def forget_softnets_setting() -> tuple[Do, Command]:
    return (
        Do(
            "asks about Softnet's network setting, if its lease time is odd",
            _ask_about_an_odd_lease_time,
        ),
        sudo(
            *("/usr/bin/defaults", "delete", _SHARING, "bootpd"),
            unless=_setting_stays,
        ),
    )
