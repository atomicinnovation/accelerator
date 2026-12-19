import copy
import dataclasses
import shutil
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from tasks.shared.cache_pins import JOB_PINS, RUST_CACHE_JOBS
from tasks.shared.cargo_cache_guard import (
    CACHED_TARGET_DIRECTORIES,
    RELEASE_PATH_JOBS,
)
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.mise_task_graph import tasks_reached_by
from tests.unit.tasks.rust_cache_rules import (
    CACHE_PINS_OUTPUT,
    SHOW_ENV_CAPTURE,
    Repository,
    Rule,
    rust_cache_findings,
)
from tests.unit.tasks.workflow_model import (
    CHECKOUT_ACTION,
    MISE_ACTION,
    RUST_CACHE_ACTION,
    index_of_step_using,
    index_of_step_with_id,
)

WORKFLOW = REPO_ROOT / ".github/workflows/main.yml"

type Workflow = dict
type Broken = tuple[Workflow, Repository]
type Breakage = Callable[[Workflow, Repository, Path], Broken]


@pytest.fixture
def wf() -> Workflow:
    return yaml.safe_load(WORKFLOW.read_text())


@pytest.fixture
def repository() -> Repository:
    return Repository.at(REPO_ROOT)


def _rust_cache_inputs(wf: Workflow, job: str) -> dict:
    steps = wf["jobs"][job]["steps"]
    return steps[index_of_step_using(wf["jobs"][job], RUST_CACHE_ACTION)][
        "with"
    ]


def _move_step(wf: Workflow, job: str, index: int | None, to: int) -> None:
    assert index is not None
    steps = wf["jobs"][job]["steps"]
    steps.insert(to, steps.pop(index))


def _move_after_rust_cache(wf: Workflow, job: str, index: int | None) -> None:
    rust_cache = index_of_step_using(wf["jobs"][job], RUST_CACHE_ACTION)
    assert rust_cache is not None
    _move_step(wf, job, index, rust_cache)


def _insert_after_rust_cache(wf: Workflow, job: str, step: dict) -> None:
    rust_cache = index_of_step_using(wf["jobs"][job], RUST_CACHE_ACTION)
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
    checkout = index_of_step_using(job, CHECKOUT_ACTION)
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


def _mise_action_inputs(wf: Workflow, job: str) -> dict:
    index = index_of_step_using(wf["jobs"][job], MISE_ACTION)
    assert index is not None
    return wf["jobs"][job]["steps"][index]["with"]


def _mise_token_left_to_its_default(wf, repository, tmp_path) -> Broken:
    del _mise_action_inputs(wf, "check-cli")["github_token"]
    return wf, repository


def _mise_token_on_every_ref(wf, repository, tmp_path) -> Broken:
    _mise_action_inputs(wf, "test-e2e")["github_token"] = (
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
        wf, "check-cli", index_of_step_using(job, MISE_ACTION)
    )
    return wf, repository


def _unverified_rust_cache_commit(wf, repository, tmp_path) -> Broken:
    job = wf["jobs"]["prerelease"]
    index = index_of_step_using(job, RUST_CACHE_ACTION)
    assert index is not None
    job["steps"][index]["uses"] = RUST_CACHE_ACTION + "f" * 40
    return wf, repository


def _copied_repository(repository: Repository, tmp_path: Path) -> Repository:
    root = tmp_path / "repository"
    shutil.copytree(
        repository.root / "tasks",
        root / "tasks",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(repository.root / "mise.toml", root / "mise.toml")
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
        _mise_token_left_to_its_default,
        Rule.MISE_TOKEN_NOT_MAIN_ONLY,
        id="a-mise-action-left-to-its-default-token",
    ),
    pytest.param(
        _mise_token_on_every_ref,
        Rule.MISE_TOKEN_NOT_MAIN_ONLY,
        id="a-mise-action-given-the-token-on-every-ref",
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


def test_a_cargo_variable_in_a_job_env_block_breaks_no_rule(
    wf, repository, tmp_path
):
    broken_wf, broken_repository = _cargo_variable_in_a_job_env_block(
        copy.deepcopy(wf), repository, tmp_path
    )

    assert rust_cache_findings(broken_wf, broken_repository) == []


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
