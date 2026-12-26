"""Holds every seamed binary to the one shared test-loopback seam.

The release guard's `cargo check --release` runs over the seamed set alone,
so a binary that carries the seam outside that set, or that copies the seam
instead of taking it from `cli/test-loopback-seam`, escapes it.
"""

import re
from collections.abc import Mapping
from pathlib import Path

import pytest

from tasks.shared.dev_builds import LAUNCHER, SUBBINARIES
from tasks.shared.paths import (
    CLI_DIR,
    CLI_WORKSPACE_CARGO_TOML,
    cli_member_manifests,
    load_toml,
)

SEAM_PACKAGE = "test-loopback-seam"
SEAM_SOURCE = CLI_DIR / SEAM_PACKAGE / "src" / "lib.rs"

RELEASE_CONTRACT = {
    "_TEST_LOOPBACK_MARKER": 1,
    '#[cfg(feature = "test-loopback")]': 2,
    '#[cfg(all(feature = "test-loopback", not(debug_assertions)))]': 1,
}

_DECLARATION = re.compile(
    r'(?m)^test_loopback_seam::declare!\(\s*"(?P<infix>[^"]*)"\s*\)\s*;'
)
_KEPT_MARKER = re.compile(r"test_loopback_seam::keep_marker!\(\s*\)\s*;")
_MAIN_BODY = re.compile(r"(?m)^fn\s+main\s*\([^)]*\)[^{]*\{")
_LEADING_COMMENTS = re.compile(r"\A(?:\s+|//[^\n]*|/\*.*?\*/)*", re.DOTALL)
_OWN_MARKER = re.compile(
    r"\b(?:const|static)\s+(?:mut\s+)?TEST_LOOPBACK_MARKER\b"
)
_DEPENDENCY_TABLES = ("dependencies", "dev-dependencies", "build-dependencies")


def _marker_infixes() -> dict[str, str]:
    return {
        binary.package: binary.loopback_marker_infix
        for binary in (LAUNCHER, *SUBBINARIES)
        if binary.loopback_marker_infix is not None
    }


def _members(workspace_manifest: Path) -> dict[str, Path]:
    crates = {}
    for manifest in cli_member_manifests(workspace_manifest):
        crates[load_toml(manifest)["package"]["name"]] = manifest.parent
    return crates


def _dependency_tables(manifest: dict) -> list[dict]:
    targets = manifest.get("target", {}).values()
    return [
        table.get(name, {})
        for table in (manifest, *targets)
        for name in _DEPENDENCY_TABLES
    ]


def _workspace_dependencies(workspace_manifest: Path) -> dict:
    workspace = load_toml(workspace_manifest)["workspace"]
    return workspace.get("dependencies", {})


def _resolved_package(name: str, spec: object, inherited: dict) -> str:
    if not isinstance(spec, dict):
        return name
    if spec.get("workspace") is True:
        return _resolved_package(name, inherited.get(name), {})
    return spec.get("package", name)


def _depends_on_the_seam(crate: Path, inherited: dict) -> bool:
    manifest = load_toml(crate / "Cargo.toml")
    return any(
        _resolved_package(name, spec, inherited) == SEAM_PACKAGE
        for table in _dependency_tables(manifest)
        for name, spec in table.items()
    )


def _starts_by_keeping_the_marker(main_source: str) -> bool:
    opening = _MAIN_BODY.search(main_source)
    if opening is None:
        return False
    body = main_source[opening.end() :]
    first_statement = body[_LEADING_COMMENTS.match(body).end() :]
    return _KEPT_MARKER.match(first_statement) is not None


def _own_marker_definitions(crate: Path) -> list[str]:
    return sorted(
        source.relative_to(crate / "src").as_posix()
        for source in (crate / "src").rglob("*.rs")
        if _OWN_MARKER.search(source.read_text())
    )


def _seamed_crate_violations(
    package: str, crate: Path | None, infix: str
) -> list[str]:
    if crate is None:
        return [f"{package}: seamed but not a workspace member"]
    main = crate / "src" / "main.rs"
    if not main.is_file():
        return [f"{package}: seamed but has no src/main.rs"]
    main_source = main.read_text()
    violations = []
    declared = _DECLARATION.findall(main_source)
    if declared != [infix]:
        violations.append(
            f"{package}: main.rs declares the seam as {declared},"
            f' not once as test_loopback_seam::declare!("{infix}")'
        )
    if not _starts_by_keeping_the_marker(main_source):
        violations.append(
            f"{package}: main does not start with"
            " test_loopback_seam::keep_marker!();"
        )
    violations.extend(
        f"{package}: {source} defines its own TEST_LOOPBACK_MARKER"
        for source in _own_marker_definitions(crate)
    )
    return violations


def seam_violations(
    workspace_manifest: Path, marker_infixes: Mapping[str, str]
) -> list[str]:
    members = _members(workspace_manifest)
    inherited = _workspace_dependencies(workspace_manifest)
    violations = [
        violation
        for package, infix in sorted(marker_infixes.items())
        for violation in _seamed_crate_violations(
            package, members.get(package), infix
        )
    ]
    violations.extend(
        f"{package}: depends on {SEAM_PACKAGE} outside the seamed set"
        for package, crate in sorted(members.items())
        if package not in marker_infixes
        and _depends_on_the_seam(crate, inherited)
    )
    return violations


def release_contract_violations(seam_source: Path) -> list[str]:
    text = seam_source.read_text()
    return [
        f"{seam_source.name} writes {literal} {text.count(literal)} times,"
        f" not {expected}"
        for literal, expected in RELEASE_CONTRACT.items()
        if text.count(literal) != expected
    ]


def test_the_seamed_binaries_take_the_shared_seam() -> None:
    assert seam_violations(CLI_WORKSPACE_CARGO_TOML, _marker_infixes()) == []


def test_the_seam_writes_its_release_contract_literally() -> None:
    assert release_contract_violations(SEAM_SOURCE) == []


_SEAMED_MAIN = """\
test_loopback_seam::declare!("SEAMED");

fn main() -> ExitCode {
    // Read before anything else runs.
    test_loopback_seam::keep_marker!();
    run()
}
"""

_SEAMED_MANIFEST = """\
[package]
name = "{package}"

[dependencies]
test-loopback-seam = {{ path = "../test-loopback-seam" }}
"""

_PLAIN_MANIFEST = """\
[package]
name = "{package}"
"""


class _Workspace:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.manifest = root / "Cargo.toml"
        self._members: list[str] = []
        self._inherited = ""
        self.add("seamed", _SEAMED_MANIFEST, {"main.rs": _SEAMED_MAIN})

    def add(
        self, package: str, manifest: str, sources: Mapping[str, str]
    ) -> None:
        crate = self.root / package
        (crate / "src").mkdir(parents=True)
        (crate / "Cargo.toml").write_text(manifest.format(package=package))
        for name, text in sources.items():
            (crate / "src" / name).write_text(text)
        self._members.append(package)
        self._write_manifest()

    def inherit(self, dependencies: str) -> None:
        self._inherited = dependencies
        self._write_manifest()

    def _write_manifest(self) -> None:
        members = ", ".join(f'"{member}"' for member in self._members)
        self.manifest.write_text(
            f"[workspace]\nmembers = [{members}]\n"
            f"\n[workspace.dependencies]\n{self._inherited}"
        )

    def write(self, source: str, text: str) -> None:
        (self.root / "seamed" / "src" / source).write_text(text)

    def violations(
        self, marker_infixes: Mapping[str, str] | None = None
    ) -> list[str]:
        return seam_violations(
            self.manifest, marker_infixes or {"seamed": "SEAMED"}
        )


@pytest.fixture
def workspace(tmp_path: Path) -> _Workspace:
    return _Workspace(tmp_path)


def test_a_seamed_crate_on_the_shared_seam_conforms(
    workspace: _Workspace,
) -> None:
    assert workspace.violations() == []


def test_a_seamed_main_defining_its_own_marker_const_is_refused(
    workspace: _Workspace,
) -> None:
    workspace.write(
        "main.rs",
        _SEAMED_MAIN
        + 'const TEST_LOOPBACK_MARKER: &str = "ACCELERATOR_SEAMED";\n',
    )
    assert workspace.violations() == [
        "seamed: main.rs defines its own TEST_LOOPBACK_MARKER"
    ]


def test_a_submodule_defining_a_marker_static_is_refused(
    workspace: _Workspace,
) -> None:
    workspace.write(
        "loopback.rs",
        'pub static TEST_LOOPBACK_MARKER: &str = "ACCELERATOR_SEAMED";\n',
    )
    assert workspace.violations() == [
        "seamed: loopback.rs defines its own TEST_LOOPBACK_MARKER"
    ]


def test_a_seamed_main_without_the_declaration_is_refused(
    workspace: _Workspace,
) -> None:
    workspace.write(
        "main.rs",
        _SEAMED_MAIN.replace('test_loopback_seam::declare!("SEAMED");', ""),
    )
    assert workspace.violations() == [
        "seamed: main.rs declares the seam as [],"
        ' not once as test_loopback_seam::declare!("SEAMED")'
    ]


def test_a_seamed_main_declaring_another_crates_infix_is_refused(
    workspace: _Workspace,
) -> None:
    workspace.write("main.rs", _SEAMED_MAIN.replace('"SEAMED"', '"JIRA"'))
    assert workspace.violations() == [
        "seamed: main.rs declares the seam as ['JIRA'],"
        ' not once as test_loopback_seam::declare!("SEAMED")'
    ]


def test_a_seamed_main_declaring_the_seam_twice_is_refused(
    workspace: _Workspace,
) -> None:
    workspace.write(
        "main.rs",
        'test_loopback_seam::declare!("SEAMED");\n' + _SEAMED_MAIN,
    )
    assert workspace.violations() == [
        "seamed: main.rs declares the seam as ['SEAMED', 'SEAMED'],"
        ' not once as test_loopback_seam::declare!("SEAMED")'
    ]


def test_a_commented_out_declaration_is_not_a_declaration(
    workspace: _Workspace,
) -> None:
    workspace.write(
        "main.rs",
        _SEAMED_MAIN.replace(
            'test_loopback_seam::declare!("SEAMED");',
            '// test_loopback_seam::declare!("SEAMED");',
        ),
    )
    assert workspace.violations() == [
        "seamed: main.rs declares the seam as [],"
        ' not once as test_loopback_seam::declare!("SEAMED")'
    ]


def test_a_documented_example_main_is_not_the_binarys_main(
    workspace: _Workspace,
) -> None:
    workspace.write(
        "main.rs",
        "/// ```\n/// fn main() {}\n/// ```\nfn helper() {}\n\n" + _SEAMED_MAIN,
    )
    assert workspace.violations() == []


def test_a_seamed_package_missing_from_the_workspace_is_refused(
    workspace: _Workspace,
) -> None:
    assert workspace.violations({"seamed": "SEAMED", "gone": "GONE"}) == [
        "gone: seamed but not a workspace member"
    ]


def test_a_seamed_package_without_a_main_is_refused(
    workspace: _Workspace,
) -> None:
    (workspace.root / "seamed" / "src" / "main.rs").unlink()
    assert workspace.violations() == ["seamed: seamed but has no src/main.rs"]


@pytest.mark.parametrize(
    "main",
    [
        _SEAMED_MAIN.replace("    test_loopback_seam::keep_marker!();\n", ""),
        _SEAMED_MAIN.replace(
            "    test_loopback_seam::keep_marker!();\n    run()\n",
            "    let code = run();\n"
            "    test_loopback_seam::keep_marker!();\n"
            "    code\n",
        ),
    ],
    ids=["missing", "not-first"],
)
def test_a_main_that_does_not_start_by_keeping_the_marker_is_refused(
    workspace: _Workspace, main: str
) -> None:
    workspace.write("main.rs", main)
    assert workspace.violations() == [
        "seamed: main does not start with test_loopback_seam::keep_marker!();"
    ]


_STRAY_MANIFEST = """\
[package]
name = "{{package}}"

[{table}]
{dependency}
"""

_SEAM_BY_PATH = 'test-loopback-seam = {{ path = "../seam" }}'
_SEAM_RENAMED = 'seam = {{ package = "test-loopback-seam", path = "../seam" }}'


@pytest.mark.parametrize(
    ("table", "dependency"),
    [
        ("dependencies", _SEAM_BY_PATH),
        ("dev-dependencies", _SEAM_BY_PATH),
        ("build-dependencies", _SEAM_BY_PATH),
        ("target.'cfg(unix)'.dependencies", _SEAM_BY_PATH),
        ("target.'cfg(unix)'.dev-dependencies", _SEAM_BY_PATH),
        ("dependencies", _SEAM_RENAMED),
    ],
    ids=[
        "dependencies",
        "dev-dependencies",
        "build-dependencies",
        "target-dependencies",
        "target-dev-dependencies",
        "renamed",
    ],
)
def test_a_member_on_the_seam_outside_the_seamed_set_is_refused(
    workspace: _Workspace, table: str, dependency: str
) -> None:
    workspace.add(
        "stray",
        _STRAY_MANIFEST.format(table=table, dependency=dependency),
        {"main.rs": _SEAMED_MAIN},
    )
    assert workspace.violations() == [
        f"stray: depends on {SEAM_PACKAGE} outside the seamed set"
    ]


@pytest.mark.parametrize(
    ("name", "inherited"),
    [
        ("seam", '{ package = "test-loopback-seam", path = "seam" }'),
        ("test-loopback-seam", '{ path = "seam" }'),
    ],
    ids=["renamed", "by-name"],
)
def test_a_member_inheriting_the_seam_outside_the_seamed_set_is_refused(
    workspace: _Workspace, name: str, inherited: str
) -> None:
    workspace.inherit(f"{name} = {inherited}\n")
    workspace.add(
        "stray",
        _STRAY_MANIFEST.format(
            table="dependencies",
            dependency=f"{name} = {{{{ workspace = true }}}}",
        ),
        {"main.rs": _SEAMED_MAIN},
    )
    assert workspace.violations() == [
        f"stray: depends on {SEAM_PACKAGE} outside the seamed set"
    ]


def test_a_member_renaming_another_package_to_the_seams_name_conforms(
    workspace: _Workspace,
) -> None:
    workspace.add(
        "plain",
        _STRAY_MANIFEST.format(
            table="dependencies",
            dependency=(
                'test-loopback-seam = {{ package = "other", path = "../o" }}'
            ),
        ),
        {"lib.rs": ""},
    )
    assert workspace.violations() == []


def test_a_member_off_the_seam_outside_the_seamed_set_conforms(
    workspace: _Workspace,
) -> None:
    workspace.add("plain", _PLAIN_MANIFEST, {"lib.rs": ""})
    assert workspace.violations() == []


_SEAM_SOURCE = """\
#[macro_export]
macro_rules! declare {
    ($binary:literal) => {
        #[cfg(all(feature = "test-loopback", not(debug_assertions)))]
        compile_error!(
            "test-loopback must never be enabled in a release build"
        );

        #[cfg(feature = "test-loopback")]
        const TEST_LOOPBACK_MARKER: &str =
            ::core::concat!("ACCELERATOR_", $binary, "_TEST_LOOPBACK_MARKER");
    };
}

#[macro_export]
macro_rules! keep_marker {
    () => {
        #[cfg(feature = "test-loopback")]
        ::std::hint::black_box(TEST_LOOPBACK_MARKER);
    };
}
"""


def test_a_seam_source_writing_its_release_contract_conforms(
    tmp_path: Path,
) -> None:
    seam_source = tmp_path / "lib.rs"
    seam_source.write_text(_SEAM_SOURCE)
    assert release_contract_violations(seam_source) == []


@pytest.mark.parametrize(
    ("written", "rewritten", "expected"),
    [
        (
            '"_TEST_LOOPBACK_MARKER"',
            '"_LOOPBACK_MARKER"',
            ["lib.rs writes _TEST_LOOPBACK_MARKER 0 times, not 1"],
        ),
        (
            '#[cfg(feature = "test-loopback")]\n        const',
            '#[cfg(feature = "loopback")]\n        const',
            ['lib.rs writes #[cfg(feature = "test-loopback")] 1 times, not 2'],
        ),
        (
            '#[cfg(feature = "test-loopback")]\n        ::std',
            "#[cfg(test)]\n        ::std",
            ['lib.rs writes #[cfg(feature = "test-loopback")] 1 times, not 2'],
        ),
        (
            "not(debug_assertions)",
            "not(test)",
            [
                "lib.rs writes"
                ' #[cfg(all(feature = "test-loopback", not(debug_assertions)))]'
                " 0 times, not 1"
            ],
        ),
    ],
    ids=["marker-suffix", "marker-gate", "read-gate", "release-condition"],
)
def test_a_seam_source_departing_from_its_release_contract_is_refused(
    tmp_path: Path, written: str, rewritten: str, expected: list[str]
) -> None:
    seam_source = tmp_path / "lib.rs"
    seam_source.write_text(_SEAM_SOURCE.replace(written, rewritten))
    assert release_contract_violations(seam_source) == expected
