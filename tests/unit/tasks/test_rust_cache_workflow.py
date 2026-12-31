import ast
import copy
import dataclasses
import shutil
import tomllib
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

from tasks.build import shipped_cli_cross_compile
from tasks.shared.cache_pins import JOB_PINS, RUST_CACHE_JOBS
from tasks.shared.cargo_cache_guard import (
    CACHED_TARGET_DIRECTORIES,
    RELEASE_PATH_JOBS,
)
from tasks.shared.paths import REPO_ROOT, cli_member_manifests
from tasks.shared.targets import TARGETS
from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.mise_task_graph import tasks_reached_by
from tests.unit.tasks.module_syntax import syntax_tree
from tests.unit.tasks.rust_cache_rules import (
    ADMITTED_PROFILE_OVERRIDES,
    CACHE_PINS_OUTPUT,
    CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS,
    SHOW_ENV_CAPTURE,
    Finding,
    Repository,
    Rule,
    SplicedArguments,
    fingerprinted_config_findings,
    rust_cache_findings,
    task_modules,
)
from tests.unit.tasks.task_source_scan import ConfigOverride, config_overrides
from tests.unit.tasks.workflow_model import (
    CHECKOUT_ACTION_USES_PREFIX,
    MISE_ACTION_USES_PREFIX,
    RUST_CACHE_ACTION_USES_PREFIX,
    index_of_step_using,
    index_of_step_with_id,
)

WORKFLOW = REPO_ROOT / ".github/workflows/main.yml"

type Workflow = dict
type Broken = tuple[Workflow, Repository]
type Breakage = Callable[[Workflow, Repository, Path], Broken]


@pytest.fixture
def wf() -> Workflow:
    return load_yaml(WORKFLOW.read_text())


@pytest.fixture
def repository() -> Repository:
    return Repository.at(REPO_ROOT)


def _rust_cache_inputs(wf: Workflow, job: str) -> dict:
    steps = wf["jobs"][job]["steps"]
    return steps[
        index_of_step_using(wf["jobs"][job], RUST_CACHE_ACTION_USES_PREFIX)
    ]["with"]


def _move_step(wf: Workflow, job: str, index: int | None, to: int) -> None:
    assert index is not None
    steps = wf["jobs"][job]["steps"]
    steps.insert(to, steps.pop(index))


def _move_after_rust_cache(wf: Workflow, job: str, index: int | None) -> None:
    rust_cache = index_of_step_using(
        wf["jobs"][job], RUST_CACHE_ACTION_USES_PREFIX
    )
    assert rust_cache is not None
    _move_step(wf, job, index, rust_cache)


def _insert_after_rust_cache(wf: Workflow, job: str, step: dict) -> None:
    rust_cache = index_of_step_using(
        wf["jobs"][job], RUST_CACHE_ACTION_USES_PREFIX
    )
    assert rust_cache is not None
    wf["jobs"][job]["steps"].insert(rust_cache + 1, step)


def _cache_pins_step(wf: Workflow, job: str) -> dict:
    index = index_of_step_with_id(wf["jobs"][job], "cache-pins")
    assert index is not None
    return wf["jobs"][job]["steps"][index]


HAND_OVER = "Hand the cache state to the cargo guard"


def _index_of_step_named(wf: Workflow, job: str, name: str) -> int:
    return next(
        index
        for index, step in enumerate(wf["jobs"][job]["steps"])
        if step.get("name") == name
    )


def _hand_over_step(wf: Workflow, job: str) -> dict:
    return wf["jobs"][job]["steps"][_index_of_step_named(wf, job, HAND_OVER)]


def _hand_over_shared_key(wf: Workflow, job: str, shared_key: str) -> None:
    step = _hand_over_step(wf, job)
    step["env"]["CACHE_KEY"] = shared_key
    step["run"] = step["run"].replace(
        "ACCELERATOR_RUST_CACHE_KEY=", "ACCELERATOR_RUST_CACHE_SHARED_KEY="
    )


def _set_key(wf: Workflow, job: str, key: str) -> None:
    _rust_cache_inputs(wf, job)["key"] = key
    _hand_over_step(wf, job)["env"]["CACHE_KEY"] = key


def _key_concatenates_a_manifest_hash(wf, repository, tmp_path) -> Broken:
    _set_key(
        wf,
        "prerelease",
        "${{ hashFiles('cli/Cargo.toml') }}" + CACHE_PINS_OUTPUT,
    )
    return wf, repository


def _key_without_the_cache_pins_output(wf, repository, tmp_path) -> Broken:
    _set_key(wf, "prerelease", "${{ hashFiles('cli/Cargo.toml') }}")
    return wf, repository


def _cache_pins_after_rust_cache(wf, repository, tmp_path) -> Broken:
    job = wf["jobs"]["prerelease"]
    _move_after_rust_cache(
        wf, "prerelease", index_of_step_with_id(job, "cache-pins")
    )
    return wf, repository


def _cache_pins_for_a_literal_job(wf, repository, tmp_path) -> Broken:
    step = _cache_pins_step(wf, "prerelease")
    step["run"] = step["run"].replace('"$GITHUB_JOB"', "prerelease")
    return wf, repository


def _shared_key_not_from_cache_pins(wf, repository, tmp_path) -> Broken:
    _rust_cache_inputs(wf, "prerelease")["shared-key"] = "release-path"
    _hand_over_shared_key(wf, "prerelease", "release-path")
    return wf, repository


def _hand_over_removed(wf, repository, tmp_path) -> Broken:
    del wf["jobs"]["test-e2e"]["steps"][
        _index_of_step_named(wf, "test-e2e", HAND_OVER)
    ]
    return wf, repository


def _hand_over_of_another_key(wf, repository, tmp_path) -> Broken:
    _hand_over_step(wf, "release")["env"]["CACHE_KEY"] = "another-key"
    return wf, repository


def _hand_over_after_the_unit_tests(wf, repository, tmp_path) -> Broken:
    _move_step(
        wf,
        "test-unit",
        _index_of_step_named(wf, "test-unit", HAND_OVER),
        _index_of_step_named(wf, "test-unit", "Run unit tests"),
    )
    return wf, repository


def _shared_key_handed_over_as_a_key(wf, repository, tmp_path) -> Broken:
    inputs = _rust_cache_inputs(wf, "check-cli")
    inputs["shared-key"] = inputs.pop("key")
    return wf, repository


def _cache_deletion_not_permitted(wf, repository, tmp_path) -> Broken:
    del wf["jobs"]["check-attribution"]["permissions"]["actions"]
    return wf, repository


def _checkout_persists_the_token(wf, repository, tmp_path) -> Broken:
    job = wf["jobs"]["check-cli"]
    checkout = index_of_step_using(job, CHECKOUT_ACTION_USES_PREFIX)
    assert checkout is not None
    del job["steps"][checkout]["with"]["persist-credentials"]
    return wf, repository


def _step_named(wf: Workflow, job: str, name: str) -> dict:
    return wf["jobs"][job]["steps"][_index_of_step_named(wf, job, name)]


def _job_token_dropped_from_the_unit_tests(wf, repository, tmp_path) -> Broken:
    del _step_named(wf, "test-unit", "Run unit tests")["env"]["GH_TOKEN"]
    return wf, repository


def _job_token_dropped_from_a_dependent_build(
    wf, repository, tmp_path
) -> Broken:
    del _step_named(wf, "test-e2e", "Run E2E tests")["env"]["GH_TOKEN"]
    return wf, repository


def _job_token_on_every_ref(wf, repository, tmp_path) -> Broken:
    _step_named(wf, "test-unit", "Run unit tests")["env"]["GH_TOKEN"] = (
        "${{ secrets.GITHUB_TOKEN }}"
    )
    return wf, repository


def _job_token_beside_the_signing_secret(wf, repository, tmp_path) -> Broken:
    _step_named(wf, "prerelease", "Sign prerelease")["env"]["GH_TOKEN"] = (
        "${{ secrets.GITHUB_TOKEN }}"
    )
    return wf, repository


def _mise_token_reaching_the_signing_secret(wf, repository, tmp_path) -> Broken:
    sign = _step_named(wf, "release", "Sign stable release")
    del sign["env"]["MISE_GITHUB_TOKEN"]
    return wf, repository


def _incremental_set_after_rust_cache(wf, repository, tmp_path) -> Broken:
    _insert_after_rust_cache(
        wf,
        "release",
        {"run": "true", "env": {"CARGO_INCREMENTAL": "0"}},
    )
    return wf, repository


def _rustflags_written_after_rust_cache(wf, repository, tmp_path) -> Broken:
    _insert_after_rust_cache(
        wf,
        "check-cli",
        {"run": 'echo "RUSTFLAGS=-Dwarnings" >> "$GITHUB_ENV"'},
    )
    return wf, repository


def _nightly_after_rust_cache(wf, repository, tmp_path) -> Broken:
    job = wf["jobs"]["check-architecture"]
    nightly = next(
        index
        for index, step in enumerate(job["steps"])
        if step.get("run") == "mise run deps:install:nightly"
    )
    _move_after_rust_cache(wf, "check-architecture", nightly)
    return wf, repository


def _mise_action_after_rust_cache(wf, repository, tmp_path) -> Broken:
    job = wf["jobs"]["check-cli"]
    _move_after_rust_cache(
        wf, "check-cli", index_of_step_using(job, MISE_ACTION_USES_PREFIX)
    )
    return wf, repository


def _unverified_rust_cache_commit(wf, repository, tmp_path) -> Broken:
    job = wf["jobs"]["prerelease"]
    index = index_of_step_using(job, RUST_CACHE_ACTION_USES_PREFIX)
    assert index is not None
    job["steps"][index]["uses"] = RUST_CACHE_ACTION_USES_PREFIX + "f" * 40
    return wf, repository


def _copied_repository(repository: Repository, tmp_path: Path) -> Repository:
    root = tmp_path / "repository"
    shutil.copytree(
        repository.root / "tasks",
        root / "tasks",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(repository.root / "mise.toml", root / "mise.toml")
    workspace = repository.root / "cli" / "Cargo.toml"
    for manifest in (workspace, *cli_member_manifests(workspace)):
        copied = root / manifest.relative_to(repository.root)
        copied.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(manifest, copied)
    return dataclasses.replace(repository, root=root)


def _appended_to_a_task_module(
    source: str, module_path: str = "tasks/build.py"
) -> Breakage:
    def breakage(wf, repository, tmp_path) -> Broken:
        copied = _copied_repository(repository, tmp_path)
        module = copied.root / module_path
        module.write_text(module.read_text() + "\n\n" + source + "\n")
        return wf, copied

    return breakage


def _rewritten_mise_toml(old: str, new: str) -> Breakage:
    def breakage(wf, repository, tmp_path) -> Broken:
        copied = _copied_repository(repository, tmp_path)
        mise_toml = copied.root / "mise.toml"
        text = mise_toml.read_text()
        assert text.count(old) == 1
        mise_toml.write_text(text.replace(old, new))
        return wf, copied

    return breakage


def _llvm_cov_pin_dropped_from_test_unit(wf, repository, tmp_path) -> Broken:
    job_pins = {**repository.job_pins, "test-unit": ()}
    return wf, dataclasses.replace(repository, job_pins=job_pins)


def _measure_task_in_a_cached_job(wf, repository, tmp_path) -> Broken:
    _insert_after_rust_cache(
        wf, "test-unit", {"run": "mise run measure:launcher-size"}
    )
    return wf, repository


def _annotations_step_removed(wf, repository, tmp_path) -> Broken:
    wf["jobs"]["check-cli"]["steps"].pop()
    return wf, repository


def _annotations_step_only_on_success(wf, repository, tmp_path) -> Broken:
    del wf["jobs"]["test-unit"]["steps"][-1]["if"]
    return wf, repository


def _annotations_step_before_a_guarded_step(wf, repository, tmp_path) -> Broken:
    steps = wf["jobs"]["release"]["steps"]
    steps.insert(-2, steps.pop())
    return wf, repository


def _release_finalised_in_an_uncached_job(wf, repository, tmp_path) -> Broken:
    wf["jobs"]["check-build-system"]["steps"].append(
        {"name": "Finalise", "run": "mise run prerelease:finalise"}
    )
    return wf, repository


def _cargo_variable_in_a_job_env_block(wf, repository, tmp_path) -> Broken:
    wf["jobs"]["check-cli"]["env"] = {"CARGO_TERM_COLOR": "always"}
    return wf, repository


CANARY_SETTING = "profile.release.debug-assertions=true"


def _canary_arguments(
    *,
    setting: str = CANARY_SETTING,
    selection: tuple[str, ...] = ("-p", "test-loopback-canary"),
    target_dir: str = "str(CANARY_CROSS_TARGET_DIR)",
    extra: tuple[str, ...] = (),
) -> str:
    words = ", ".join(repr(word) for word in (*selection, *extra))
    return (
        f"CANARY = (*shipped.arguments, {words}, '--features', "
        f"'test-loopback', '--target-dir', {target_dir}, '--config', "
        f"{setting!r})"
    )


def _fingerprinted_config(source: str, name: str) -> pytest.ParameterSet:
    return pytest.param(source, id=name)


FINGERPRINTED_SETTINGS = {
    "profile": "profile.release.lto=true",
    "build-rustflags": 'build.rustflags=["-Cdebug-assertions"]',
    "build-rustdocflags": 'build.rustdocflags=["-Zunstable-options"]',
    "target-rustflags": (
        'target.x86_64-unknown-linux-musl.rustflags=["-Copt-level=1"]'
    ),
    "cfg-target-rustflags": 'target."cfg(unix)".rustflags=["-Copt-level=1"]',
    "build-incremental": "build.incremental=false",
    "build-target": 'build.target="aarch64-apple-darwin"',
    "build-inline-table": 'build={rustflags=["-Cx"]}',
    "target-inline-table": 'target={x86_64-apple-darwin={rustflags=["-Cx"]}}',
}

PROFILE_CONFIG_IN_AN_ARGUMENT_LIST = (
    'ARGS = ["--release", "--config", "profile.release.lto=true"]'
)
CANARY_COMMAND_OVERRIDING_ANOTHER_PROFILE_KEY = _canary_arguments(
    setting="profile.release.lto=true"
)

FINGERPRINTED_CONFIG_SOURCES = [
    *(
        _fingerprinted_config(
            f'ARGS = CargoCommand(("zigbuild",), ("--release", "--config", '
            f"{setting!r}))",
            f"a-{name}-config-in-an-argument-tuple",
        )
        for name, setting in FINGERPRINTED_SETTINGS.items()
    ),
    *(
        _fingerprinted_config(
            f"ARGS = ['--release', {'--config=' + setting!r}]",
            f"a-joined-{name}-config-in-an-argument-list",
        )
        for name, setting in FINGERPRINTED_SETTINGS.items()
    ),
    *(
        _fingerprinted_config(
            f"COMMAND = {f'tool --config {setting}'!r}",
            f"a-{name}-config-in-a-command-string",
        )
        for name, setting in FINGERPRINTED_SETTINGS.items()
    ),
    _fingerprinted_config(
        PROFILE_CONFIG_IN_AN_ARGUMENT_LIST,
        "a-profile-config-in-an-argument-list",
    ),
    _fingerprinted_config(
        'COMMAND = f"tool --config {setting}"', "a-spaced-f-string-config"
    ),
    _fingerprinted_config(
        'ARGS = ("--release", "--config", setting)', "an-unreadable-config"
    ),
    _fingerprinted_config(
        'ARGS = ("--release", "--target", TRIPLE, "--config", '
        f"{CANARY_SETTING!r})",
        "the-canary-setting-on-the-shipped-cross-compile",
    ),
    _fingerprinted_config(
        CANARY_COMMAND_OVERRIDING_ANOTHER_PROFILE_KEY,
        "the-canary-command-overriding-another-profile-key",
    ),
    _fingerprinted_config(
        _canary_arguments(setting="profile.dev.debug-assertions=true"),
        "the-canary-command-overriding-another-profile",
    ),
    _fingerprinted_config(
        _canary_arguments(target_dir="str(CLI_TARGET_DIR)"),
        "the-canary-command-in-another-target-dir",
    ),
    _fingerprinted_config(
        _canary_arguments(selection=("-p", "accelerator")),
        "the-canary-command-selecting-another-package",
    ),
    _fingerprinted_config(
        _canary_arguments(extra=("-p", "accelerator")),
        "the-canary-command-selecting-an-extra-package",
    ),
    _fingerprinted_config(
        _canary_arguments(extra=("--package", "accelerator")),
        "the-canary-command-selecting-an-extra-long-package",
    ),
    _fingerprinted_config(
        _canary_arguments(extra=("--package=accelerator",)),
        "the-canary-command-selecting-an-extra-joined-package",
    ),
    _fingerprinted_config(
        _canary_arguments(extra=("-paccelerator",)),
        "the-canary-command-selecting-an-extra-short-package",
    ),
    _fingerprinted_config(
        _canary_arguments(extra=("-p",)),
        "the-canary-command-with-a-trailing-package-flag",
    ),
    _fingerprinted_config(
        _canary_arguments(extra=("--workspace",)),
        "the-canary-command-selecting-the-workspace",
    ),
    _fingerprinted_config(
        _canary_arguments(extra=("--all",)),
        "the-canary-command-selecting-every-member",
    ),
    _fingerprinted_config(
        _canary_arguments(
            selection=("-p", "--release", "test-loopback-canary")
        ),
        "the-canary-command-with-its-package-flag-apart",
    ),
]

RULE_FIXTURES = [
    pytest.param(
        _key_concatenates_a_manifest_hash,
        Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
        id="a-key-concatenating-a-manifest-hash",
    ),
    pytest.param(
        _key_without_the_cache_pins_output,
        Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
        id="a-key-without-the-cache-pins-output",
    ),
    pytest.param(
        _cache_pins_after_rust_cache,
        Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
        id="cache-pins-after-rust-cache",
    ),
    pytest.param(
        _cache_pins_for_a_literal_job,
        Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
        id="cache-pins-for-a-literal-job",
    ),
    pytest.param(
        _shared_key_not_from_cache_pins,
        Rule.KEY_INPUT_NOT_FROM_CACHE_PINS,
        id="a-shared-key-not-from-cache-pins",
    ),
    pytest.param(
        _hand_over_removed,
        Rule.CACHE_HIT_NOT_HANDED_TO_GUARD,
        id="no-hand-over-step",
    ),
    pytest.param(
        _hand_over_of_another_key,
        Rule.CACHE_HIT_NOT_HANDED_TO_GUARD,
        id="a-hand-over-of-another-key",
    ),
    pytest.param(
        _hand_over_after_the_unit_tests,
        Rule.CACHE_HIT_NOT_HANDED_TO_GUARD,
        id="a-hand-over-after-a-step-running-the-guard",
    ),
    pytest.param(
        _shared_key_handed_over_as_a_key,
        Rule.CACHE_HIT_NOT_HANDED_TO_GUARD,
        id="a-shared-key-handed-over-as-a-key",
    ),
    pytest.param(
        _cache_deletion_not_permitted,
        Rule.CACHE_DELETION_NOT_PERMITTED,
        id="a-cached-job-without-actions-write",
    ),
    pytest.param(
        _checkout_persists_the_token,
        Rule.CHECKOUT_PERSISTS_WRITE_TOKEN,
        id="a-checkout-persisting-an-actions-write-token",
    ),
    pytest.param(
        _job_token_dropped_from_the_unit_tests,
        Rule.GUARD_WITHOUT_JOB_TOKEN,
        id="a-step-running-the-guard-without-the-job-token",
    ),
    pytest.param(
        _job_token_dropped_from_a_dependent_build,
        Rule.GUARD_WITHOUT_JOB_TOKEN,
        id="a-step-reaching-the-guard-through-a-dependency-without-the-token",
    ),
    pytest.param(
        _job_token_on_every_ref,
        Rule.GUARD_WITHOUT_JOB_TOKEN,
        id="a-step-running-the-guard-with-the-token-on-every-ref",
    ),
    pytest.param(
        _job_token_beside_the_signing_secret,
        Rule.JOB_TOKEN_BESIDE_SIGNING_SECRET,
        id="the-job-token-beside-the-signing-secret",
    ),
    pytest.param(
        _mise_token_reaching_the_signing_secret,
        Rule.JOB_TOKEN_BESIDE_SIGNING_SECRET,
        id="mise-actions-token-reaching-the-signing-secret",
    ),
    pytest.param(
        _annotations_step_removed,
        Rule.ANNOTATIONS_NOT_RAISED,
        id="a-guarded-job-without-the-annotations-step",
    ),
    pytest.param(
        _annotations_step_only_on_success,
        Rule.ANNOTATIONS_NOT_RAISED,
        id="an-annotations-step-skipped-after-a-failure",
    ),
    pytest.param(
        _annotations_step_before_a_guarded_step,
        Rule.ANNOTATIONS_NOT_RAISED,
        id="an-annotations-step-before-the-job-ends",
    ),
    pytest.param(
        _release_finalised_in_an_uncached_job,
        Rule.ANNOTATIONS_NOT_RAISED,
        id="an-uncached-job-raising-annotations-without-the-step",
    ),
    pytest.param(
        _incremental_set_after_rust_cache,
        Rule.HASHED_VARIABLE_SET_LATE,
        id="a-step-env-after-rust-cache",
    ),
    pytest.param(
        _rustflags_written_after_rust_cache,
        Rule.HASHED_VARIABLE_SET_LATE,
        id="a-github-env-write-after-rust-cache",
    ),
    pytest.param(
        _nightly_after_rust_cache,
        Rule.TOOLCHAIN_INSTALLED_LATE,
        id="nightly-after-rust-cache",
    ),
    pytest.param(
        _mise_action_after_rust_cache,
        Rule.TOOLCHAIN_INSTALLED_LATE,
        id="mise-action-after-rust-cache",
    ),
    pytest.param(
        _appended_to_a_task_module('ENV = {"RUSTFLAGS": "-Dwarnings"}'),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-dict-literal-key",
    ),
    pytest.param(
        _appended_to_a_task_module('ENV = dict(CARGO_INCREMENTAL="0")'),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-dict-keyword",
    ),
    pytest.param(
        _appended_to_a_task_module('os.environ["RUSTDOCFLAGS"] = ""'),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="an-environ-item",
    ),
    pytest.param(
        _appended_to_a_task_module(
            'os.environ.setdefault("CARGO_BUILD_TARGET", "x")'
        ),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-setdefault",
    ),
    pytest.param(
        _appended_to_a_task_module("ENV = {**parse_build_environment('')}"),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-build-environment-merge-outside-test-unit-cli",
    ),
    pytest.param(
        _appended_to_a_task_module('ENV = {"CARGO_PROFILE_DEV_DEBUG": "0"}'),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-profile-variable",
    ),
    pytest.param(
        _appended_to_a_task_module(
            'ENV = {"CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS": ""}'
        ),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-target-rustflags-variable",
    ),
    pytest.param(
        _appended_to_a_task_module(
            'ENV = {"RUSTFLAGS": ""}', module_path="tasks/changelog.py"
        ),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-module-defining-no-task",
    ),
    pytest.param(
        _appended_to_a_task_module(
            "ENV = {**parse_build_environment('')}",
            module_path="tasks/shared/instrumented_build.py",
        ),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-build-environment-merge-in-shared-code",
    ),
    pytest.param(
        _rewritten_mise_toml("[env]\n", '[env]\nRUSTFLAGS = "-Dwarnings"\n'),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-mise-env-table",
    ),
    pytest.param(
        _rewritten_mise_toml(
            '[tasks."build:cli:dev"]\n',
            '[tasks."build:cli:dev"]\nenv = { CARGO_INCREMENTAL = "0" }\n',
        ),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="a-mise-task-env-table",
    ),
    pytest.param(
        _llvm_cov_pin_dropped_from_test_unit,
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="the-llvm-cov-pin-dropped-from-test-unit",
    ),
    pytest.param(
        _unverified_rust_cache_commit,
        Rule.UNVERIFIED_RUST_CACHE_COMMIT,
        id="an-unverified-rust-cache-commit",
    ),
    pytest.param(
        _appended_to_a_task_module(
            'def lint(context):\n    context.run("cargo check")',
            module_path="tasks/lint/cli.py",
        ),
        Rule.CARGO_CALL_OUTSIDE_HELPER,
        id="a-cargo-call-through-context-run",
    ),
    pytest.param(
        _measure_task_in_a_cached_job,
        Rule.CARGO_CALL_OUTSIDE_HELPER,
        id="a-cached-job-reaching-the-unscanned-measure-module",
    ),
    pytest.param(
        _appended_to_a_task_module(
            "def _canary():\n"
            '    ENV = {"CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS": "true"}\n'
            '    return ("-p", "test-loopback-canary", "--target-dir", '
            "str(CANARY_CROSS_TARGET_DIR))"
        ),
        Rule.FINGERPRINT_VARIABLE_IN_TASK,
        id="the-environment-form-beside-the-canary-command",
    ),
    pytest.param(
        _appended_to_a_task_module(PROFILE_CONFIG_IN_AN_ARGUMENT_LIST),
        Rule.FINGERPRINTED_CONFIG_IN_TASK,
        id="a-profile-config-in-an-argument-list",
    ),
    pytest.param(
        _appended_to_a_task_module(
            CANARY_COMMAND_OVERRIDING_ANOTHER_PROFILE_KEY
        ),
        Rule.FINGERPRINTED_CONFIG_IN_TASK,
        id="the-canary-command-overriding-another-profile-key",
    ),
]


def test_the_workflow_and_tasks_break_no_rust_cache_rule(wf, repository):
    assert rust_cache_findings(wf, repository) == []


@pytest.mark.parametrize(("breakage", "rule"), RULE_FIXTURES)
def test_each_fixture_reports_only_the_rule_it_breaks(
    wf, repository, tmp_path, breakage, rule
):
    broken_wf, broken_repository = breakage(
        copy.deepcopy(wf), repository, tmp_path
    )

    findings = rust_cache_findings(broken_wf, broken_repository)

    assert {finding.rule for finding in findings} == {rule}


def _uncached_unit_test_job(wf: Workflow, runs_on: str) -> dict:
    steps = copy.deepcopy(wf["jobs"]["test-unit"]["steps"])
    return {
        "runs-on": runs_on,
        "permissions": {"contents": "read"},
        "steps": [
            step
            for step in steps
            if not step.get("uses", "").startswith(
                RUST_CACHE_ACTION_USES_PREFIX
            )
        ],
    }


class TestAMacVmJob:
    LABEL = "accelerator-mac-vm-${{ github.run_id }}-unit"

    def _rules_broken(self, wf, repository) -> set[Rule]:
        return {finding.rule for finding in rust_cache_findings(wf, repository)}

    @pytest.fixture
    def job(self, wf) -> dict:
        return _uncached_unit_test_job(wf, self.LABEL)

    def test_it_runs_the_unit_tests_without_a_cargo_cache(
        self, wf, repository, job
    ):
        wf["jobs"]["in-a-vm"] = job

        assert self._rules_broken(wf, repository) == set()

    @pytest.mark.parametrize(
        "runs_on", ["macos-latest", "ubuntu-latest", "self-hosted"]
    )
    def test_no_other_job_may(self, wf, repository, runs_on):
        wf["jobs"]["anywhere-else"] = _uncached_unit_test_job(wf, runs_on)

        assert self._rules_broken(wf, repository) == {
            Rule.FINGERPRINT_VARIABLE_IN_TASK
        }

    def test_it_may_not_restore_a_cargo_cache(self, wf, repository, job):
        job["steps"] = copy.deepcopy(wf["jobs"]["test-unit"]["steps"])
        wf["jobs"]["in-a-vm"] = job

        assert self._rules_broken(wf, repository) == {
            Rule.CARGO_CACHE_IN_A_MAC_VM
        }

    @pytest.mark.parametrize("right", ["read", "write"])
    def test_it_may_not_hold_a_right_on_caches(
        self, wf, repository, job, right
    ):
        job["permissions"]["actions"] = right
        wf["jobs"]["in-a-vm"] = job

        assert self._rules_broken(wf, repository) == {
            Rule.CARGO_CACHE_IN_A_MAC_VM
        }


def test_a_cargo_variable_in_a_job_env_block_breaks_no_rule(
    wf, repository, tmp_path
):
    broken_wf, broken_repository = _cargo_variable_in_a_job_env_block(
        copy.deepcopy(wf), repository, tmp_path
    )

    assert rust_cache_findings(broken_wf, broken_repository) == []


def test_a_copied_repository_carries_the_cli_manifests(repository, tmp_path):
    copied = _copied_repository(repository, tmp_path)
    workspace = REPO_ROOT / "cli" / "Cargo.toml"

    for manifest in (workspace, *cli_member_manifests(workspace)):
        copy_of = copied.root / manifest.relative_to(REPO_ROOT)
        assert copy_of.read_bytes() == manifest.read_bytes()


def test_the_canarys_admitted_override_covers_its_one_use_in_tasks():
    covered = [
        (relative, override)
        for relative, source in task_modules(REPO_ROOT)
        for override in config_overrides(source)
        if CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS.covers(override)
    ]

    assert [relative for relative, _ in covered] == [Path("tasks/build.py")]
    [(_, override)] = covered
    assert CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS.admits(
        override, [override], REPO_ROOT
    )


def test_the_canarys_splice_is_the_shipped_cross_compile_on_every_triple():
    assert CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS.spliced == SplicedArguments(
        "*shipped.arguments",
        tuple(
            shipped_cli_cross_compile(triple).arguments for triple, _ in TARGETS
        ),
    )


def _canary_override() -> ConfigOverride:
    [override] = config_overrides(CANARY_COMMAND)
    return override


@pytest.mark.parametrize(
    "selection",
    [("--workspace",), ("--all",), ("-p", "accelerator"), ("--package=x",)],
)
def test_the_canarys_override_is_not_covered_once_its_splice_selects_packages(
    selection,
):
    selecting = dataclasses.replace(
        CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS,
        spliced=SplicedArguments(
            "*shipped.arguments", (("--release", *selection),)
        ),
    )

    assert CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS.covers(_canary_override())
    assert not selecting.covers(_canary_override())


def test_the_canarys_override_is_not_covered_through_another_splice():
    [override] = config_overrides(
        CANARY_COMMAND.replace("*shipped.arguments", "*other.arguments")
    )

    assert not CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS.covers(override)


def test_the_only_admitted_profile_override_is_the_canarys():
    assert ADMITTED_PROFILE_OVERRIDES == (
        CROSS_COMPILED_CANARY_DEBUG_ASSERTIONS,
    )


CANARY_COMMAND = (
    "def canary(shipped):\n"
    "    return (*shipped.arguments, '-p', 'test-loopback-canary', "
    "'--features', 'test-loopback', '--target-dir', "
    "str(CANARY_CROSS_TARGET_DIR), '--config', "
    f"{CANARY_SETTING!r})\n"
)
SEAM_PATH = 'test-loopback-seam = { path = "../test-loopback-seam" }'


class MinimalRepository:
    def __init__(self, root: Path) -> None:
        self.root = root
        (root / "tasks").mkdir()
        (root / "cli").mkdir()
        (root / "cli" / "Cargo.toml").write_text(
            "[workspace]\n"
            'members = ["test-loopback-canary", "test-loopback-seam", '
            '"elsewhere"]\n'
        )
        self.manifest("test-loopback-canary", f"[dependencies]\n{SEAM_PATH}\n")
        self.manifest("test-loopback-seam", "")
        self.manifest("elsewhere", "")
        (root / "mise.toml").write_text("")
        self.task("canary.py", CANARY_COMMAND)

    @property
    def repository(self) -> Repository:
        return Repository.at(self.root)

    def manifest(self, crate: str, tables: str, package: str = "") -> None:
        directory = self.root / "cli" / crate
        directory.mkdir(exist_ok=True)
        (directory / "Cargo.toml").write_text(
            f'[package]\nname = "{package or crate}"\n\n{tables}'
        )

    def task(self, name: str, source: str) -> None:
        (self.root / "tasks" / name).write_text(source)

    def findings(self) -> list[Finding]:
        return list(fingerprinted_config_findings(self.repository))


@pytest.fixture
def minimal(tmp_path: Path) -> MinimalRepository:
    return MinimalRepository(tmp_path)


def test_the_minimal_repository_breaks_no_rust_cache_rule(wf, minimal):
    assert rust_cache_findings(wf, minimal.repository) == []


def test_a_second_analysis_of_the_repository_parses_no_module(
    wf, repository, parses
):
    rust_cache_findings(wf, repository)
    parses.clear()

    rust_cache_findings(wf, repository)

    assert parses == Counter()


def test_one_analysis_parses_each_module_source_once(wf, repository, parses):
    rust_cache_findings(wf, repository)

    assert parses == Counter(
        {source: 1 for _, source in task_modules(REPO_ROOT)}
    )


def test_an_analysis_of_a_copy_parses_only_the_module_it_changed(
    wf, repository, tmp_path, parses
):
    rust_cache_findings(wf, repository)
    broken_wf, copied = _appended_to_a_task_module(
        PROFILE_CONFIG_IN_AN_ARGUMENT_LIST
    )(wf, repository, tmp_path)
    changed = (copied.root / "tasks/build.py").read_text()
    parses.clear()

    findings = rust_cache_findings(broken_wf, copied)

    assert parses == Counter({changed: 1})
    assert {f.rule for f in findings} == {Rule.FINGERPRINTED_CONFIG_IN_TASK}
    assert all(f.where.startswith("tasks/build.py:") for f in findings)


def test_a_module_rewritten_in_place_is_analysed_afresh(wf, minimal):
    minimal.task("late.py", "")
    assert rust_cache_findings(wf, minimal.repository) == []

    minimal.task("late.py", PROFILE_CONFIG_IN_AN_ARGUMENT_LIST)

    assert [
        (finding.rule, finding.where)
        for finding in rust_cache_findings(wf, minimal.repository)
    ] == [
        (
            Rule.FINGERPRINTED_CONFIG_IN_TASK,
            "tasks/late.py:1 passes --config profile.release.lto=true",
        )
    ]


def test_a_module_rewritten_to_reach_the_unscanned_one_is_seen_in_place(
    wf, minimal
):
    minimal.task("measure.py", "")
    minimal.task("build.py", "")
    assert rust_cache_findings(wf, minimal.repository) == []

    minimal.task("build.py", "from tasks import measure\n")

    findings = rust_cache_findings(wf, minimal.repository)
    assert findings
    assert all(
        finding.rule == Rule.CARGO_CALL_OUTSIDE_HELPER
        and "reaches tasks.measure" in finding.where
        for finding in findings
    )


def test_identical_modules_at_two_paths_are_each_reported_where_they_are(
    wf, minimal
):
    minimal.task("first.py", PROFILE_CONFIG_IN_AN_ARGUMENT_LIST)
    minimal.task("second.py", PROFILE_CONFIG_IN_AN_ARGUMENT_LIST)

    assert [
        finding.where for finding in rust_cache_findings(wf, minimal.repository)
    ] == [
        "tasks/first.py:1 passes --config profile.release.lto=true",
        "tasks/second.py:1 passes --config profile.release.lto=true",
    ]


def test_an_analysis_leaves_every_syntax_tree_as_parsed(wf, repository, parses):
    sources = {source for _, source in task_modules(REPO_ROOT)}
    dumped = {source: _dumped(syntax_tree(source)) for source in sources}

    rust_cache_findings(wf, repository)

    assert all(
        _dumped(syntax_tree(source)) == dumped[source] for source in sources
    )


def _dumped(tree: ast.Module) -> str:
    return ast.dump(tree, include_attributes=True)


@pytest.mark.parametrize("source", FINGERPRINTED_CONFIG_SOURCES)
def test_each_fingerprinted_config_breaks_only_its_rule_where_it_is(
    wf, minimal, source
):
    minimal.task("build.py", source)

    findings = rust_cache_findings(wf, minimal.repository)

    assert {finding.rule for finding in findings} == {
        Rule.FINGERPRINTED_CONFIG_IN_TASK
    }
    assert {finding.where.split(":")[0] for finding in findings} == {
        "tasks/build.py"
    }


@pytest.mark.parametrize(
    "source",
    [
        'ARGS = ["jj", "--config", "git.colocate=false", "git", "init"]',
        'ARGS = ["jj", "--config=git.colocate=false", "git", "init"]',
        'COMMAND = "jj --config git.colocate=false git init"',
        'run("jj", "--config", "git.colocate=false")',
        'COMMAND = "npx playwright test --config playwright.docker.config.ts"',
        'ARGS = ("--config", "build.jobs=4")',
        'ARGS = ("--config", "target.x86_64-apple-darwin.linker=\'zig\'")',
    ],
    ids=[
        "jj-list",
        "jj-joined",
        "jj-string",
        "jj-call",
        "playwright-config-file",
        "build-jobs",
        "target-linker",
    ],
)
def test_a_config_setting_cargo_does_not_fingerprint_breaks_no_rule(
    wf, minimal, source
):
    minimal.task("build.py", source)

    assert rust_cache_findings(wf, minimal.repository) == []


def test_one_use_of_the_canarys_override_is_admitted(minimal):
    assert minimal.findings() == []


def test_a_second_use_of_the_canarys_override_is_refused_with_both(minimal):
    minimal.task("again.py", CANARY_COMMAND)

    findings = minimal.findings()

    assert {finding.rule for finding in findings} == {
        Rule.FINGERPRINTED_CONFIG_IN_TASK
    }
    assert sorted(finding.where.split(":")[0] for finding in findings) == [
        "tasks/again.py",
        "tasks/canary.py",
    ]


THIRD_PARTY = [
    'regex = "1"',
    "regex = { workspace = true }",
    'regex = { git = "https://example.com/regex" }',
]
TABLES = [
    "dependencies",
    "dev-dependencies",
    "build-dependencies",
    "target.'cfg(unix)'.dependencies",
]


@pytest.mark.parametrize("dependency", THIRD_PARTY)
@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize(
    "crate", ["test-loopback-canary", "test-loopback-seam"]
)
def test_the_canarys_override_is_refused_once_it_compiles_a_third_party_crate(
    minimal, crate, table, dependency
):
    seam = [SEAM_PATH] if crate == "test-loopback-canary" else []
    tables = {"dependencies": seam}
    tables.setdefault(table, []).append(dependency)
    minimal.manifest(
        crate,
        "".join(
            f"[{name}]\n" + "".join(f"{line}\n" for line in lines) + "\n"
            for name, lines in tables.items()
        ),
    )

    assert len(minimal.findings()) == 1


def test_the_canarys_override_is_refused_without_the_canarys_manifest(minimal):
    (minimal.root / "cli" / "test-loopback-canary" / "Cargo.toml").unlink()

    assert len(minimal.findings()) == 1


@pytest.mark.parametrize(
    "seam",
    [
        'test-loopback-seam = { path = "../../outside" }',
        'test-loopback-seam = { path = "../stray" }',
        'test-loopback-seam = { path = "../elsewhere" }',
        'seam = { package = "test-loopback-seam", path = "../stray" }',
    ],
    ids=["outside-cli", "no-member", "another-member", "renamed-no-member"],
)
def test_the_canarys_override_is_refused_for_a_seam_off_the_workspace(
    minimal, seam
):
    minimal.manifest("stray", "", package="test-loopback-seam")
    minimal.manifest("test-loopback-canary", f"[dependencies]\n{seam}\n")

    assert len(minimal.findings()) == 1


def test_a_dev_dependency_cycle_ends_the_walk(minimal):
    minimal.manifest(
        "test-loopback-seam",
        "[dev-dependencies]\n"
        'test-loopback-canary = { path = "../test-loopback-canary" }\n',
    )

    assert minimal.findings() == []


def test_a_renamed_path_dependency_on_the_seam_is_admitted(minimal):
    minimal.manifest(
        "test-loopback-canary",
        "[dependencies]\n"
        'seam = { package = "test-loopback-seam", '
        'path = "../test-loopback-seam" }\n',
    )

    assert minimal.findings() == []


def test_the_repository_keys_jobs_on_the_cache_pins_table():
    assert Repository.at(REPO_ROOT).job_pins == JOB_PINS


def test_the_show_env_capture_was_taken_with_the_pinned_llvm_cov():
    tools = tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]

    assert (
        SHOW_ENV_CAPTURE.with_suffix(".version").read_text().strip()
        == (tools["aqua:taiki-e/cargo-llvm-cov"])
    )


def test_the_release_path_jobs_are_the_cached_jobs_that_prepare_a_release(wf):
    preparing = {
        job
        for job in RUST_CACHE_JOBS
        if {"prerelease:prepare", "release:prepare"}
        & tasks_reached_by(wf["jobs"][job])
    }

    assert preparing == RELEASE_PATH_JOBS


def _workspace_targets(wf: Workflow) -> set[Path]:
    targets = set()
    for job in RUST_CACHE_JOBS:
        for line in _rust_cache_inputs(wf, job)["workspaces"].splitlines():
            if line.strip():
                workspace, _, target = line.partition("->")
                targets.add(
                    REPO_ROOT / workspace.strip() / (target.strip() or "target")
                )
    return targets


def test_the_guard_knows_every_directory_rust_cache_caches(wf):
    targets = _workspace_targets(wf)
    outermost = {
        target
        for target in targets
        if not any(
            other != target and target.is_relative_to(other)
            for other in targets
        )
    }

    assert set(CACHED_TARGET_DIRECTORIES) == outermost
