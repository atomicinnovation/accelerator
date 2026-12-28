"""Whether the canary is built as the release jobs build the seamed crates.

A property proven on the test-loopback canary holds for the seamed binaries
only while they match. Each reader refuses a source it does not model
rather than guessing past it.

Two sources are read where the reader runs, not on the release runner: the
cargo config files above ``cli/`` and under ``CARGO_HOME``, which assumes
the release runner adds none. Profile and rustflags variables set by
``mise.toml`` or by a task module are left to the cache rule, which refuses
them; that is why ``jdx/mise-action`` is among the admitted actions.
"""

import re
import tomllib
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Self

from tasks.shared.cargo_command import CargoCommand
from tasks.shared.ci_timing.workflow import (
    PRERELEASE_JOB_KEY,
    RELEASE_JOB_KEY,
    Environment,
    UnreadableEnvironment,
    Workflow,
    WorkflowJob,
    WorkflowStep,
)

DEBUG_ASSERTIONS_UNDER_GUARD = True

_RELEASE_VARIABLE = "CARGO_PROFILE_RELEASE_"
_PACKAGE_VARIABLE = f"{_RELEASE_VARIABLE}PACKAGE_"
_PACKAGE_NAME = re.compile(r"[A-Za-z0-9_-]+")
_PREPARE_STEP = re.compile(r"\bmise run (?:pre)?release:prepare\b")
_RUSTFLAGS_VARIABLE = re.compile(
    r"\b(?:RUSTFLAGS|CARGO_ENCODED_RUSTFLAGS|CARGO_BUILD_RUSTFLAGS"
    r"|CARGO_TARGET_\w+_RUSTFLAGS)\b"
)
_CONFIG_FILE_NAMES = ("config.toml", "config")
RELEASE_BUILDING_JOB_KEYS = (PRERELEASE_JOB_KEY, RELEASE_JOB_KEY)
_ACTIONS_SETTING_NO_BUILD_VARIABLE = frozenset(
    {
        "actions/attest-build-provenance",
        "actions/checkout",
        "actions/create-github-app-token",
        "actions/download-artifact",
        "jdx/mise-action",
        "Swatinem/rust-cache",
    }
)
_UNSET_CARGO_HOME = Path.home() / ".cargo"

_MARKER_CONCATENATION = re.compile(
    r'concat!\(\s*"[^"]*",\s*\$binary,\s*"(?P<suffix>[^"]+)"\s*\)'
)
_GUARD_CONDITION = re.compile(
    r"#\[cfg\((?P<condition>[^\n]+)\)\]\s*compile_error!"
)
_MARKER_FEATURE = re.compile(
    r'#\[cfg\(feature = "(?P<feature>[^"]+)"\)\]\s*const TEST_LOOPBACK_MARKER'
)
_OWN_MARKER = re.compile(
    r"\b(?:const|static)\s+(?:mut\s+)?TEST_LOOPBACK_MARKER\b"
)
_SEAM_DECLARATION = "test_loopback_seam::declare!("


class UnmodelledProfileSourceError(Exception): ...


class UnreadableReleaseBuildError(Exception): ...


def _opt_level(value: object) -> str:
    return str(value)


def _lto(value: object) -> str:
    spelled = str(value).lower()
    return {"true": "fat"}.get(spelled, spelled)


def _strip(value: object) -> str:
    spelled = str(value).lower()
    return {"true": "symbols", "false": "none"}.get(spelled, spelled)


def _codegen_units(value: object) -> int:
    return int(str(value))


def _debug_assertions(value: object) -> bool:
    return str(value).lower() == "true"


_ATTRIBUTES = (
    "opt-level",
    "lto",
    "strip",
    "codegen-units",
    "debug-assertions",
)


def _variable_spelling(name: str) -> str:
    return name.replace("-", "_").upper()


@dataclass(frozen=True)
class ReleaseProfile:
    opt_level: str
    lto: str
    strip: str
    codegen_units: int
    debug_assertions: bool

    @classmethod
    def of(cls, settings: Mapping[str, object]) -> Self:
        return cls(
            opt_level=_opt_level(settings["opt-level"]),
            lto=_lto(settings["lto"]),
            strip=_strip(settings["strip"]),
            codegen_units=_codegen_units(settings["codegen-units"]),
            debug_assertions=_debug_assertions(settings["debug-assertions"]),
        )

    def attributes(self) -> Iterator[tuple[str, object]]:
        for field in fields(self):
            yield field.name.replace("_", "-"), getattr(self, field.name)


_STRIP_UNDER_A_PACKAGE_OVERRIDE = "debuginfo"

CARGO_RELEASE_DEFAULTS: Mapping[str, object] = {
    "opt-level": 3,
    "lto": False,
    "strip": "debuginfo",
    "codegen-units": 16,
    "debug-assertions": False,
}


def effective_release_profile(
    package: str, manifest: Path, environment: Mapping[str, str]
) -> ReleaseProfile:
    _refuse_profile_sources_in_config(manifest.parent, environment)
    release = _manifest_release_profile(manifest)
    settings = {
        **CARGO_RELEASE_DEFAULTS,
        **_modelled(release, f"{manifest} [profile.release]"),
        **_release_variables(environment),
    }
    if package in release.get("package", {}):
        settings |= {
            "strip": _STRIP_UNDER_A_PACKAGE_OVERRIDE,
            **_modelled(
                release["package"][package], f"{manifest} package {package}"
            ),
        }
    return ReleaseProfile.of(settings)


def _manifest_release_profile(manifest: Path) -> dict[str, Any]:
    release = tomllib.loads(manifest.read_text()).get("profile", {})
    release = release.get("release", {})
    for unmodelled in ("inherits", "build-override"):
        if unmodelled in release:
            raise UnmodelledProfileSourceError(
                f"{manifest}: [profile.release] sets {unmodelled}"
            )
    packages = release.get("package", {})
    if "*" in packages:
        raise UnmodelledProfileSourceError(
            f'{manifest}: [profile.release.package."*"] applies to every '
            "dependency"
        )
    for name, overrides in packages.items():
        source = f"{manifest} [profile.release.package.{name}]"
        if not _PACKAGE_NAME.fullmatch(name):
            raise UnmodelledProfileSourceError(
                f"{source} is keyed by a package ID spec, not a package name"
            )
        if "lto" in overrides:
            raise UnmodelledProfileSourceError(
                f"{source} sets lto, which cargo refuses in a package override"
            )
        _modelled(overrides, source)
    return release


def _modelled(table: Mapping[str, Any], source: str) -> dict[str, Any]:
    unmodelled = sorted(set(table) - set(_ATTRIBUTES) - {"package"})
    if unmodelled:
        raise UnmodelledProfileSourceError(
            f"{source} sets {', '.join(unmodelled)}"
        )
    return {key: value for key, value in table.items() if key in _ATTRIBUTES}


def _release_variables(environment: Mapping[str, str]) -> dict[str, str]:
    spellings = {_variable_spelling(name): name for name in _ATTRIBUTES}
    general: dict[str, str] = {}
    for variable, value in environment.items():
        if not variable.startswith(_RELEASE_VARIABLE):
            continue
        attribute = spellings.get(variable.removeprefix(_RELEASE_VARIABLE))
        if attribute is None:
            raise UnmodelledProfileSourceError(
                f"{variable} is not modelled: cargo reads no package "
                "override from the environment unless a config file names "
                "the package, and no other profile key is modelled"
                if variable.startswith(_PACKAGE_VARIABLE)
                else f"{variable} is not modelled"
            )
        general[attribute] = value
    return general


def _refuse_profile_sources_in_config(
    start: Path, environment: Mapping[str, str]
) -> None:
    cargo_home = Path(environment.get("CARGO_HOME") or _UNSET_CARGO_HOME)
    candidates = [
        directory / ".cargo" / name
        for directory in (start, *start.parents)
        for name in _CONFIG_FILE_NAMES
    ] + [cargo_home / name for name in _CONFIG_FILE_NAMES]
    for config in candidates:
        if config.is_file():
            _refuse_profile_source_in(config)


def _refuse_profile_source_in(config: Path) -> None:
    settings = tomllib.loads(config.read_text())
    targets = settings.get("target", {})
    if (
        "profile" in settings
        or "rustflags" in settings.get("build", {})
        or any("rustflags" in target for target in targets.values())
    ):
        raise UnmodelledProfileSourceError(
            f"{config} sets a profile or rustflags, which the release "
            "fidelity check does not model"
        )


def profile_mismatches(
    canary: str,
    seamed_packages: Sequence[str],
    manifest: Path,
    canary_environment: Mapping[str, str],
    release_environment: Mapping[str, str],
) -> list[str]:
    built = effective_release_profile(canary, manifest, canary_environment)
    shipped_profiles = {
        package: effective_release_profile(
            package, manifest, release_environment
        )
        for package in seamed_packages
    }
    mismatches = [
        f"{attribute}: the canary builds {_spelled(value)}, "
        f"{package} ships {_spelled(shipped_value)}"
        for package, shipped in shipped_profiles.items()
        for (attribute, value), (_, shipped_value) in zip(
            built.attributes(), shipped.attributes(), strict=True
        )
        if attribute != "debug-assertions" and value != shipped_value
    ]
    if built.debug_assertions != DEBUG_ASSERTIONS_UNDER_GUARD:
        mismatches.append(
            "debug-assertions: the canary builds "
            f"{_spelled(built.debug_assertions)}, the guard needs "
            f"{_spelled(DEBUG_ASSERTIONS_UNDER_GUARD)}"
        )
    mismatches.extend(
        f"debug-assertions: {package} ships "
        f"{_spelled(DEBUG_ASSERTIONS_UNDER_GUARD)}, which disarms the "
        "compile guard"
        for package, shipped in shipped_profiles.items()
        if shipped.debug_assertions == DEBUG_ASSERTIONS_UNDER_GUARD
    )
    return mismatches


def _spelled(value: object) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


@dataclass(frozen=True)
class ReleaseBuildEnvironment:
    overrides: Mapping[str, str]

    @classmethod
    def read(cls, workflow: Workflow, cross_compile: CargoCommand) -> Self:
        _refuse_config_override(cross_compile)
        found = {
            tuple(sorted(overrides.items()))
            for job in _release_jobs(workflow)
            for overrides in _prepare_step_overrides(workflow, job)
        }
        if len(found) > 1:
            raise UnreadableReleaseBuildError(
                f"the release jobs disagree on their profile overrides: "
                f"{sorted(found)}"
            )
        (overrides,) = found
        return cls(dict(overrides))


def _refuse_config_override(cross_compile: CargoCommand) -> None:
    arguments = cross_compile.arguments
    if "--config" in arguments or any(
        argument.startswith("--config=") for argument in arguments
    ):
        raise UnreadableReleaseBuildError(
            "the shipped cross-compile carries a config override the "
            "fidelity check cannot model"
        )


def _release_jobs(workflow: Workflow) -> Iterator[WorkflowJob]:
    for key in RELEASE_BUILDING_JOB_KEYS:
        job = workflow.job_keyed(key)
        if job is None or not _prepare_steps(job):
            raise UnreadableReleaseBuildError(
                f"the {key} job runs no prerelease:prepare or "
                "release:prepare step"
            )
        yield job


def _prepare_steps(job: WorkflowJob) -> list[WorkflowStep]:
    return [
        step
        for step in job.steps
        if step.run is not None and _PREPARE_STEP.search(step.run)
    ]


def _prepare_step_overrides(
    workflow: Workflow, job: WorkflowJob
) -> Iterator[dict[str, str]]:
    _refuse_build_variables_set_by_steps(job)
    for step in _prepare_steps(job):
        environment = {
            **_readable(workflow.env, "the workflow"),
            **_readable(job.env, f"job {job.key}"),
            **_readable(step.env, f"a step of job {job.key}"),
        }
        rustflags = sorted(
            name for name in environment if _RUSTFLAGS_VARIABLE.fullmatch(name)
        )
        if rustflags:
            raise UnreadableReleaseBuildError(
                f"job {job.key} sets {', '.join(rustflags)}"
            )
        yield {
            name: value
            for name, value in environment.items()
            if name.startswith(_RELEASE_VARIABLE)
        }


def _readable(
    environment: Environment | UnreadableEnvironment, owner: str
) -> dict[str, str]:
    if isinstance(environment, UnreadableEnvironment):
        raise UnreadableReleaseBuildError(
            f"{owner} gives its env as {environment.expression}, which the "
            "fidelity check cannot read"
        )
    return dict(environment)


def _refuse_build_variables_set_by_steps(job: WorkflowJob) -> None:
    for step in job.steps:
        script = step.run or ""
        if _RELEASE_VARIABLE in script or _RUSTFLAGS_VARIABLE.search(script):
            raise UnreadableReleaseBuildError(
                f"a step script of job {job.key} names a profile or rustflags "
                "variable, which it may set inline, by export or through "
                "$GITHUB_ENV"
            )
        action = (step.uses or "").partition("@")[0]
        if action and action not in _ACTIONS_SETTING_NO_BUILD_VARIABLE:
            raise UnreadableReleaseBuildError(
                f"job {job.key} uses {action}, which the fidelity check does "
                "not know to set no profile or rustflags variable"
            )


@dataclass(frozen=True)
class MarkerMechanism:
    marker_suffix: str
    feature: str
    guard_condition: str

    @classmethod
    def read(cls, seam_source: Path) -> Self:
        text = seam_source.read_text()
        suffix = _MARKER_CONCATENATION.search(text)
        condition = _GUARD_CONDITION.search(text)
        feature = _MARKER_FEATURE.search(text)
        if suffix is None or condition is None or feature is None:
            raise UnreadableReleaseBuildError(
                f"{seam_source} does not write its marker, feature and "
                "compile_error! condition in the form the fidelity check reads"
            )
        return cls(suffix["suffix"], feature["feature"], condition["condition"])

    @property
    def expected_guard_condition(self) -> str:
        return f'all(feature = "{self.feature}", not(debug_assertions))'


def seam_mismatches(
    mechanism: MarkerMechanism,
    canary_source: Path,
    seamed_manifests: Sequence[Path],
    *,
    scan_marker: bytes,
) -> list[str]:
    mismatches = []
    if scan_marker.decode() not in mechanism.marker_suffix:
        mismatches.append(
            f"marker suffix {mechanism.marker_suffix} does not hold the "
            f"release scan's {scan_marker.decode()}"
        )
    canary_manifest = canary_source.parent.parent / "Cargo.toml"
    mismatches.extend(
        f"{manifest.parent.name} declares no {mechanism.feature} feature"
        for manifest in (canary_manifest, *seamed_manifests)
        if mechanism.feature
        not in tomllib.loads(manifest.read_text()).get("features", {})
    )
    if mechanism.guard_condition != mechanism.expected_guard_condition:
        mismatches.append(
            f"compile_error! condition {mechanism.guard_condition} is not "
            f"{mechanism.expected_guard_condition}"
        )
    canary = canary_source.read_text()
    if _OWN_MARKER.search(canary):
        mismatches.append("the canary defines its own TEST_LOOPBACK_MARKER")
    if _SEAM_DECLARATION not in canary:
        mismatches.append(
            "the canary does not invoke test_loopback_seam::declare!"
        )
    return mismatches
