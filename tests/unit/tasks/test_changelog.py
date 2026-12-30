import re

import pytest
import semver
from invoke import Context

from tasks import changelog

UNRELEASED = """\
# Changelog

## [Unreleased]

### Added

- **A wrapped entry.** It names `a --flag`
  and goes on.

  A second paragraph.

## [1.0.0] - 2026-01-01

### Fixed

- An earlier fix.
"""


@pytest.fixture
def released(tmp_path, monkeypatch) -> str:
    path = tmp_path / "CHANGELOG.md"
    path.write_text(UNRELEASED)
    monkeypatch.setattr(changelog, "CHANGELOG", path)
    monkeypatch.setattr(
        changelog.version,
        "read",
        lambda _context, print_to_stdout: semver.Version.parse("1.1.0"),
    )
    changelog.release(Context())
    return path.read_text()


def test_a_release_heads_the_unreleased_entries_with_its_version(released):
    heading = re.search(
        r"^## \[1\.1\.0\] - \d{4}-\d{2}-\d{2}$", released, re.MULTILINE
    )

    assert heading is not None
    assert released == UNRELEASED.replace(
        "## [Unreleased]\n", f"## [Unreleased]\n\n{heading[0]}\n"
    )
