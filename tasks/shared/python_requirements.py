import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum, auto


class PythonRequirementsError(Exception):
    pass


class UnsupportedPackageVersionError(PythonRequirementsError):
    pass


class DuplicateLockedPackageError(PythonRequirementsError):
    pass


class ReleasePhase(Enum):
    DEV = ".dev"
    ALPHA = "a"
    BETA = "b"
    CANDIDATE = "rc"
    FINAL = ""
    POST = ".post"


_PRE_RELEASE_PHASES = frozenset(
    {
        ReleasePhase.DEV,
        ReleasePhase.ALPHA,
        ReleasePhase.BETA,
        ReleasePhase.CANDIDATE,
    }
)
_VERSION = re.compile(
    r"(?P<release>[0-9]+(?:\.[0-9]+)*)"
    r"(?:(?P<phase>\.dev|a|b|rc|\.post)(?P<phase_number>[0-9]+))?"
)


@dataclass(frozen=True)
class PackageVersion:
    release: tuple[int, ...]
    phase: ReleasePhase
    phase_number: int

    @classmethod
    def parse(cls, text: str) -> PackageVersion:
        version = _VERSION.fullmatch(text)
        if version is None:
            raise UnsupportedPackageVersionError(
                f"{text!r} is not a supported package version"
            )
        return cls(
            release=_without_trailing_zeros(
                tuple(int(part) for part in version["release"].split("."))
            ),
            phase=ReleasePhase(version["phase"] or ""),
            phase_number=int(version["phase_number"] or 0),
        )

    def next_breaking_release(self) -> PackageVersion:
        major, minor = (*self.release, 0)[:2]
        return PackageVersion(
            release=(0, minor + 1) if major == 0 else (major + 1,),
            phase=ReleasePhase.FINAL,
            phase_number=0,
        )

    @property
    def is_pre_release(self) -> bool:
        return self.phase in _PRE_RELEASE_PHASES


def _without_trailing_zeros(release: tuple[int, ...]) -> tuple[int, ...]:
    while len(release) > 1 and release[-1] == 0:
        release = release[:-1]
    return release


@dataclass(frozen=True)
class RangedRequirement:
    name: str
    floor: PackageVersion
    ceiling: PackageVersion


@dataclass(frozen=True)
class ExactRequirement:
    name: str
    version: PackageVersion


@dataclass(frozen=True)
class UnrecognisedRequirement:
    text: str


type DeclaredRequirement = (
    RangedRequirement | ExactRequirement | UnrecognisedRequirement
)

_REQUIREMENT = re.compile(
    r"\s*(?P<name>[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)"
    r"\s*(?P<bounds>[<>=].*)"
)
_BOUND = re.compile(r"\s*(?P<operator>>=|<|==)\s*(?P<version>[^\s<>=]+)\s*")


def parse(requirement: str) -> DeclaredRequirement:
    unrecognised = UnrecognisedRequirement(requirement)
    declared = _REQUIREMENT.fullmatch(requirement)
    if declared is None:
        return unrecognised
    name = _normalised(declared["name"])
    match [_bound(part) for part in declared["bounds"].split(",")]:
        case [(">=", floor), ("<", ceiling)] | [("<", ceiling), (">=", floor)]:
            return RangedRequirement(name, floor=floor, ceiling=ceiling)
        case [("==", version)]:
            return ExactRequirement(name, version)
        case _:
            return unrecognised


def _bound(text: str) -> tuple[str, PackageVersion] | None:
    bound = _BOUND.fullmatch(text)
    if bound is None:
        return None
    try:
        return bound["operator"], PackageVersion.parse(bound["version"])
    except UnsupportedPackageVersionError:
        return None


def _normalised(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


class Departure(Enum):
    FLOOR_IS_NOT_THE_LOCKED_VERSION = auto()
    CEILING_IS_NOT_THE_NEXT_BREAKING_RELEASE = auto()
    EXACT_PIN_IS_NOT_THE_LOCKED_VERSION = auto()
    UNRECOGNISED = auto()


def departures(
    requirement: DeclaredRequirement, locked: PackageVersion
) -> tuple[Departure, ...]:
    match requirement:
        case RangedRequirement(floor=floor, ceiling=ceiling):
            found = []
            if floor != locked:
                found.append(Departure.FLOOR_IS_NOT_THE_LOCKED_VERSION)
            if ceiling != locked.next_breaking_release():
                found.append(Departure.CEILING_IS_NOT_THE_NEXT_BREAKING_RELEASE)
            return tuple(found)
        case ExactRequirement(version=version):
            if version == locked:
                return ()
            return (Departure.EXACT_PIN_IS_NOT_THE_LOCKED_VERSION,)
        case UnrecognisedRequirement():
            return (Departure.UNRECOGNISED,)


@dataclass(frozen=True)
class Manifest:
    groups: Mapping[str, tuple[DeclaredRequirement, ...]]
    outside_the_groups: Mapping[str, object]

    @classmethod
    def parse(cls, text: str) -> Manifest:
        document = tomllib.loads(text)
        groups = document.pop("dependency-groups", {})
        return cls(
            groups={
                group: tuple(_declared(entry) for entry in entries)
                for group, entries in groups.items()
            },
            outside_the_groups=document,
        )


def _declared(entry: object) -> DeclaredRequirement:
    if isinstance(entry, str):
        return parse(entry)
    return UnrecognisedRequirement(str(entry))


@dataclass(frozen=True)
class LockedPackage:
    name: str
    version: PackageVersion


@dataclass(frozen=True)
class Lockfile:
    packages: Mapping[str, LockedPackage]

    @classmethod
    def parse(cls, text: str) -> Lockfile:
        packages: dict[str, LockedPackage] = {}
        for entry in tomllib.loads(text).get("package", []):
            if "virtual" in entry["source"]:
                continue
            name = _normalised(entry["name"])
            if name in packages:
                raise DuplicateLockedPackageError(
                    f"{name} is locked more than once"
                )
            try:
                version = PackageVersion.parse(entry["version"])
            except UnsupportedPackageVersionError as error:
                raise UnsupportedPackageVersionError(
                    f"{name} is locked at a version that cannot be read: "
                    f"{error}"
                ) from error
            packages[name] = LockedPackage(name, version)
        return cls(packages)
