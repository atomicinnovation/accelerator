import re
from pathlib import Path

import pytest

from tasks.shared.cache_pins import manifest_hash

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

    assert _hash_of(tmp_path, bumped) == _hash_of(
        tmp_path, WORKSPACE_MANIFEST
    )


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
def test_removing_a_hashed_section_changes_the_manifest_hash(
    tmp_path, section
):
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
