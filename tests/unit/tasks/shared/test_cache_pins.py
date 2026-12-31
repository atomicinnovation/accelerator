import re
import shutil
from pathlib import Path

import pytest

from tasks.shared.cache_pins import (
    CARGO_ABOUT,
    CARGO_LLVM_COV,
    CARGO_PUBLIC_API,
    CARGO_PUP,
    CARGO_ZIGBUILD,
    REPOSITORY_PIN_SOURCES,
    RUST_CACHE_JOBS,
    ZIGLANG,
    MiseTool,
    PinLocation,
    PinSources,
    RustModuleConstant,
    UnknownRustCacheJobError,
    UnsafePinVersionError,
    UvLockPackage,
    job_pins,
    key_input,
    main,
    manifest_hash,
    pin_fragment,
)
from tasks.shared.paths import CLI_WORKSPACE_CARGO_TOML, REPO_ROOT
from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.mise_task_graph import tasks_reached_by

WORKFLOW = REPO_ROOT / ".github/workflows/main.yml"

PINS_NEEDED_BY_TASK = {
    "deps:install:pup": {CARGO_PUP},
    "deps:install:public-api": {CARGO_PUBLIC_API},
    "deps:install:cargo-about": {CARGO_ABOUT},
    "test:unit:cli": {CARGO_LLVM_COV},
    "prerelease:prepare": {CARGO_ZIGBUILD, ZIGLANG},
    "release:prepare": {CARGO_ZIGBUILD, ZIGLANG},
}
ALL_PINS = (
    CARGO_PUP,
    CARGO_PUBLIC_API,
    CARGO_ABOUT,
    CARGO_LLVM_COV,
    CARGO_ZIGBUILD,
    ZIGLANG,
)
UNRELATED_LOCKED_PACKAGE = PinLocation("circus", UvLockPackage("circus"))

WORKSPACE_MANIFEST = """\
[workspace]
members = ["launcher"]

[workspace.package]
version = "1.24.0"
edition = "2024"

[workspace.dependencies]
anyhow = "1.0"
serde = { version = "1.0", features = ["derive"] }

[profile.release]
lto = true

[profile.dev.package."*"]
opt-level = 1

[patch.crates-io]
include-flate-compress = { path = "patches/include-flate-compress" }
"""


def _manifest(tmp_path: Path, text: str) -> Path:
    manifest = tmp_path / "Cargo.toml"
    manifest.write_text(text)
    return manifest


def _rewritten(old: str, new: str) -> str:
    assert WORKSPACE_MANIFEST.count(old) == 1
    return WORKSPACE_MANIFEST.replace(old, new)


def _hash_of(tmp_path: Path, text: str) -> str:
    return manifest_hash(_manifest(tmp_path, text))


def test_the_manifest_hash_is_a_sha256_hex_digest(tmp_path):
    assert re.fullmatch(r"[0-9a-f]{64}", _hash_of(tmp_path, WORKSPACE_MANIFEST))


def test_a_version_bump_leaves_the_manifest_hash_unchanged(tmp_path):
    bumped = _rewritten('version = "1.24.0"', 'version = "1.25.0-pre.1"')

    assert _hash_of(tmp_path, bumped) == _hash_of(tmp_path, WORKSPACE_MANIFEST)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param("lto = true", "lto = false", id="profile"),
        pytest.param(
            '{ path = "patches/include-flate-compress" }',
            '{ path = "patches/other" }',
            id="patch",
        ),
        pytest.param('anyhow = "1.0"', 'anyhow = "1.1"', id="dependencies"),
    ],
)
def test_a_change_in_a_hashed_section_changes_the_manifest_hash(
    tmp_path, old, new
):
    assert _hash_of(tmp_path, _rewritten(old, new)) != _hash_of(
        tmp_path, WORKSPACE_MANIFEST
    )


@pytest.mark.parametrize(
    "section",
    [
        pytest.param(
            '[patch.crates-io]\ninclude-flate-compress = { path = "patches/'
            'include-flate-compress" }\n',
            id="patch",
        ),
        pytest.param(
            '[profile.release]\nlto = true\n\n[profile.dev.package."*"]\n'
            "opt-level = 1\n\n",
            id="profile",
        ),
        pytest.param(
            '[workspace.dependencies]\nanyhow = "1.0"\nserde = { version = '
            '"1.0", features = ["derive"] }\n\n',
            id="dependencies",
        ),
    ],
)
def test_removing_a_hashed_section_changes_the_manifest_hash(tmp_path, section):
    assert _hash_of(tmp_path, _rewritten(section, "")) != _hash_of(
        tmp_path, WORKSPACE_MANIFEST
    )


def test_comments_key_order_and_layout_leave_the_manifest_hash_unchanged(
    tmp_path,
):
    reformatted = _rewritten(
        'anyhow = "1.0"\nserde = { version = "1.0", features = ["derive"] }',
        "# shared dependency versions\n"
        'serde   =   { features = [ "derive" ], version = "1.0" }\n'
        'anyhow = "1.0"',
    )

    assert _hash_of(tmp_path, reformatted) == _hash_of(
        tmp_path, WORKSPACE_MANIFEST
    )


def _rust_cache_jobs() -> dict[str, dict]:
    jobs = load_yaml(WORKFLOW.read_text())["jobs"]
    return {
        name: job
        for name, job in jobs.items()
        if any(
            "Swatinem/rust-cache" in step.get("uses", "")
            for step in job.get("steps", [])
        )
    }


def _pins_needed_by(job: dict) -> set[PinLocation]:
    return {
        pin
        for task in tasks_reached_by(job)
        for pin in PINS_NEEDED_BY_TASK.get(task, set())
    }


def _copied_sources(tmp_path: Path) -> PinSources:
    copies = tmp_path / "pin-sources"
    copies.mkdir()
    return PinSources(
        mise_toml=Path(
            shutil.copy(REPOSITORY_PIN_SOURCES.mise_toml, copies / "mise.toml")
        ),
        rust_pins=Path(
            shutil.copy(REPOSITORY_PIN_SOURCES.rust_pins, copies / "rust.py")
        ),
        uv_lock=Path(
            shutil.copy(REPOSITORY_PIN_SOURCES.uv_lock, copies / "uv.lock")
        ),
    )


def _rewrite(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert text.count(old) == 1, f"{old!r} is not on exactly one line"
    path.write_text(text.replace(old, new))


def _set_pin(sources: PinSources, location: PinLocation, version: str) -> None:
    current = sources.read(location).version
    match location.source:
        case RustModuleConstant(name):
            _rewrite(
                sources.rust_pins,
                f'{name} = "{current}"',
                f'{name} = "{version}"',
            )
        case MiseTool(name):
            _rewrite(
                sources.mise_toml,
                f'"{name}" = "{current}"',
                f'"{name}" = "{version}"',
            )
        case UvLockPackage(name):
            _rewrite(
                sources.uv_lock,
                f'name = "{name}"\nversion = "{current}"',
                f'name = "{name}"\nversion = "{version}"',
            )


def _fragments(sources: PinSources) -> dict[str, str]:
    return {job: pin_fragment(job, sources) for job in RUST_CACHE_JOBS}


def test_the_rust_cache_jobs_are_the_jobs_with_a_rust_cache_step():
    assert set(_rust_cache_jobs()) == RUST_CACHE_JOBS


@pytest.mark.parametrize("job", sorted(RUST_CACHE_JOBS))
def test_a_job_is_keyed_on_exactly_the_pins_its_tasks_need(job):
    pinned_tools = {pin.tool for pin in job_pins(job, REPOSITORY_PIN_SOURCES)}

    assert pinned_tools == {
        pin.tool for pin in _pins_needed_by(_rust_cache_jobs()[job])
    }


def test_a_job_needing_no_pin_has_an_empty_fragment():
    assert pin_fragment("test-e2e", REPOSITORY_PIN_SOURCES) == ""


def test_a_fragment_names_each_pinned_tool_and_version_in_order(tmp_path):
    sources = _copied_sources(tmp_path)
    _set_pin(sources, CARGO_PUP, "1.2.3")
    _set_pin(sources, CARGO_PUBLIC_API, "4.5.6")

    assert (
        pin_fragment("check-architecture", sources)
        == "-cargo-pup-1.2.3-cargo-public-api-4.5.6"
    )


@pytest.mark.parametrize(
    ("source", "old", "new"),
    [
        pytest.param("mise_toml", 'jq = "1.7.1"', 'jq = "1.8.0"', id="mise"),
        pytest.param(
            "rust_pins",
            'LAUNCHER_CRATE = "accelerator"',
            'LAUNCHER_CRATE = "renamed"',
            id="rust",
        ),
    ],
)
def test_an_unrelated_change_leaves_every_fragment_unchanged(
    tmp_path, source, old, new
):
    sources = _copied_sources(tmp_path)
    before = _fragments(sources)

    _rewrite(getattr(sources, source), old, new)

    assert _fragments(sources) == before


def test_an_unrelated_locked_package_leaves_every_fragment_unchanged(tmp_path):
    sources = _copied_sources(tmp_path)
    before = _fragments(sources)

    _set_pin(sources, UNRELATED_LOCKED_PACKAGE, "99.0.0")

    assert _fragments(sources) == before


@pytest.mark.parametrize("pin", ALL_PINS, ids=lambda pin: pin.tool)
def test_a_pin_bump_changes_the_fragment_of_exactly_the_jobs_needing_it(
    tmp_path, pin
):
    sources = _copied_sources(tmp_path)
    before = _fragments(sources)

    _set_pin(sources, pin, "99.0.0")

    after = _fragments(sources)
    changed = {job for job in RUST_CACHE_JOBS if after[job] != before[job]}
    assert changed == {
        job
        for job, definition in _rust_cache_jobs().items()
        if pin in _pins_needed_by(definition)
    }


@pytest.mark.parametrize(
    "version",
    ["1.0\nkey=injected", "1.0;rm", "$(id)", "1.0 2.0", "`id`"],
)
def test_an_unsafe_pin_version_is_refused(tmp_path, version):
    sources = _copied_sources(tmp_path)
    _rewrite(
        sources.rust_pins,
        f'PUP_VERSION = "{sources.read(CARGO_PUP).version}"',
        f"PUP_VERSION = {version!r}",
    )

    with pytest.raises(UnsafePinVersionError, match="cargo-pup"):
        pin_fragment("check-architecture", sources)


def test_an_unknown_job_is_refused():
    with pytest.raises(UnknownRustCacheJobError, match="check-docs"):
        pin_fragment("check-docs", REPOSITORY_PIN_SOURCES)


def test_the_key_input_is_the_manifest_hash_followed_by_the_fragment(
    tmp_path,
):
    manifest = _manifest(tmp_path, WORKSPACE_MANIFEST)

    assert key_input(
        "check-attribution", manifest, REPOSITORY_PIN_SOURCES
    ) == manifest_hash(manifest) + pin_fragment(
        "check-attribution", REPOSITORY_PIN_SOURCES
    )


def test_main_prints_the_named_jobs_key_input_as_a_step_output(capsys):
    assert main(["check-architecture"]) == 0

    assert capsys.readouterr().out == (
        "key="
        + key_input(
            "check-architecture",
            CLI_WORKSPACE_CARGO_TOML,
            REPOSITORY_PIN_SOURCES,
        )
        + "\n"
    )


def test_main_fails_for_an_unknown_job(capsys):
    assert main(["check-docs"]) != 0

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "check-docs" in captured.err
