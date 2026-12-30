import hashlib
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from invoke import Context

from tasks import attestation, github
from tasks.attestation import StagedRelease
from tasks.shared.paths import RELEASE_STAGING, REPO_ROOT, TREE_ARTEFACTS

_STAGING = Path("dist/release")
_VERIFY_PROGRAMS = (
    "accelerator-verify-darwin-arm64",
    "accelerator-verify-darwin-x64",
    "accelerator-verify-linux-arm64",
    "accelerator-verify-linux-x64",
)


@dataclass(frozen=True)
class Checkout:
    root: Path
    published: tuple[Path, ...]
    step_output: Path

    @property
    def staging(self) -> Path:
        return self.root / _STAGING

    @property
    def manifest(self) -> Path:
        return self.staging / "manifest.json"

    def stage(self, cut: str) -> None:
        for path in (
            *self.published,
            *(self.staging / name for name in _VERIFY_PROGRAMS),
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{path.name} of the {cut} cut")
        self.manifest.write_text(
            json.dumps({"cut": cut, "artifacts": dict.fromkeys(TREE_ARTEFACTS)})
        )

    def checksums_handed_over(self) -> list[Path]:
        return [
            Path(line.removeprefix("subject-checksums="))
            for line in self.step_output.read_text().splitlines()
        ]


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Checkout:
    root = tmp_path / "checkout"
    in_real_checkout = StagedRelease.in_checkout

    def in_moved_checkout() -> StagedRelease:
        release = in_real_checkout()
        return StagedRelease(
            published=tuple(_moved(path, root) for path in release.published),
        )

    monkeypatch.setattr(StagedRelease, "in_checkout", in_moved_checkout)
    step_output = tmp_path / "step-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(step_output))
    checkout = Checkout(root, in_moved_checkout().published, step_output)
    checkout.stage("first")
    return checkout


def _moved(path: Path, root: Path) -> Path:
    return root / path.relative_to(REPO_ROOT)


def _check() -> None:
    attestation.check_published_files(MagicMock(spec=Context))


def _digests(checksums: str) -> Mapping[str, str]:
    lines = (line.split("  ") for line in checksums.splitlines())
    return {name: digest for digest, name in lines}


def _digests_on_disk(checkout: Checkout) -> Mapping[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in checkout.published
    }


def test_the_checksums_file_has_one_line_for_each_published_file(checkout):
    _check()

    checksums = Path(os.environ["RUNNER_TEMP"]) / "published-files.sha256"
    assert sorted(checksums.read_text().splitlines()) == sorted(
        f"{digest}  {name}"
        for name, digest in _digests_on_disk(checkout).items()
    )
    assert checksums.read_text().endswith("\n")
    assert checkout.step_output.read_text() == (
        f"subject-checksums={checksums}\n"
    )


@pytest.mark.parametrize("program", _VERIFY_PROGRAMS)
def test_a_verify_program_is_not_attested(checkout, program):
    _check()

    [checksums] = checkout.checksums_handed_over()
    assert program not in _digests(checksums.read_text())


def test_a_second_cut_in_the_same_folder_gets_its_own_digests(checkout):
    _check()
    first_digests = _digests_on_disk(checkout)
    checkout.stage("second")

    _check()

    _, second = checkout.checksums_handed_over()
    assert _digests(second.read_text()) == _digests_on_disk(checkout)
    assert first_digests.items().isdisjoint(_digests_on_disk(checkout).items())


def test_a_file_added_to_the_published_list_is_uploaded_and_attested(
    checkout, monkeypatch
):
    added = "accelerator-added-later"
    subbinary_uploads = github._subbinary_uploads
    monkeypatch.setattr(
        github,
        "_subbinary_uploads",
        lambda tokens: [*subbinary_uploads(tokens), RELEASE_STAGING / added],
    )
    (checkout.staging / added).write_text("added later")

    _check()

    [checksums] = checkout.checksums_handed_over()
    assert added in _digests(checksums.read_text())
    assert added in _uploaded_names(checkout, monkeypatch)


def _uploaded_names(checkout: Checkout, monkeypatch) -> set[str]:
    monkeypatch.setattr(github, "RELEASE_MANIFEST", checkout.manifest)
    monkeypatch.setattr(github, "_release_reverifies", lambda *_: [])
    monkeypatch.setattr(Path, "exists", lambda _: True)
    uploaded = []
    monkeypatch.setattr(
        github, "_upload_clobber", lambda _, __, path: uploaded.append(path)
    )
    github.upload_and_verify_release(MagicMock(spec=Context), "1.20.0")
    return {path.name for path in uploaded}
