import itertools

import pytest

from tasks.shared.python_requirements import (
    Departure,
    DuplicateLockedPackageError,
    ExactRequirement,
    LockedPackage,
    Lockfile,
    Manifest,
    PackageVersion,
    RangedRequirement,
    UnrecognisedRequirement,
    UnsupportedPackageVersionError,
    departures,
    parse,
)


def test_each_release_phase_is_a_different_version():
    versions = [
        PackageVersion.parse(text)
        for text in ("1.0.dev2", "1.0.0a1", "1.0.0rc1", "1.0.0", "1.0.0.post1")
    ]

    assert all(
        one != another for one, another in itertools.combinations(versions, 2)
    )


def test_trailing_zeros_do_not_change_a_version():
    assert PackageVersion.parse("4.0") == PackageVersion.parse("4")
    assert hash(PackageVersion.parse("4.0")) == hash(PackageVersion.parse("4"))


@pytest.mark.parametrize(
    "text", ["1!2.0", "1.0+local", "1.0a1.dev2", "6.*", "", "latest"]
)
def test_an_unsupported_version_is_refused(text):
    with pytest.raises(UnsupportedPackageVersionError, match="version"):
        PackageVersion.parse(text)


@pytest.mark.parametrize(
    ("version", "breaking"),
    [
        ("3.0.3", "4"),
        ("0.13.3", "0.14"),
        ("0.0.4", "0.1"),
        ("0", "0.1"),
        ("6.0.12.20260518", "7"),
    ],
)
def test_the_next_breaking_release_of_a_version(version, breaking):
    assert PackageVersion.parse(
        version
    ).next_breaking_release() == PackageVersion.parse(breaking)


@pytest.mark.parametrize(
    ("version", "pre_release"),
    [
        ("1.0.0rc1", True),
        ("2.0.0b3", True),
        ("1.0.0a1", True),
        ("1.0.dev2", True),
        ("1.0.0", False),
        ("1.0.0.post1", False),
    ],
)
def test_a_version_before_its_final_release_is_a_pre_release(
    version, pre_release
):
    assert PackageVersion.parse(version).is_pre_release is pre_release


@pytest.mark.parametrize(
    "text",
    ["invoke>=3.0.3,<4", "invoke<4,>=3.0.3", "invoke >= 3.0.3, < 4"],
)
def test_a_floor_and_a_ceiling_declare_a_range(text):
    assert parse(text) == RangedRequirement(
        name="invoke",
        floor=PackageVersion.parse("3.0.3"),
        ceiling=PackageVersion.parse("4"),
    )


def test_an_equality_declares_an_exact_requirement():
    assert parse("pydantic==2.14.2") == ExactRequirement(
        name="pydantic", version=PackageVersion.parse("2.14.2")
    )


def test_a_package_name_is_normalised():
    assert parse("Py_YAML==6.0.3").name == "py-yaml"


@pytest.mark.parametrize(
    "text",
    [
        "psutil>=6",
        "psutil<8",
        "rich",
        "x~=1.0",
        "x==6.*",
        "x>=1,>=2",
        "x>=1,<2,!=1.5",
        "x[extra]>=1,<2",
        "x>=1,<2; python_version > '3'",
    ],
)
def test_any_other_requirement_is_unrecognised(text):
    assert parse(text) == UnrecognisedRequirement(text)


@pytest.mark.parametrize(
    ("requirement", "expected"),
    [
        ("invoke>=3.0.3,<4", ()),
        ("invoke>=3.0.0,<4", (Departure.FLOOR_IS_NOT_THE_LOCKED_VERSION,)),
        ("invoke>=3.0.4,<4", (Departure.FLOOR_IS_NOT_THE_LOCKED_VERSION,)),
        (
            "invoke>=3.0.3,<5",
            (Departure.CEILING_IS_NOT_THE_NEXT_BREAKING_RELEASE,),
        ),
        (
            "invoke>=3.0.3,<3.1",
            (Departure.CEILING_IS_NOT_THE_NEXT_BREAKING_RELEASE,),
        ),
        (
            "invoke>=3.0.0,<5",
            (
                Departure.FLOOR_IS_NOT_THE_LOCKED_VERSION,
                Departure.CEILING_IS_NOT_THE_NEXT_BREAKING_RELEASE,
            ),
        ),
        ("invoke==3.0.3", ()),
        ("invoke==3.0.2", (Departure.EXACT_PIN_IS_NOT_THE_LOCKED_VERSION,)),
        ("invoke>=3", (Departure.UNRECOGNISED,)),
    ],
)
def test_the_departures_of_a_requirement_from_the_convention(
    requirement, expected
):
    locked = PackageVersion.parse("3.0.3")

    assert departures(parse(requirement), locked) == expected


def test_a_manifest_separates_its_groups_from_everything_else():
    manifest = Manifest.parse("""\
[project]
name = "example"

[dependency-groups]
build = ["invoke>=3.0.3,<4"]
dev = ["ruff==0.15.16", { include-group = "build" }]

[tool.uv]
prerelease = "allow"
""")

    assert manifest.groups == {
        "build": (parse("invoke>=3.0.3,<4"),),
        "dev": (
            parse("ruff==0.15.16"),
            UnrecognisedRequirement("{'include-group': 'build'}"),
        ),
    }
    assert manifest.outside_the_groups == {
        "project": {"name": "example"},
        "tool": {"uv": {"prerelease": "allow"}},
    }


LOCKED_PROJECT = """\
version = 1

[[package]]
name = "example"
source = { virtual = "." }
"""


def _locked(name: str, version: str) -> str:
    return f"""
[[package]]
name = "{name}"
version = "{version}"
source = {{ registry = "https://pypi.org/simple" }}
"""


def test_a_lockfile_gives_each_package_by_name_without_the_project():
    lockfile = Lockfile.parse(
        LOCKED_PROJECT + _locked("Py_YAML", "6.0.3") + _locked("ruff", "0.15")
    )

    assert lockfile.packages == {
        "py-yaml": LockedPackage("py-yaml", PackageVersion.parse("6.0.3")),
        "ruff": LockedPackage("ruff", PackageVersion.parse("0.15")),
    }


def test_a_package_locked_twice_is_refused():
    with pytest.raises(DuplicateLockedPackageError, match="ruff"):
        Lockfile.parse(_locked("ruff", "0.15.16") + _locked("ruff", "0.15.17"))


def test_a_locked_package_with_an_unsupported_version_is_named():
    with pytest.raises(
        UnsupportedPackageVersionError, match=r"ruff.*1\.0\+local"
    ):
        Lockfile.parse(_locked("ruff", "1.0+local"))
