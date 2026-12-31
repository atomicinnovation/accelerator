import pytest

from tasks.shared.paths import REPO_ROOT
from tasks.shared.python_requirements import (
    PackageVersion,
    UnsupportedPackageVersionError,
)
from tasks.shared.yaml_documents import load_yaml


@pytest.fixture(scope="module")
def configuration():
    return load_yaml((REPO_ROOT / ".github/dependabot.yml").read_text())


@pytest.fixture(scope="module")
def uv_updates(configuration):
    [entry] = configuration["updates"]
    return entry


def _names_one_package_and_its_versions(ignored) -> bool:
    return (
        ignored.keys() == {"dependency-name", "versions"}
        and "*" not in ignored["dependency-name"]
        and bool(ignored["versions"])
        and all(_is_one_version(version) for version in ignored["versions"])
    )


def _is_one_version(version) -> bool:
    if not isinstance(version, str):
        return False
    try:
        PackageVersion.parse(version)
    except UnsupportedPackageVersionError:
        return False
    return True


def test_the_configuration_uses_the_current_format(configuration):
    assert configuration["version"] == 2


def test_only_the_python_build_dependencies_get_version_updates(uv_updates):
    assert uv_updates["package-ecosystem"] == "uv"
    assert uv_updates["directory"] == "/"


def test_updates_are_looked_for_daily(uv_updates):
    assert uv_updates["schedule"]["interval"] == "daily"


def test_an_update_raises_the_floor(uv_updates):
    assert uv_updates["versioning-strategy"] == "increase"


def test_no_two_version_updates_are_open_against_the_same_main(uv_updates):
    assert uv_updates["open-pull-requests-limit"] == 1


def test_a_release_is_a_week_old_before_it_is_proposed(uv_updates):
    assert uv_updates["cooldown"] == {"default-days": 7}


def test_each_pull_request_updates_one_package(uv_updates):
    assert "groups" not in uv_updates


def test_no_other_setting_narrows_or_redirects_the_updates(uv_updates):
    assert uv_updates.keys() - {"ignore"} == {
        "package-ecosystem",
        "directory",
        "schedule",
        "versioning-strategy",
        "open-pull-requests-limit",
        "cooldown",
    }


def test_only_named_versions_of_one_package_are_kept_out(uv_updates):
    assert [
        ignored
        for ignored in uv_updates.get("ignore", [])
        if not _names_one_package_and_its_versions(ignored)
    ] == []


def test_an_ignored_bad_release_is_accepted():
    assert _names_one_package_and_its_versions(
        {"dependency-name": "semver", "versions": ["3.1.4"]}
    )


@pytest.mark.parametrize(
    "ignored",
    [
        pytest.param({"dependency-name": "semver"}, id="every-version"),
        pytest.param(
            {"dependency-name": "semver", "versions": []}, id="no-version"
        ),
        pytest.param(
            {"dependency-name": "semver", "versions": [">=0"]}, id="a-range"
        ),
        pytest.param(
            {"dependency-name": "semver", "versions": ["3.1.4", "3.*"]},
            id="a-wildcard-among-versions",
        ),
        pytest.param(
            {"dependency-name": "semver", "versions": [3.1]}, id="a-number"
        ),
        pytest.param(
            {"dependency-name": "*", "versions": ["3.1.4"]}, id="every-package"
        ),
        pytest.param(
            {
                "dependency-name": "semver",
                "update-types": ["version-update:semver-major"],
            },
            id="a-kind-of-update",
        ),
    ],
)
def test_a_broader_ignore_is_refused(ignored):
    assert not _names_one_package_and_its_versions(ignored)
