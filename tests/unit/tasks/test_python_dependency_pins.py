import tomllib
from collections import Counter

import pytest

from tasks.shared.paths import REPO_ROOT
from tasks.shared.python_requirements import (
    DeclaredRequirement,
    ExactRequirement,
    Lockfile,
    Manifest,
    UnrecognisedRequirement,
    departures,
)
from tests.unit.tasks.manifest_comments import (
    comment_above,
    names_the_check_behind_a_pin,
)

CONVENTION = "tasks/README.md#python-build-dependency-pins"
MANIFEST_TEXT = (REPO_ROOT / "pyproject.toml").read_text()
MANIFEST = Manifest.parse(MANIFEST_TEXT)


@pytest.fixture(scope="module")
def lockfile():
    return Lockfile.parse((REPO_ROOT / "uv.lock").read_text())


def _label(requirement: DeclaredRequirement) -> str:
    match requirement:
        case UnrecognisedRequirement(text):
            return text
        case _:
            return requirement.name


DECLARED = [
    pytest.param(requirement, id=f"{group}-{_label(requirement)}")
    for group, requirements in MANIFEST.groups.items()
    for requirement in requirements
]
EXACT_PINS = [
    requirement.name
    for group in MANIFEST.groups.values()
    for requirement in group
    if isinstance(requirement, ExactRequirement)
]


@pytest.mark.parametrize("requirement", DECLARED)
def test_every_requirement_conforms_to_the_convention(requirement, lockfile):
    assert not isinstance(requirement, UnrecognisedRequirement), (
        f"{requirement.text!r} is neither a floor with a ceiling nor an exact "
        f"pin; see {CONVENTION}"
    )

    found = departures(requirement, lockfile.packages[requirement.name].version)

    assert not found, (
        f"{requirement.name}: {', '.join(each.name for each in found)}; "
        f"see {CONVENTION}"
    )


@pytest.mark.parametrize("name", EXACT_PINS)
def test_every_exact_pin_names_the_check_that_depends_on_it(name):
    declared_tasks = tomllib.loads((REPO_ROOT / "mise.toml").read_text())[
        "tasks"
    ]
    comment = comment_above(MANIFEST_TEXT, f'"{name}==')

    assert names_the_check_behind_a_pin(comment, REPO_ROOT, declared_tasks), (
        f"the comment above {name}'s exact pin names no existing check and "
        f"reason: {comment!r}; see {CONVENTION}"
    )


def test_every_dependency_is_declared_in_a_group():
    assert not MANIFEST.outside_the_groups["project"].keys() & {
        "dependencies",
        "optional-dependencies",
    }


def test_no_package_is_declared_in_two_groups():
    declarations = Counter(
        requirement.name
        for group in MANIFEST.groups.values()
        for requirement in group
        if not isinstance(requirement, UnrecognisedRequirement)
    )

    assert [name for name, count in declarations.items() if count > 1] == []


def test_the_lock_resolves_no_pre_release(lockfile):
    assert [
        package.name
        for package in lockfile.packages.values()
        if package.version.is_pre_release
    ] == []


def test_uv_resolution_settings_are_unchanged():
    assert MANIFEST.outside_the_groups["tool"]["uv"] == {"prerelease": "allow"}
