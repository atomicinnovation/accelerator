"""A pretended Mac that carries out the commands of the set-up steps."""

import dataclasses
import itertools
import json
import plistlib
import re

from tasks.mac_vm.step_runner import Answered

SUDO = "/usr/bin/sudo"
BACKUP_SETTINGS = "/Library/Preferences/com.apple.TimeMachine.plist"
PROGRAMS_WITHOUT_A_SESSION = (
    "/usr/libexec/containermanagerd",
    "/usr/sbin/distnoted",
    "/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks"
    "/Metadata.framework/Versions/A/Support/mdbulkimport",
    "/usr/sbin/cfprefsd",
    "/usr/libexec/lsd",
    "/usr/libexec/trustd",
)
ROUTES_OF_VERSION_6_WITHOUT_A_NETWORK = """\
Internet6:
Destination        Gateway            Flags         Netif Expire
default            fe80::%utun0       UGcIg         utun0
default            fe80::%utun1       UGcIg         utun1
::1                ::1                UHL             lo0
"""
NEIGHBOURS = """\
? (169.254.255.255) at ff:ff:ff:ff:ff:ff on en11 [ethernet]
? (192.168.7.1) at (incomplete) on en0 [ethernet]
? (192.168.7.20) at 2:0:0:0:0:1 on en0 ifscope permanent [ethernet]
? (192.168.7.30) at 2:0:0:0:0:2 on en0 ifscope [ethernet]
? (192.168.7.255) at ff:ff:ff:ff:ff:ff on en0 ifscope [ethernet]
? (224.0.0.251) at 1:0:5e:0:0:fb on en0 ifscope permanent [ethernet]
? (239.255.255.250) at 1:0:5e:7f:ff:fa on en0 ifscope permanent [ethernet]
"""


@dataclasses.dataclass
class Entry:
    owner: str = "tester:staff"
    mode: int = 0o755
    content: str = ""


@dataclasses.dataclass
class Volume:
    name: str
    is_mounted: bool = True
    roles: tuple[str, ...] = ()
    device: str = "disk3s9"
    container: str = "disk3"
    group: str | None = None
    used: int = 61_500_000_000
    limit: int = 150_000_000_000


class PretendMac:
    def __init__(self) -> None:
        self._identities = (f"ID-{number}" for number in itertools.count(1))
        self.account = "tester"
        self.home = "/Users/tester"
        self.files: dict[str, Entry] = {
            path: Entry("root:wheel")
            for path in ("/opt", "/Volumes", "/Users", "/var/root")
        }
        self.files[BACKUP_SETTINGS] = Entry("root:wheel", 0o644)
        self.has_full_disk_access = True
        self.tmutil_refuses = False
        self.start_up_info = {
            "APFSContainerReference": "disk3",
            "APFSVolumeGroupID": "GROUP-1",
        }
        self.unknown_to_info: set[str] = set()
        self.macos = "26.7.5"
        self.device_of_the_home = "disk3s5"
        self.groups: dict[str, int] = {"staff": 20, "admin": 80}
        self.users: dict[str, set[str]] = {"tester": {"staff", "admin"}}
        self.identities: dict[str, str] = {
            path: next(self._identities)
            for path in ("/Groups/staff", "/Groups/admin", "/Users/tester")
        }
        self.volumes: dict[str, Volume] = {}
        self.hidden: dict[str, Entry] = {}
        self.excluded: set[str] = set()
        self.aliases: set[str] = set()
        self.settings: dict[str, object] = {}
        self.processes: set[str] = set()
        self.services = set(PROGRAMS_WITHOUT_A_SESSION)
        self.unanswered_questions = 0
        self.links: dict[str, str] = {}
        self.new_folders = 0
        self.kills_needed = 1
        self.timed_programs = False
        self.cannot_sign_in: set[str] = set()
        self.variables: set[str] = set()
        self.token = "DISABLED"
        self.boot = "1"
        self.way_out_of_version_6 = ""
        self.while_running: dict[str, object] = {}
        self.online = True
        self.cards = ""
        self.way_out = "gateway: 192.168.7.1\ninterface: en0\n"
        self.new_users_join = set()
        self.commands: list[tuple[str, ...]] = []
        self.changes: list[tuple[str, ...]] = []
        self.failing: str | None = None

    def state(self) -> object:
        return json.loads(
            json.dumps(
                [
                    {k: dataclasses.asdict(v) for k, v in self.files.items()},
                    self.groups,
                    {k: sorted(v) for k, v in self.users.items()},
                    {k: dataclasses.asdict(v) for k, v in self.volumes.items()},
                    sorted(self.excluded),
                    sorted(self.aliases),
                    self.settings,
                    sorted(self.variables),
                ],
                sort_keys=True,
            )
        )

    def exists(self, path: str) -> bool:
        return path in self.files

    def read(self, path: str) -> str | None:
        found = self.files.get(path)
        return found.content if found else None

    def boot_session(self) -> str:
        return self.boot

    def run(self, words, given=None) -> bool:
        return self._carry_out(tuple(words), given)[0]

    def output(self, words) -> str:
        answered = self.ask(words)
        return answered.text if answered.worked else ""

    def ask(self, words) -> Answered:
        return Answered(*self._carry_out(tuple(words), None))

    def make_volume(self, name="ci-vm", owner="other:staff", *, mounted=True):
        identity = next(self._identities)
        self.volumes[identity] = Volume(name, mounted)
        if mounted:
            self.add(f"/Volumes/{name}", owner=owner)
        return identity

    def rename_the_volume(self, name, *, mounted=True):
        [volume] = self.volumes.values()
        for path in self._under(f"/Volumes/{volume.name}"):
            renamed = path.replace(volume.name, name, 1)
            self.files[renamed] = self.files.pop(path)
        volume.name = name
        if not mounted:
            self.unmount(name)

    def make_account(self, name="ci-vm", groups=("staff",)):
        self.users[name] = set(groups)
        self.identities[f"/Users/{name}"] = next(self._identities)
        self.add(f"/Users/{name}", owner=f"{name}:staff")

    def unmount(self, name="ci-vm"):
        for volume in self.volumes.values():
            volume.is_mounted = False
        self.hidden = {
            path: self.files.pop(path)
            for path in self._under(f"/Volumes/{name}")
        }

    def add(self, path: str, content="", owner="tester:staff", mode=0o755):
        self.files[path] = Entry(owner, mode, content)

    def _under(self, path: str) -> list[str]:
        return [f for f in self.files if f == path or f.startswith(f"{path}/")]

    def _carry_out(self, words, given):
        self.commands.append(words)
        plain = words[1:] if words[0] == SUDO else words
        if plain[0] == "-u":
            plain = plain[4:]
        before = self.state()
        for part, happens in self.while_running.items():
            if part in " ".join(plain):
                happens()
        if self.failing and self.failing in " ".join(plain):
            return False, ""
        tool = plain[0].rsplit("/", 1)[-1].strip("-")
        result = getattr(self, f"_{tool}")(*plain[1:], given=given)
        if self.state() != before:
            assert words[0] == SUDO or tool in {"gh", "rm"}, words
            self.changes.append(words)
        if result is None:
            return True, ""
        return (result, "") if isinstance(result, bool) else (True, result)

    def _k(self, given=None):
        return True

    def _dseditgroup(self, *words, given=None):
        verb, name = words[1], words[-1]
        if verb == "create":
            assert name not in self.groups
            self.groups[name] = 502
            self.identities[f"/Groups/{name}"] = next(self._identities)
        elif verb == "delete":
            self.identities.pop(f"/Groups/{name}", None)
            return self.groups.pop(name, None) is not None
        return True

    def _dscl(self, *words, given=None):
        if words[1] == "-list":
            return "".join(
                f"{path.rsplit('/', 1)[-1]}    {identity}\n"
                for path, identity in self.identities.items()
                if path.startswith(f"{words[2]}/")
            )
        name = words[2].rsplit("/", 1)[-1]
        if name not in self.groups:
            return False
        return f"PrimaryGroupID: {self.groups[name]}\n"

    def _sysadminctl(self, *words, given=None):
        match words:
            case ["-addUser", name, *rest]:
                assert name not in self.users
                assert rest[-2:] == ["-password", "-"]
                self.users[name] = {name, *self.new_users_join}
                self.identities[f"/Users/{name}"] = next(self._identities)
                self.add(f"/Users/{name}", owner=f"{name}:{name}")
            case ["-deleteUser", name]:
                if name not in self.users:
                    return False
                del self.users[name]
                del self.identities[f"/Users/{name}"]
                for path in self._under(f"/Users/{name}"):
                    del self.files[path]
            case ["-secureTokenStatus", name]:
                return f"Secure token is {self.token} for user {name}\n"
        return None

    def _id(self, *words, given=None):
        if words == ("-un",):
            return f"{self.account}\n"
        name = words[-1] if len(words) > 1 else self.account
        if name not in self.users:
            return False
        if words[0] == "-u":
            return "501\n" if name == "tester" else "502\n"
        return " ".join(sorted(self.users[name])) + "\n"

    def _diskutil(self, *words, given=None):
        match words:
            case ["info", "-plist", "/"]:
                return plistlib.dumps(self.start_up_info).decode()
            case ["info", "-plist", path]:
                return plistlib.dumps(self._info(path)).decode()
            case ["apfs", "list", "-plist"]:
                return plistlib.dumps(
                    {
                        "Containers": [
                            {
                                "ContainerReference": container,
                                "CapacityCeiling": 1_000_000_000_000,
                                "Volumes": [
                                    {
                                        "Name": v.name,
                                        "APFSVolumeUUID": identity,
                                        "Roles": list(v.roles),
                                        "DeviceIdentifier": v.device,
                                        "CapacityInUse": v.used,
                                        "CapacityQuota": v.limit,
                                    }
                                    for identity, v in self.volumes.items()
                                    if v.container == container
                                ],
                            }
                            for container in ("disk3", "disk9")
                        ]
                    }
                ).decode()
            case ["apfs", "addVolume", "disk3", "APFS", name, *rest]:
                assert rest == ["-quota", "150g"]
                assert name not in {v.name for v in self.volumes.values()}
                self.make_volume(name, "tester:staff")
            case ["mount", identity]:
                volume = self.volumes[identity]
                volume.is_mounted = True
                self.files |= self.hidden
            case ["apfs", "deleteVolume", identity]:
                volume = self.volumes.pop(identity, None)
                if volume is None:
                    return False
                path = f"/Volumes/{volume.name}"
                self.excluded.discard(path)
                for found in self._under(path) if volume.is_mounted else ():
                    del self.files[found]
            case ["enableOwnership", _]:
                pass
            case _:
                raise AssertionError(words)
        return None

    def _info(self, asked):
        for identity, volume in self.volumes.items():
            path = f"/Volumes/{volume.name}"
            if asked in self.unknown_to_info:
                break
            is_at_the_path = volume.is_mounted and asked == path
            if is_at_the_path or asked == identity:
                group = {"APFSVolumeGroupID": volume.group}
                return {
                    "MountPoint": path if volume.is_mounted else "",
                    "VolumeUUID": identity,
                    **(group if volume.group else {}),
                }
        return {"Error": True, "ExitCode": 1}

    def _tmutil(self, *words, given=None):
        match words:
            case ["addexclusion" | "removeexclusion", *_] if (
                self.tmutil_refuses or not self.has_full_disk_access
            ):
                return False
            case ["addexclusion", "-v", path]:
                self.excluded.add(path)
            case ["removeexclusion", "-v", path]:
                self.excluded.discard(path)
            case ["isexcluded", path]:
                if path not in self.files:
                    return f"[UNKNOWN]   {path}\n"
                word = "Excluded" if path in self.excluded else "Included"
                return f"[{word}]  {path}\n"
        return None

    def _chown(self, *words, given=None):
        *options, owner, path = words
        for found in self._under(path) if "-R" in options else [path]:
            self.files[found].owner = owner

    def _chmod(self, *words, given=None):
        *options, mode, path = words
        for found in self._under(path) if "-R" in options else [path]:
            entry = self.files[found]
            entry.mode = entry.mode & ~0o022 if mode == "go-w" else int(mode, 8)

    def _install(self, *words, given=None):
        match words:
            case ["-d", "-o", owner, "-g", group, "-m", mode, *paths]:
                for path in paths:
                    old = self.files.get(path)
                    self.add(
                        path,
                        old.content if old else "",
                        f"{owner}:{group}",
                        int(mode, 8),
                    )

    def _cp(self, *words, given=None):
        *sources, target = [w for w in words if not w.startswith("-")]
        target = target.rstrip("/")
        for source in sources:
            if source not in self.files:
                return False
            name = source.rsplit("/", 1)[-1]
            inside = target in self.files and (
                target.endswith("install") or "ci-vm-log." in target
            )
            path = f"{target}/{name}" if inside else target
            if path in self.links:
                self.add(self.links[path], self.files[source].content)
                continue
            self.add(path, self.files[source].content, "root:wheel", 0o644)
            if source in self.links:
                self.links[path] = self.links[source]
        return True

    def _mktemp(self, *words, given=None):
        option, template = words
        assert option == "-d"
        self.new_folders += 1
        path = template.replace("XXXXXX", str(self.new_folders))
        self.add(path, "", "root:wheel", 0o700)
        return f"{path}\n"

    def _rmdir(self, path, given=None):
        if self._under(path) != [path]:
            return False
        del self.files[path]
        return True

    def _shasum(self, *words, given=None):
        return "".join(
            f"{self.files[path].content}  {path}\n" for path in words[2:]
        )

    def _tar(self, *words, given=None):
        [archive] = [word for word in words if word.endswith(".tar.gz")]
        folder = words[words.index("-C") + 1]
        is_roots = "--no-same-owner" in words
        owner = "root:wheel" if is_roots else "runner:staff"
        mode = 0o755 if "--no-same-permissions" in words else 0o775
        name = archive.rsplit("/", 1)[-1].removesuffix(".tar.gz")
        made = {
            "tart": ["tart.app/Contents/MacOS/tart"],
            "python": ["python/bin/python3"],
            "softnet": ["softnet"],
            "program": [
                "program/COMMIT",
                "program/ci-vm",
                "make-base-image",
                "make-job-image",
            ],
        }[name]
        for path in made:
            content = "c" * 40 if path.endswith("COMMIT") else ""
            self.add(f"{folder}/{path}", content, owner, mode)

    def _tee(self, *words, given=None):
        self.add(words[0], given, "root:wheel", 0o644)

    def _rm(self, *words, given=None):
        for path in words[1:]:
            for found in self._under(path):
                del self.files[found]

    def _mv(self, source, target, given=None):
        assert target not in self.files
        for found in self._under(source):
            self.files[target + found[len(source) :]] = self.files.pop(found)

    def _plutil(self, *words, given=None):
        assert words == ("-lint", BACKUP_SETTINGS)
        return self.has_full_disk_access and self.exists(BACKUP_SETTINGS)

    def _sw_vers(self, *words, given=None):
        assert words == ("-productVersion",)
        return f"{self.macos}\n"

    def _stat(self, *words, given=None):
        path = words[-1]
        if words[:3] == ("-L", "-f", "%Sd"):
            assert path == self.home
            return f"{self.device_of_the_home}\n"
        if path not in self.files:
            return False
        entry = self.files[path]
        owner, _, group = entry.owner.partition(":")
        told = {
            "%Su": owner,
            "%Sg": group,
            "%Mp": f"{entry.mode >> 9:o}",
            "%Lp": f"{entry.mode & 0o777:o}",
        }
        return re.sub("%..", lambda part: told[part[0]], words[1]) + "\n"

    def _find(self, *words, given=None):
        root = words[0]
        if words[1:] == ("-maxdepth", "0", "-type", "d"):
            is_one = root in self.files and root not in self.links
            return f"{root}\n" if is_one else ""
        if "-user" in words and "root" not in words:
            return ""
        return "".join(
            f"{path}\n"
            for path in self._under(root)
            if not path.startswith(f"{root}/run")
            and (
                not self.files[path].owner.startswith("root:")
                or self.files[path].mode & 0o022
            )
        )

    def _pkill(self, *words, given=None):
        killed = bool(self.processes)
        self.kills_needed -= 1
        if self.kills_needed <= 0:
            self.processes = self.services = set()
        return killed

    def _ps(self, *words, given=None):
        running = self.processes | (
            self.services if "ci-vm" in self.users else set()
        )
        return "root root /sbin/launchd\n" + "".join(
            f"ci-vm ci-vm {p}\n" for p in sorted(running)
        )

    def _launchctl(self, *words, given=None):
        return bool(self.processes)

    def _crontab(self, *words, given=None):
        assert words == ("-u", "ci-vm", "-r")
        if given is None:
            self.unanswered_questions += 1
            return True
        had_some, self.timed_programs = self.timed_programs, False
        return had_some

    def _pwpolicy(self, *words, given=None):
        match words:
            case ["-u", name, "-disableuser"]:
                self.cannot_sign_in.add(name)

    def _ifconfig(self, *words, given=None):
        match words:
            case ["lo0", "alias", address, *_]:
                self.aliases.add(address)
            case ["lo0", "-alias", address]:
                self.aliases.discard(address)
            case ["lo0"]:
                return "".join(
                    f"\tinet {a} netmask 0xffffffff\n" for a in self.aliases
                )
            case ["-a"]:
                return (
                    "en0: flags=1<UP>\n\tinet 192.168.7.20 netmask 0xffffff00\n"
                    + self.cards
                )
        return None

    def _netstat(self, *words, given=None):
        return ROUTES_OF_VERSION_6_WITHOUT_A_NETWORK + self.way_out_of_version_6

    def _route(self, *words, given=None):
        return self.way_out if self.online else False

    def _defaults(self, *words, given=None):
        match words:
            case ["export", _, "-"]:
                return plistlib.dumps(self.settings).decode()
            case ["delete", _, name]:
                self.settings.pop(name)
        return None

    def _gh(self, *words, given=None):
        match words:
            case ["variable", "list", *_]:
                return "".join(f"{name}\n" for name in self.variables)
            case ["variable", "delete", name]:
                self.variables.discard(name)
            case ["api", *_]:
                return "0\n"
        return None

    def _arp(self, *words, given=None):
        return NEIGHBOURS

    def _cat(self, *words, given=None):
        return True


def secrets_in(commands) -> list[str]:
    return [
        word
        for words in commands
        for word in words
        if re.search(r"password|token|secret", word)
        and not word.startswith("-")
    ]
