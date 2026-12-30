"""What the steps ask about the Mac."""

import plistlib
from collections.abc import Callable

from ..step_runner import Context, Fact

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
    return lambda context: context.mac.exists(path)


def is_missing(path: str) -> Fact:
    return lambda context: not context.mac.exists(path)


def negated(fact: Fact) -> Fact:
    return lambda context: not fact(context)


def groups_of_the_account(context: Context) -> set[str]:
    return set(
        context.mac.output(["/usr/bin/id", "-Gn", ACCOUNT]).split()
        if has_the_account(context)
        else ()
    )


def has_the_account(context: Context) -> bool:
    found = context.mac.output(["/usr/bin/id", "-u", ACCOUNT]).strip()
    return found.isdigit()


def group_number(context: Context) -> str:
    text = context.mac.output(
        ["/usr/bin/dscl", ".", "-read", f"/Groups/{ACCOUNT}", "PrimaryGroupID"]
    )
    _, _, number = text.partition("PrimaryGroupID:")
    return number.strip()


def has_the_group(context: Context) -> bool:
    return group_number(context).isdigit()


def account_is_set_apart(context: Context) -> bool:
    groups = groups_of_the_account(context)
    return bool(groups) and not groups & {"staff", "admin"}


def account_cannot_unlock_the_disk(context: Context) -> bool:
    return "DISABLED" in context.mac.output(
        ["/usr/sbin/sysadminctl", "-secureTokenStatus", ACCOUNT]
    )


def account_is_signed_out(context: Context) -> bool:
    if not has_the_account(context):
        return True
    return not context.mac.output(
        ["/bin/ps", "-U", ACCOUNT, "-o", "comm="]
    ).strip()


def has_the_volume(context: Context) -> bool:
    return f" on {VOLUME} (" in context.mac.output(["/sbin/mount"])


def owner_and_mode(path: str) -> Callable[[Context], str]:
    return lambda context: context.mac.output(
        ["/usr/bin/stat", "-f", "%Su:%Sg:%Lp", path]
    ).strip()


def volume_belongs_to_the_account(context: Context) -> bool:
    found = owner_and_mode(VOLUME)(context)
    return found == f"{ACCOUNT}:{ACCOUNT}:700"


def volume_is_left_out_of_backups(context: Context) -> bool:
    return "[Excluded]" in context.mac.output(
        ["/usr/bin/tmutil", "isexcluded", VOLUME]
    )


def softnet_starts_as_root_for_the_account_alone(context: Context) -> bool:
    found = owner_and_mode(SOFTNET)(context)
    return found == f"root:{ACCOUNT}:4750"


def only_root_can_change_the_programs(context: Context) -> bool:
    if not context.mac.exists(ROOT):
        return False
    changeable = context.mac.output(
        [
            "/usr/bin/find",
            ROOT,
            *("-path", f"{ROOT}/run", "-prune", "-o"),
            *("!", "-type", "l", "("),
            *("!", "-user", "root", "-o", "-perm", "+022", ")", "-print"),
        ]
    )
    return not changeable.strip()


def folder_of_opt_is_roots(context: Context) -> bool:
    if not context.mac.exists("/opt"):
        return True
    owner, _, mode = owner_and_mode("/opt")(context).rpartition(":")
    return owner.startswith("root:") and not int(mode or "777", 8) & 0o022


def is_offline(context: Context) -> bool:
    return "interface:" not in context.mac.output(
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


def has_softnets_setting(context: Context) -> bool:
    text = context.mac.output(["/usr/bin/defaults", "export", _SHARING, "-"])
    try:
        settings = plistlib.loads(text.encode())
    except ValueError, plistlib.InvalidFileException:
        return False
    return bool(settings.get("bootpd") == SOFTNETS_SETTING)
