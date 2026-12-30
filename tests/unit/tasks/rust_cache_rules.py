import dataclasses
import re
import tomllib
from collections.abc import Iterator, Mapping, Sequence
from enum import StrEnum, unique
from pathlib import Path
from typing import Self

from tasks.build import shipped_cli_cross_compile
from tasks.ci_experiment.job_token import MAIN_ONLY_JOB_TOKEN
from tasks.ci_experiment.mac_vm_label import asks_for_a_mac_vm
from tasks.shared.cache_pins import JOB_PINS, RUST_CACHE_JOBS, PinLocation
from tasks.shared.instrumented_build import parse_build_environment
from tasks.shared.targets import TARGETS
from tasks.shared.workflow_annotations import ANNOTATIONS_FILE_NAME
from tests.unit.tasks.cargo_manifests import dependencies, members
from tests.unit.tasks.mise_task_graph import (
    invoke_module,
    tasks_in_module,
    tasks_reached_by,
)
from tests.unit.tasks.task_call_graph import (
    ImportGraph,
    reaches_annotate,
    reaches_run_cargo,
)
from tests.unit.tasks.task_source_scan import (
    CommandWords,
    ConfigOverride,
    LiteralWord,
    SourceWord,
    TomlSetting,
    UnreadableValue,
    Word,
    build_environment_merges,
    cargo_invocations,
    config_overrides,
    environment_assignments,
)
from tests.unit.tasks.workflow_model import (
    CHECKOUT_ACTION_USES_PREFIX,
    MISE_ACTION_USES_PREFIX,
    RUST_CACHE_ACTION_USES_PREFIX,
    github_env_writes,
    index_of_step_using,
    index_of_step_with_id,
    steps_of,
    variables_set_by,
)

CACHE_PINS_OUTPUT = "${{ steps.cache-pins.outputs.key }}"
CACHE_HIT_OUTPUT = "${{ steps.rust-cache.outputs.cache-hit }}"
SIGNING_SECRET = "ACCELERATOR_RELEASE_SECRET_KEY"
HANDED_CACHE_HIT = "ACCELERATOR_RUST_CACHE_HIT"
HANDED_KEY_INPUTS = {
    "key": "ACCELERATOR_RUST_CACHE_KEY",
    "shared-key": "ACCELERATOR_RUST_CACHE_SHARED_KEY",
}
CACHE_PINS_COMMAND = (
    "mise exec -- uv run --frozen --only-group build "
    'python -m tasks.shared.cache_pins "$GITHUB_JOB" >> "$GITHUB_OUTPUT"'
)
JOB_ANNOTATIONS = f'"$RUNNER_TEMP/{ANNOTATIONS_FILE_NAME}"'
RAISE_JOB_ANNOTATIONS_COMMAND = (
    f"if [ -f {JOB_ANNOTATIONS} ]; then cat {JOB_ANNOTATIONS}; fi"
)
VERIFIED_RUST_CACHE_COMMIT = "c19371144df3bb44fab255c43d04cbc2ab54d1c4"
HASHED_PREFIXES = ("CARGO", "CC", "CFLAGS", "CXX", "CMAKE", "RUST")
NIGHTLY_INSTALL = "deps:install:nightly"
CARGO_HELPER = Path("tasks/shared/cargo.py")
UNREACHED_BY_CACHED_JOBS = "tasks.measure"
SHOW_ENV_CAPTURE = (
    Path(__file__).parent / "fixtures/rust-cache/llvm-cov-show-env.txt"
)

_FINGERPRINT_VARIABLE = re.compile(
    r"RUSTFLAGS|RUSTDOCFLAGS|CARGO_ENCODED_RUSTFLAGS|CARGO_BUILD_RUSTFLAGS"
    r"|CARGO_TARGET_[A-Z0-9_]+_RUSTFLAGS|CARGO_PROFILE_[A-Z0-9_]+"
    r"|CARGO_INCREMENTAL|CARGO_BUILD_TARGET"
)
_FINGERPRINT_ALIASES = {"__CARGO_LLVM_COV_RUSTC_WRAPPER_RUSTFLAGS": "RUSTFLAGS"}

NAMED_EXCEPTIONS: Mapping[tuple[str, str], tuple[str, ...]] = {
    ("test:unit:cli", "RUSTFLAGS"): ("cargo-llvm-cov",),
}


@unique
class Rule(StrEnum):
    KEY_INPUT_NOT_FROM_CACHE_PINS = (
        "a rust-cache key input is not the job's own cache-pins output"
    )
    HASHED_VARIABLE_SET_LATE = (
        "a variable rust-cache hashes is set after the rust-cache step"
    )
    TOOLCHAIN_INSTALLED_LATE = (
        "a toolchain the job's tasks use is installed after rust-cache"
    )
    FINGERPRINT_VARIABLE_IN_TASK = (
        "a task sets a variable cargo fingerprints, which no key input covers"
    )
    UNVERIFIED_RUST_CACHE_COMMIT = (
        "rust-cache is pinned to a commit nobody has verified"
    )
    CARGO_CALL_OUTSIDE_HELPER = (
        "a task runs a compiling cargo call outside the cargo helper"
    )
    CACHE_HIT_NOT_HANDED_TO_GUARD = (
        "no step hands the rust-cache hit and key input to the cargo guard "
        "before a step runs it"
    )
    CACHE_DELETION_NOT_PERMITTED = (
        "a job restoring the cargo cache may not delete a stale entry"
    )
    CHECKOUT_PERSISTS_WRITE_TOKEN = (
        "a job whose token may delete caches leaves it in the checkout"
    )
    GUARD_WITHOUT_JOB_TOKEN = (
        "a step running the cargo guard lacks the job token on main, or "
        "carries it off main"
    )
    JOB_TOKEN_BESIDE_SIGNING_SECRET = (
        "a step carrying the signing secret holds or can receive the job token"
    )
    FINGERPRINTED_CONFIG_IN_TASK = (
        "a task passes a --config that sets, or may set, a setting cargo "
        "fingerprints (a profile key, rustflags, rustdocflags, incremental "
        "or the build target), which no key input covers"
    )
    ANNOTATIONS_NOT_RAISED = (
        "a job running the cargo guard or another task that annotates does "
        "not end with an always() step printing the job's annotations"
    )
    CARGO_CACHE_IN_A_MAC_VM = (
        "a job in a VM on the maintainer's Mac has a cargo cache step or a "
        "right on caches"
    )


@dataclasses.dataclass(frozen=True)
class Finding:
    rule: Rule
    where: str


@dataclasses.dataclass(frozen=True)
class Repository:
    root: Path
    job_pins: Mapping[str, tuple[PinLocation, ...]]

    @classmethod
    def at(cls, root: Path) -> Self:
        return cls(root=root, job_pins=JOB_PINS)

    def pinned_tools(self, job: str) -> frozenset[str]:
        return frozenset(
            location.tool for location in self.job_pins.get(job, ())
        )


@dataclasses.dataclass(frozen=True)
class CachedJob:
    name: str
    definition: Mapping
    rust_cache: int

    @property
    def steps(self) -> Sequence[Mapping]:
        return steps_of(self.definition)

    @property
    def rust_cache_step(self) -> Mapping:
        return self.steps[self.rust_cache]

    @property
    def key_input(self) -> str:
        inputs = self.rust_cache_step.get("with") or {}
        return "shared-key" if "shared-key" in inputs else "key"

    def tasks_reached_before_rust_cache(self) -> frozenset[str]:
        return tasks_reached_by({"steps": self.steps[: self.rust_cache]})

    def steps_running_the_guard(self) -> list[int]:
        return [
            index
            for index, step in enumerate(self.steps)
            if index > self.rust_cache and _runs_the_guard(step)
        ]


def _runs_the_guard(step: Mapping) -> bool:
    return any(
        reaches_run_cargo(task) for task in tasks_reached_by({"steps": [step]})
    )


def rust_cache_findings(
    workflow: Mapping, repository: Repository
) -> list[Finding]:
    jobs = list(_cached_jobs(workflow))
    graph = ImportGraph.of(repository.root)
    return [
        *(finding for job in jobs for finding in _key_input_findings(job)),
        *(finding for job in jobs for finding in _late_variable_findings(job)),
        *(finding for job in jobs for finding in _late_toolchain_findings(job)),
        *_fingerprint_variable_findings(workflow, repository),
        *fingerprinted_config_findings(repository),
        *(finding for job in jobs for finding in _commit_findings(job)),
        *(finding for job in jobs for finding in _hand_over_findings(job)),
        *(finding for job in jobs for finding in _permission_findings(job)),
        *_checkout_findings(workflow),
        *(finding for job in jobs for finding in _job_token_findings(job)),
        *_annotation_findings(workflow, jobs),
        *_mac_vm_findings(workflow),
        *_signing_secret_findings(workflow),
        *_cargo_calls_outside_the_helper(repository),
        *(
            finding
            for job in jobs
            for finding in _unscanned_module_findings(job, graph)
        ),
    ]


def _cached_jobs(workflow: Mapping) -> Iterator[CachedJob]:
    for name in sorted(RUST_CACHE_JOBS):
        definition = workflow["jobs"].get(name, {})
        rust_cache = index_of_step_using(
            definition, RUST_CACHE_ACTION_USES_PREFIX
        )
        if rust_cache is not None:
            yield CachedJob(name, definition, rust_cache)


def _key_input_findings(job: CachedJob) -> Iterator[Finding]:
    inputs = job.rust_cache_step.get("with") or {}
    name = job.key_input
    if inputs.get(name) != CACHE_PINS_OUTPUT:
        yield Finding(
            Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
            f"{job.name}: rust-cache {name} is {inputs.get(name)!r}",
        )
    cache_pins = index_of_step_with_id(job.definition, "cache-pins")
    if cache_pins is None or cache_pins > job.rust_cache:
        yield Finding(
            Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
            f"{job.name}: no cache-pins step precedes rust-cache",
        )
    elif _normalised(job.steps[cache_pins].get("run", "")) != (
        CACHE_PINS_COMMAND
    ):
        yield Finding(
            Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
            f"{job.name}: the cache-pins step does not run "
            f"{CACHE_PINS_COMMAND!r}",
        )


def _normalised(command: str) -> str:
    return " ".join(command.split())


def _late_variable_findings(job: CachedJob) -> Iterator[Finding]:
    for step in job.steps[job.rust_cache + 1 :]:
        for variable in sorted(variables_set_by(step)):
            if variable.startswith(HASHED_PREFIXES):
                yield Finding(
                    Rule.HASHED_VARIABLE_SET_LATE,
                    f"{job.name}: {step.get('name', 'a step')!r} sets "
                    f"{variable} after rust-cache",
                )


def _late_toolchain_findings(job: CachedJob) -> Iterator[Finding]:
    mise_action = index_of_step_using(job.definition, MISE_ACTION_USES_PREFIX)
    if mise_action is None or mise_action > job.rust_cache:
        yield Finding(
            Rule.TOOLCHAIN_INSTALLED_LATE,
            f"{job.name}: stable is installed by mise-action after rust-cache",
        )
    if NIGHTLY_INSTALL in tasks_reached_by(job.definition) and (
        NIGHTLY_INSTALL not in job.tasks_reached_before_rust_cache()
    ):
        yield Finding(
            Rule.TOOLCHAIN_INSTALLED_LATE,
            f"{job.name}: nightly is installed after rust-cache",
        )


def _commit_findings(job: CachedJob) -> Iterator[Finding]:
    action = job.rust_cache_step["uses"]
    if action != RUST_CACHE_ACTION_USES_PREFIX + VERIFIED_RUST_CACHE_COMMIT:
        yield Finding(
            Rule.UNVERIFIED_RUST_CACHE_COMMIT, f"{job.name}: uses {action}"
        )


def _hand_over_findings(job: CachedJob) -> Iterator[Finding]:
    inputs = job.rust_cache_step.get("with") or {}
    expected = {
        HANDED_CACHE_HIT: CACHE_HIT_OUTPUT,
        HANDED_KEY_INPUTS[job.key_input]: inputs.get(job.key_input),
    }
    first_guarded = min(job.steps_running_the_guard(), default=len(job.steps))
    handed = next(
        (
            {
                name: value
                for name, value in github_env_writes(step).items()
                if name.startswith("ACCELERATOR_RUST_CACHE_")
            }
            for step in job.steps[job.rust_cache + 1 : first_guarded]
            if HANDED_CACHE_HIT in github_env_writes(step)
        ),
        None,
    )
    if handed is None:
        yield Finding(
            Rule.CACHE_HIT_NOT_HANDED_TO_GUARD,
            f"{job.name}: no step between rust-cache and the first step "
            "running the guard hands it the cache state",
        )
    elif handed != expected:
        yield Finding(
            Rule.CACHE_HIT_NOT_HANDED_TO_GUARD,
            f"{job.name}: the hand-over writes {handed}, not {expected}",
        )


def _permission_findings(job: CachedJob) -> Iterator[Finding]:
    if not _may_delete_caches(job.definition):
        yield Finding(
            Rule.CACHE_DELETION_NOT_PERMITTED,
            f"{job.name}: its permissions do not grant actions: write",
        )


def _may_delete_caches(job: Mapping) -> bool:
    permissions = job.get("permissions")
    return isinstance(permissions, Mapping) and (
        permissions.get("actions") == "write"
    )


def _runs_in_a_mac_vm(job: Mapping) -> bool:
    return asks_for_a_mac_vm((str(job.get("runs-on")),))


def _mac_vm_findings(workflow: Mapping) -> Iterator[Finding]:
    for name, job in workflow["jobs"].items():
        if not _runs_in_a_mac_vm(job):
            continue
        if index_of_step_using(job, RUST_CACHE_ACTION_USES_PREFIX) is not None:
            yield Finding(
                Rule.CARGO_CACHE_IN_A_MAC_VM, f"{name}: restores a cargo cache"
            )
        permissions = job.get("permissions")
        if not isinstance(permissions, Mapping) or "actions" in permissions:
            yield Finding(
                Rule.CARGO_CACHE_IN_A_MAC_VM, f"{name}: may touch caches"
            )


def _checkout_findings(workflow: Mapping) -> Iterator[Finding]:
    for name, job in workflow["jobs"].items():
        if not _may_delete_caches(job):
            continue
        for step in steps_of(job):
            inputs = step.get("with") or {}
            if step.get("uses", "").startswith(
                CHECKOUT_ACTION_USES_PREFIX
            ) and (inputs.get("persist-credentials") is not False):
                yield Finding(
                    Rule.CHECKOUT_PERSISTS_WRITE_TOKEN,
                    f"{name}: {step.get('name', 'a checkout')!r} does not "
                    "set persist-credentials: false",
                )


def _is_main_only_job_token(value: object) -> bool:
    return isinstance(value, str) and _normalised(value) == MAIN_ONLY_JOB_TOKEN


def _job_token_findings(job: CachedJob) -> Iterator[Finding]:
    for index in job.steps_running_the_guard():
        step = job.steps[index]
        token = (step.get("env") or {}).get("GH_TOKEN")
        if not _is_main_only_job_token(token):
            yield Finding(
                Rule.GUARD_WITHOUT_JOB_TOKEN,
                f"{job.name}: {step.get('name', 'a step')!r} sets GH_TOKEN "
                f"to {token!r}",
            )


def _annotation_findings(
    workflow: Mapping, cached_jobs: Sequence[CachedJob]
) -> Iterator[Finding]:
    guarded = {job.name for job in cached_jobs if job.steps_running_the_guard()}
    for name, job in workflow["jobs"].items():
        if name not in guarded and not _annotates(job):
            continue
        last = steps_of(job)[-1]
        if not (
            last.get("if") == "always()"
            and _normalised(last.get("run", ""))
            == RAISE_JOB_ANNOTATIONS_COMMAND
        ):
            yield Finding(
                Rule.ANNOTATIONS_NOT_RAISED,
                f"{name}: its last step is {last.get('name', 'unnamed')!r}",
            )


def _annotates(job: Mapping) -> bool:
    return any(reaches_annotate(task) for task in tasks_reached_by(job))


def _signing_secret_findings(workflow: Mapping) -> Iterator[Finding]:
    for name, job in workflow["jobs"].items():
        mise_exports_the_token = False
        for step in steps_of(job):
            if step.get("uses", "").startswith(MISE_ACTION_USES_PREFIX):
                token = (step.get("with") or {}).get("github_token")
                mise_exports_the_token |= token != ""
            environment = {
                **(workflow.get("env") or {}),
                **(job.get("env") or {}),
                **(step.get("env") or {}),
            }
            if SIGNING_SECRET not in environment:
                continue
            blanks_mise_token = (step.get("env") or {}).get(
                "MISE_GITHUB_TOKEN"
            ) == ""
            receives_mise_token = environment.get("MISE_GITHUB_TOKEN") or (
                mise_exports_the_token and not blanks_mise_token
            )
            if "GH_TOKEN" in environment or receives_mise_token:
                yield Finding(
                    Rule.JOB_TOKEN_BESIDE_SIGNING_SECRET,
                    f"{name}: {step.get('name', 'a step')!r} carries "
                    f"{SIGNING_SECRET} beside the job token",
                )


@dataclasses.dataclass(frozen=True)
class FingerprintSetting:
    variable: str
    setter: str
    where: str


def _fingerprint_variable_findings(
    workflow: Mapping, repository: Repository
) -> Iterator[Finding]:
    settings = [
        *_settings_in_task_modules(repository.root),
        *_settings_in_mise_toml(repository.root / "mise.toml"),
    ]
    for setting in settings:
        if not _is_named_exception(setting, workflow, repository):
            yield Finding(
                Rule.FINGERPRINT_VARIABLE_IN_TASK,
                f"{setting.where} sets {setting.variable} for {setting.setter}",
            )


def _fingerprint_variable(name: str) -> str | None:
    name = _FINGERPRINT_ALIASES.get(name, name)
    return name if _FINGERPRINT_VARIABLE.fullmatch(name) else None


def _show_env_variables() -> frozenset[str]:
    return frozenset(parse_build_environment(SHOW_ENV_CAPTURE.read_text()))


def _settings_in_task_modules(root: Path) -> Iterator[FingerprintSetting]:
    for relative, source in task_modules(root):
        assigned = [
            (assignment.variable, assignment.line)
            for assignment in environment_assignments(source)
        ] + [
            (variable, line)
            for line in build_environment_merges(source)
            for variable in sorted(_show_env_variables())
        ]
        for name, line in assigned:
            if (variable := _fingerprint_variable(name)) is not None:
                for setter in _setters_of(_module_name(relative)):
                    yield FingerprintSetting(
                        variable, setter, f"{relative}:{line}"
                    )


def _module_name(relative: Path) -> str:
    parts = relative.with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _setters_of(module: str) -> frozenset[str]:
    if module.startswith("tasks.shared"):
        return frozenset({module})
    return tasks_in_module(module) or frozenset({module})


def _settings_in_mise_toml(mise_toml: Path) -> Iterator[FingerprintSetting]:
    config = tomllib.loads(mise_toml.read_text())
    for name in config.get("env", {}):
        if (variable := _fingerprint_variable(name)) is not None:
            yield FingerprintSetting(variable, "every task", "mise.toml [env]")
    for task, definition in config.get("tasks", {}).items():
        for name in definition.get("env", {}):
            if (variable := _fingerprint_variable(name)) is not None:
                yield FingerprintSetting(
                    variable, task, f"mise.toml [tasks.{task!r}].env"
                )


def _is_named_exception(
    setting: FingerprintSetting, workflow: Mapping, repository: Repository
) -> bool:
    pins = NAMED_EXCEPTIONS.get((setting.setter, setting.variable))
    if pins is None:
        return False
    return all(
        set(pins) <= repository.pinned_tools(job)
        for job, definition in workflow["jobs"].items()
        if not _runs_in_a_mac_vm(definition)
        and setting.setter in tasks_reached_by(definition)
    )


def _cargo_calls_outside_the_helper(
    repository: Repository,
) -> Iterator[Finding]:
    for relative, source in task_modules(repository.root):
        if relative == CARGO_HELPER or (
            _module_name(relative) == UNREACHED_BY_CACHED_JOBS
        ):
            continue
        for invocation in cargo_invocations(source):
            yield Finding(
                Rule.CARGO_CALL_OUTSIDE_HELPER,
                f"{relative}:{invocation.line} runs {invocation.text!r}",
            )


def _unscanned_module_findings(
    job: CachedJob, graph: ImportGraph
) -> Iterator[Finding]:
    for task in sorted(tasks_reached_by(job.definition)):
        module = invoke_module(task)
        if module is not None and UNREACHED_BY_CACHED_JOBS in {
            module,
            *graph.modules_imported_by(module),
        }:
            yield Finding(
                Rule.CARGO_CALL_OUTSIDE_HELPER,
                f"{job.name}: {task} reaches {UNREACHED_BY_CACHED_JOBS}, "
                "whose cargo calls the rule does not scan",
            )


_ANY_SEGMENT = "*"
_INTERPOLATED = "{}"
_FINGERPRINTED_CONFIG_KEYS = (
    ("profile",),
    ("build", "rustflags"),
    ("build", "rustdocflags"),
    ("target", _ANY_SEGMENT, "rustflags"),
    ("build", "incremental"),
    ("build", "target"),
)
_PACKAGE_FLAGS = ("-p", "--package")
_EVERY_MEMBER_FLAGS = ("--workspace", "--all")
_NO_PACKAGE_NAMED = SourceWord("<no package named>")


def _may_set_fingerprinted_setting(override: ConfigOverride) -> bool:
    match override.value:
        case UnreadableValue():
            return True
        case TomlSetting(key=key):
            return any(
                _may_reach(key, fingerprinted)
                for fingerprinted in _FINGERPRINTED_CONFIG_KEYS
            )
    return False


def _may_reach(key: tuple[str, ...], fingerprinted: tuple[str, ...]) -> bool:
    return all(
        wanted in (_ANY_SEGMENT, segment) or _INTERPOLATED in segment
        for segment, wanted in zip(key, fingerprinted, strict=False)
    )


def _selected_packages(words: CommandWords) -> tuple[Word, ...]:
    selected: list[Word] = []
    for flag in _PACKAGE_FLAGS:
        selected.extend(words.values_of(flag))
        if words.words and words.words[-1] == LiteralWord(flag):
            selected.append(_NO_PACKAGE_NAMED)
        selected.extend(
            word for word in words.words_starting(flag) if word.text != flag
        )
    return tuple(selected)


def _selects_every_member(words: CommandWords) -> bool:
    return any(
        words.contains(LiteralWord(flag)) for flag in _EVERY_MEMBER_FLAGS
    )


def _compiles_only_workspace_members(root: Path, package: str) -> bool:
    workspace = root / "cli" / "Cargo.toml"
    try:
        crates = members(workspace)
    except OSError, KeyError, tomllib.TOMLDecodeError:
        return False
    pending, visited = [package], set()
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        crate = crates.get(current)
        if crate is None:
            return False
        try:
            manifest = tomllib.loads((crate / "Cargo.toml").read_text())
        except OSError, tomllib.TOMLDecodeError:
            return False
        for name, spec in dependencies(manifest):
            member = _workspace_member_reached(crate, name, spec, crates)
            if member is None:
                return False
            pending.append(member)
    return True


def _workspace_member_reached(
    crate: Path, name: str, spec: object, crates: Mapping[str, Path]
) -> str | None:
    if not isinstance(spec, Mapping) or "path" not in spec:
        return None
    if spec.get("workspace") is True:
        return None
    package = spec.get("package", name)
    reached = (crate / spec["path"]).resolve()
    member = crates.get(package)
    if member is None or member.resolve() != reached:
        return None
    return package


@dataclasses.dataclass(frozen=True)
class SplicedArguments:
    expression: str
    values: tuple[tuple[str, ...], ...]

    def expansions(self, words: CommandWords) -> Iterator[CommandWords]:
        spliced = SourceWord(self.expression)
        for value in self.values:
            yield CommandWords(
                tuple(
                    expanded
                    for word in words.words
                    for expanded in (
                        tuple(map(LiteralWord, value))
                        if word == spliced
                        else (word,)
                    )
                )
            )


@dataclasses.dataclass(frozen=True)
class AdmittedProfileOverride:
    setting: str
    package: str
    target_dir_expression: str
    spliced: SplicedArguments

    def admits(
        self,
        override: ConfigOverride,
        overrides: Sequence[ConfigOverride],
        root: Path,
    ) -> bool:
        return (
            self.covers(override)
            and sum(map(self.covers, overrides)) == 1
            and _compiles_only_workspace_members(root, self.package)
        )

    def covers(self, override: ConfigOverride) -> bool:
        words = override.command
        return (
            isinstance(override.value, TomlSetting)
            and override.value.text == self.setting
            and self._splices_only_its_own_arguments(words)
            and all(
                self._selects_only_its_package(expanded)
                for expanded in self.spliced.expansions(words)
            )
            and words.passes(
                "--target-dir", SourceWord(self.target_dir_expression)
            )
        )

    def _splices_only_its_own_arguments(self, words: CommandWords) -> bool:
        return all(
            word == SourceWord(self.spliced.expression)
            for word in words.words
            if isinstance(word, SourceWord) and word.source.startswith("*")
        )

    def _selects_only_its_package(self, words: CommandWords) -> bool:
        return _selected_packages(words) == (
            LiteralWord(self.package),
        ) and not _selects_every_member(words)


CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS = AdmittedProfileOverride(
    setting="profile.release.debug-assertions=true",
    package="test-loopback-canary",
    target_dir_expression="str(CANARY_CROSS_TARGET_DIR)",
    spliced=SplicedArguments(
        "*shipped.arguments",
        tuple(
            shipped_cli_cross_compile(triple).arguments for triple, _ in TARGETS
        ),
    ),
)
ADMITTED_PROFILE_OVERRIDES = (CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS,)


@dataclasses.dataclass(frozen=True)
class _LocatedOverride:
    override: ConfigOverride
    where: str


def fingerprinted_config_findings(repository: Repository) -> Iterator[Finding]:
    located = [
        _LocatedOverride(override, f"{relative}:{override.line}")
        for relative, source in task_modules(repository.root)
        for override in config_overrides(source)
    ]
    overrides = [entry.override for entry in located]
    for entry in located:
        if not _may_set_fingerprinted_setting(entry.override):
            continue
        if any(
            admitted.admits(entry.override, overrides, repository.root)
            for admitted in ADMITTED_PROFILE_OVERRIDES
        ):
            continue
        yield Finding(
            Rule.FINGERPRINTED_CONFIG_IN_TASK,
            f"{entry.where} passes --config {_described(entry.override)}",
        )


def _described(override: ConfigOverride) -> str:
    match override.value:
        case UnreadableValue(source=source):
            return f"with a value the rule cannot read ({source})"
        case TomlSetting(text=text):
            return text
    return repr(override.value)


def task_modules(root: Path) -> Iterator[tuple[Path, str]]:
    for path in sorted((root / "tasks").rglob("*.py")):
        yield path.relative_to(root), path.read_text()
