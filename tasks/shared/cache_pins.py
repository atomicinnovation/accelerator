import argparse
import ast
import dataclasses
import hashlib
import json
import re
import sys
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path

from tasks.shared.paths import CLI_WORKSPACE_CARGO_TOML, REPO_ROOT

_SAFE_VERSION = re.compile(r"[A-Za-z0-9.+_-]+")


class CachePinsError(Exception):
    pass


class UnknownRustCacheJobError(CachePinsError):
    pass


class PinNotFoundError(CachePinsError):
    pass


class UnsafePinVersionError(CachePinsError):
    pass


@dataclasses.dataclass(frozen=True)
class Pin:
    tool: str
    version: str

    def __post_init__(self) -> None:
        if not _SAFE_VERSION.fullmatch(self.version):
            raise UnsafePinVersionError(
                f"{self.tool} is pinned to {self.version!r}, which a cache key "
                f"cannot carry safely"
            )


@dataclasses.dataclass(frozen=True)
class RustModuleConstant:
    name: str


@dataclasses.dataclass(frozen=True)
class MiseTool:
    name: str


@dataclasses.dataclass(frozen=True)
class UvLockPackage:
    name: str


@dataclasses.dataclass(frozen=True)
class PinLocation:
    tool: str
    source: RustModuleConstant | MiseTool | UvLockPackage


@dataclasses.dataclass(frozen=True)
class PinSources:
    mise_toml: Path
    rust_pins: Path
    uv_lock: Path

    def read(self, location: PinLocation) -> Pin:
        match location.source:
            case RustModuleConstant(name):
                version = _module_constant(self.rust_pins, name)
            case MiseTool(name):
                version = _mise_tool_version(self.mise_toml, name)
            case UvLockPackage(name):
                version = _locked_package_version(self.uv_lock, name)
        if version is None:
            raise PinNotFoundError(
                f"no {location.tool} pin found for {location.source}"
            )
        return Pin(location.tool, version)


def _module_constant(module: Path, name: str) -> str | None:
    for statement in ast.parse(module.read_text()).body:
        match statement:
            case ast.Assign(
                targets=[ast.Name(id=target)],
                value=ast.Constant(value=str() as value),
            ) if target == name:
                return value
    return None


def _mise_tool_version(mise_toml: Path, name: str) -> str | None:
    match tomllib.loads(mise_toml.read_text()).get("tools", {}).get(name):
        case str() as version:
            return version
        case {"version": str() as version}:
            return version
    return None


def _locked_package_version(uv_lock: Path, name: str) -> str | None:
    for package in tomllib.loads(uv_lock.read_text()).get("package", []):
        if package.get("name") == name:
            return package.get("version")
    return None


REPOSITORY_PIN_SOURCES = PinSources(
    mise_toml=REPO_ROOT / "mise.toml",
    rust_pins=REPO_ROOT / "tasks/shared/rust.py",
    uv_lock=REPO_ROOT / "uv.lock",
)

HASHED_MANIFEST_SECTIONS = (
    ("profile",),
    ("patch",),
    ("workspace", "dependencies"),
)


def _table_at(
    document: Mapping[str, object], path: tuple[str, ...]
) -> object | None:
    table: object = document
    for key in path:
        if not isinstance(table, Mapping) or key not in table:
            return None
        table = table[key]
    return table


def manifest_hash(manifest: Path) -> str:
    parsed = tomllib.loads(manifest.read_text())
    sections = {
        ".".join(path): table
        for path in HASHED_MANIFEST_SECTIONS
        if (table := _table_at(parsed, path)) is not None
    }
    canonical = json.dumps(sections, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


CARGO_PUP = PinLocation("cargo-pup", RustModuleConstant("PUP_VERSION"))
CARGO_PUBLIC_API = PinLocation(
    "cargo-public-api", RustModuleConstant("PUBLIC_API_VERSION")
)
CARGO_ABOUT = PinLocation("cargo-about", RustModuleConstant("ABOUT_VERSION"))
CARGO_LLVM_COV = PinLocation(
    "cargo-llvm-cov", MiseTool("aqua:taiki-e/cargo-llvm-cov")
)
CARGO_ZIGBUILD = PinLocation("cargo-zigbuild", UvLockPackage("cargo-zigbuild"))
ZIGLANG = PinLocation("ziglang", UvLockPackage("ziglang"))

JOB_PINS: Mapping[str, tuple[PinLocation, ...]] = {
    "test-unit": (CARGO_LLVM_COV,),
    "check-architecture": (CARGO_PUP, CARGO_PUBLIC_API),
    "check-attribution": (CARGO_ABOUT,),
    "prerelease": (CARGO_ZIGBUILD, ZIGLANG),
    "release": (CARGO_ZIGBUILD, ZIGLANG),
}
RUST_CACHE_JOBS_WITHOUT_PINS = frozenset(
    {
        "test-integration",
        "test-e2e",
        "test-visual-regression",
        "check-visualiser-server",
        "check-cli",
    }
)
RUST_CACHE_JOBS = frozenset(JOB_PINS) | RUST_CACHE_JOBS_WITHOUT_PINS


def job_pins(job: str, sources: PinSources) -> tuple[Pin, ...]:
    if job not in RUST_CACHE_JOBS:
        raise UnknownRustCacheJobError(f"{job} has no rust-cache step")
    return tuple(sources.read(location) for location in JOB_PINS.get(job, ()))


def pin_fragment(job: str, sources: PinSources) -> str:
    return "".join(
        f"-{pin.tool}-{pin.version}" for pin in job_pins(job, sources)
    )


def key_input(job: str, manifest: Path, sources: PinSources) -> str:
    return manifest_hash(manifest) + pin_fragment(job, sources)


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m tasks.shared.cache_pins",
        description="Print a job's rust-cache key input as a step output.",
    )
    parser.add_argument("job", help="the workflow job id, as in $GITHUB_JOB")
    job = parser.parse_args(argv).job
    try:
        key = key_input(job, CLI_WORKSPACE_CARGO_TOML, REPOSITORY_PIN_SOURCES)
    except CachePinsError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"key={key}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
