import tomllib
from pathlib import Path

import pytest

from tasks.shared.cache_entries import (
    IncompleteCacheStateError,
    InvalidCachePrefixError,
)
from tasks.shared.cargo_cache_guard import (
    RUST_CACHE_ARCH,
    RUST_CACHE_OS,
    CacheState,
    JobCachePrefix,
    JobClass,
)
from tests.unit.tasks.rust_cache_rules import VERIFIED_RUST_CACHE_COMMIT

KEYS = tomllib.loads(
    (Path(__file__).parents[1] / "fixtures/rust-cache/keys.toml").read_text()
)
MANIFEST_HASH = (
    "9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e"
)


def _exact_hit(environment: dict[str, str], ref="refs/pull/1/merge") -> dict:
    return {
        "ACCELERATOR_RUST_CACHE_HIT": "true",
        "GITHUB_REF": ref,
        **environment,
    }


CHECK_CLI = _exact_hit(
    {
        "ACCELERATOR_RUST_CACHE_KEY": MANIFEST_HASH,
        "GITHUB_JOB": "check-cli",
        "RUNNER_OS": "Linux",
        "RUNNER_ARCH": "X64",
    }
)


def test_the_keys_were_logged_by_the_verified_rust_cache_commit():
    assert KEYS["rust_cache_commit"] == VERIFIED_RUST_CACHE_COMMIT


def test_every_rust_cache_job_but_the_release_path_has_a_real_key():
    assert {key["environment"]["GITHUB_JOB"] for key in KEYS["key"]} == {
        "test-unit",
        "test-integration",
        "test-e2e",
        "test-visual-regression",
        "check-visualiser-server",
        "check-cli",
        "check-architecture",
        "check-attribution",
    }


@pytest.mark.parametrize(
    "key",
    KEYS["key"],
    ids=lambda key: (
        f"{key['environment']['GITHUB_JOB']}-{key['environment']['RUNNER_OS']}"
    ),
)
def test_the_prefix_from_a_runner_environment_starts_its_real_key(key):
    state = CacheState.from_environment(_exact_hit(key["environment"]))

    assert state is not None
    assert key["primary"].startswith(str(state.prefix))
    state.prefix.validate()


@pytest.mark.parametrize(
    "key", KEYS["key_without_key_input"], ids=lambda key: key["primary"]
)
def test_a_prefix_without_a_key_input_starts_a_key_without_one(key):
    environment = key["environment"]

    prefix = JobCachePrefix(
        key_input="",
        job=environment["GITHUB_JOB"],
        runner_os=RUST_CACHE_OS[environment["RUNNER_OS"]],
        runner_arch=RUST_CACHE_ARCH[environment["RUNNER_ARCH"]],
    )

    assert key["primary"].startswith(str(prefix))


def test_an_empty_key_input_renders_no_segment():
    prefix = JobCachePrefix("", "release", "Darwin", "arm64")

    assert str(prefix) == "v0-rust-release-Darwin-arm64-"


def test_a_shared_key_replaces_the_key_input_and_the_job():
    shared_key = f"{MANIFEST_HASH}-cargo-pup-0.1.8"
    state = CacheState.from_environment(
        {**CHECK_CLI, "ACCELERATOR_RUST_CACHE_SHARED_KEY": shared_key}
    )

    assert state is not None
    assert str(state.prefix) == f"v0-rust-{shared_key}-Linux-x64-"
    state.prefix.validate()


@pytest.mark.parametrize(
    "prefix",
    [
        JobCachePrefix("not-a-manifest-hash", "check-cli", "Linux", "x64"),
        JobCachePrefix(MANIFEST_HASH, "deploy-docs", "Linux", "x64"),
        JobCachePrefix(MANIFEST_HASH + "-a b", "check-cli", "Linux", "x64"),
        JobCachePrefix(MANIFEST_HASH, "check-cli", "Plan9", "x64"),
        JobCachePrefix(MANIFEST_HASH, "check-cli", "Linux", "mips"),
        JobCachePrefix(
            MANIFEST_HASH, "check-cli", "Linux", "x64", shared_key="shared"
        ),
    ],
    ids=str,
)
def test_a_prefix_the_guard_could_not_have_built_fails_validation(prefix):
    with pytest.raises(InvalidCachePrefixError):
        prefix.validate()


def test_the_cache_state_is_absent_outside_a_cache_job():
    assert CacheState.from_environment({}) is None


@pytest.mark.parametrize(
    ("hit", "exact"),
    [("true", True), ("false", False), ("", False), ("TRUE", False)],
)
def test_only_true_is_an_exact_hit(hit, exact):
    state = CacheState.from_environment(
        {**CHECK_CLI, "ACCELERATOR_RUST_CACHE_HIT": hit}
    )

    assert state is not None
    assert state.exact_hit is exact


@pytest.mark.parametrize(
    ("ref", "on_main"),
    [
        ("refs/heads/main", True),
        ("refs/pull/306/merge", False),
        ("refs/heads/main-ish", False),
    ],
)
def test_only_the_main_ref_is_on_main(ref, on_main):
    state = CacheState.from_environment({**CHECK_CLI, "GITHUB_REF": ref})

    assert state is not None
    assert state.on_main is on_main


@pytest.mark.parametrize(
    ("job", "job_class"),
    [
        ("check-cli", JobClass.TEST_OR_CHECK),
        ("test-unit", JobClass.TEST_OR_CHECK),
        ("prerelease", JobClass.RELEASE_PATH),
        ("release", JobClass.RELEASE_PATH),
    ],
)
def test_the_job_decides_its_class(job, job_class):
    state = CacheState.from_environment({**CHECK_CLI, "GITHUB_JOB": job})

    assert state is not None
    assert state.job_class is job_class


@pytest.mark.parametrize(
    ("change", "named"),
    [
        ({"ACCELERATOR_RUST_CACHE_KEY": ""}, "ACCELERATOR_RUST_CACHE_KEY"),
        ({"ACCELERATOR_RUST_CACHE_KEY": None}, "ACCELERATOR_RUST_CACHE_KEY"),
        ({"GITHUB_JOB": None}, "GITHUB_JOB"),
        ({"GITHUB_JOB": "deploy-docs"}, "GITHUB_JOB"),
        ({"RUNNER_OS": None}, "RUNNER_OS"),
        ({"RUNNER_OS": "Plan9"}, "RUNNER_OS"),
        ({"RUNNER_ARCH": None}, "RUNNER_ARCH"),
        ({"RUNNER_ARCH": "MIPS"}, "RUNNER_ARCH"),
    ],
)
def test_an_incomplete_state_names_the_variable_and_no_prefix(change, named):
    environment = {
        name: value
        for name, value in {**CHECK_CLI, **change}.items()
        if value is not None
    }

    with pytest.raises(IncompleteCacheStateError) as raised:
        CacheState.from_environment(environment)

    assert named in str(raised.value)
    assert "v0-rust" not in str(raised.value)
    assert "test or check" not in str(raised.value)
