"""What the steps ask about the Mac."""

import plistlib
from collections.abc import Callable

from ..step_runner import Desk, Fact

ACCOUNT = "ci-vm"
ROOT = "/opt/ci-vm"
OLD_ROOT = "/opt/ci-vm-old"
ARRIVALS = "/opt/ci-vm-install"
VOLUME = "/Volumes/ci-vm"
HOME = "/Users/ci-vm"
BASE = f"{ROOT}/run/base.json"
IMAGE = f"{ROOT}/run/image.json"
SOCKET = f"{ROOT}/run/keeper.sock"
SOFTNET = f"{ROOT}/bin/softnet"


def exists(path: str) -> Fact:
    return lambda desk: desk.mac.exists(path)


def is_missing(path: str) -> Fact:
    return lambda desk: not desk.mac.exists(path)


def negated(fact: Fact) -> Fact:
    return lambda desk: not fact(desk)


def groups_of_the_account(desk: Desk) -> set[str]:
    return set(
        desk.mac.output(["/usr/bin/id", "-Gn", ACCOUNT]).split()
        if has_the_account(desk)
        else ()
    )


def has_the_account(desk: Desk) -> bool:
    found = desk.mac.output(["/usr/bin/id", "-u", ACCOUNT]).strip()
    return found.isdigit()


def group_number(desk: Desk) -> str:
    text = desk.mac.output(
        ["/usr/bin/dscl", ".", "-read", f"/Groups/{ACCOUNT}", "PrimaryGroupID"]
    )
    _, _, number = text.partition("PrimaryGroupID:")
    return number.strip()


def has_the_group(desk: Desk) -> bool:
    return group_number(desk).isdigit()


def account_is_set_apart(desk: Desk) -> bool:
    groups = groups_of_the_account(desk)
    return bool(groups) and not groups & {"staff", "admin"}


def account_cannot_unlock_the_disk(desk: Desk) -> bool:
    return "DISABLED" in desk.mac.output(
        ["/usr/sbin/sysadminctl", "-secureTokenStatus", ACCOUNT]
    )


def account_is_signed_out(desk: Desk) -> bool:
    if not has_the_account(desk):
        return True
    return not desk.mac.output(
        ["/bin/ps", "-U", ACCOUNT, "-o", "comm="]
    ).strip()


def has_the_volume(desk: Desk) -> bool:
    return f" on {VOLUME} (" in desk.mac.output(["/sbin/mount"])


def owner_and_mode(path: str) -> Callable[[Desk], str]:
    return lambda desk: desk.mac.output(
        ["/usr/bin/stat", "-f", "%Su:%Sg:%Lp", path]
    ).strip()


def volume_belongs_to_the_account(desk: Desk) -> bool:
    found = owner_and_mode(VOLUME)(desk)
    return found == f"{ACCOUNT}:{ACCOUNT}:700"


def volume_is_left_out_of_backups(desk: Desk) -> bool:
    return "[Excluded]" in desk.mac.output(
        ["/usr/bin/tmutil", "isexcluded", VOLUME]
    )


def softnet_starts_as_root_for_the_account_alone(desk: Desk) -> bool:
    found = owner_and_mode(SOFTNET)(desk)
    return found == f"root:{ACCOUNT}:4750"


def only_root_can_change_the_programs(desk: Desk) -> bool:
    if not desk.mac.exists(ROOT):
        return False
    changeable = desk.mac.output(
        [
            "/usr/bin/find",
            ROOT,
            *("-path", f"{ROOT}/run", "-prune", "-o"),
            *("!", "-type", "l", "("),
            *("!", "-user", "root", "-o", "-perm", "+022", ")", "-print"),
        ]
    )
    return not changeable.strip()


def folder_of_opt_is_roots(desk: Desk) -> bool:
    if not desk.mac.exists("/opt"):
        return True
    owner, _, mode = owner_and_mode("/opt")(desk).rpartition(":")
    return owner.startswith("root:") and not int(mode or "777", 8) & 0o022


def is_offline(desk: Desk) -> bool:
    return "interface:" not in desk.mac.output(
        ["/sbin/route", "-n", "get", "default"]
    )


_SHARING = (
    "/Library/Preferences/SystemConfiguration/"
    "com.apple.InternetSharing.default.plist"
)
SOFTNETS_SETTING = {
    "DHCPLeaseTimeSecs": 600,
    "dhcp_ignore_client_identifier": True,
}
FORGET_SOFTNETS_SETTING = (
    "/usr/bin/defaults",
    "delete",
    _SHARING,
    "bootpd",
)


def has_softnets_setting(desk: Desk) -> bool:
    text = desk.mac.output(["/usr/bin/defaults", "export", _SHARING, "-"])
    try:
        settings = plistlib.loads(text.encode())
    except ValueError, plistlib.InvalidFileException:
        return False
    return bool(settings.get("bootpd") == SOFTNETS_SETTING)
