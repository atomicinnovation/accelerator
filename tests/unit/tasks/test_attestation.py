import hashlib
import json
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from invoke import Context

from tasks import attestation, github
from tasks.attestation import StagedRelease, UnexpectedReleaseFilesError
from tasks.shared.paths import RELEASE_STAGING, REPO_ROOT, TREE_ARTEFACTS

_STAGING = Path("dist/release")
_VERIFY_PROGRAMS = (
    "accelerator-verify-darwin-arm64",
    "accelerator-verify-darwin-x64",
    "accelerator-verify-linux-arm64",
    "accelerator-verify-linux-x64",
)
_ONE_FILE_OF_EACH_KIND = (
    "accelerator-linux-x64",
    "accelerator-linux-x64.minisig",
    "manifest.json",
    "accelerator-browser-linux-x64.tar.gz",
    "accelerator-visualiser-linux-x64.debug.tar.gz",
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

    def published_file(self, name: str) -> Path:
        [path] = (path for path in self.published if path.name == name)
        return path

    def stage(self, cut: str) -> None:
        for path in (
            *self.published,
            *(self.staging / name for name in _VERIFY_PROGRAMS),
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{path.name} of the {cut} cut")
        self.write_manifest(cut=cut, artifacts=dict.fromkeys(TREE_ARTEFACTS))

    def write_manifest(self, **document: object) -> None:
        self.manifest.write_text(json.dumps(document))

    def checksums_handed_over(self) -> list[Path]:
        return [
            Path(line.removeprefix("subject-checksums="))
            for line in self.step_output.read_text().splitlines()
        ]

    def runtime_archives(self) -> list[Path]:
        return [
            path
            for path in self.published
            if path.name.startswith(
                tuple(f"accelerator-{name}-" for name in TREE_ARTEFACTS)
            )
        ]


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Checkout:
    root = tmp_path / "checkout"
    in_real_checkout = StagedRelease.in_checkout

    def in_moved_checkout() -> StagedRelease:
        release = in_real_checkout()
        return StagedRelease(
            published=tuple(_moved(path, root) for path in release.published),
            verify_programs=frozenset(
                _moved(path, root) for path in release.verify_programs
            ),
            staging=_moved(release.staging, root),
            manifest=_moved(release.manifest, root),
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


def _refusal() -> str:
    with pytest.raises(UnexpectedReleaseFilesError) as refusal:
        _check()
    return str(refusal.value)


def _write_file(path: Path) -> None:
    path.write_text("unexpected")


def _link_to_nowhere(path: Path) -> None:
    path.symlink_to("nowhere")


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


@pytest.mark.parametrize(
    ("name", "create"),
    [
        ("accelerator-extra", _write_file),
        ("notes", _write_file),
        (".hidden", _write_file),
        ("folder", Path.mkdir),
        ("link", _link_to_nowhere),
    ],
)
def test_an_unexpected_entry_is_refused_by_name(
    checkout, name: str, create: Callable[[Path], None]
):
    create(checkout.staging / name)

    assert _refusal() == (
        "refusing to attest this release:\n"
        f"{checkout.staging / name}: the release does not publish it"
    )


@pytest.mark.parametrize("program", _VERIFY_PROGRAMS)
def test_a_link_with_the_name_of_a_verify_program_is_refused(checkout, program):
    entry = checkout.staging / program
    entry.unlink()
    entry.symlink_to(checkout.manifest)

    assert f"{entry}: the release does not publish it" in _refusal()


def test_absent_verify_programs_are_not_refused(checkout):
    for program in _VERIFY_PROGRAMS:
        (checkout.staging / program).unlink()

    _check()

    assert len(checkout.checksums_handed_over()) == 1


def test_a_refusal_hands_over_no_checksums(checkout):
    _write_file(checkout.staging / "accelerator-extra")

    _refusal()

    assert not checkout.step_output.exists()
    assert list(Path(os.environ["RUNNER_TEMP"]).iterdir()) == []


def test_the_checkout_holds_the_uploads_files_and_the_four_verify_programs():
    release = StagedRelease.in_checkout()

    assert release.published == tuple(github.published_files())
    assert release.staging == REPO_ROOT / _STAGING
    assert release.manifest == REPO_ROOT / _STAGING / "manifest.json"
    assert release.verify_programs == {
        REPO_ROOT / _STAGING / name for name in _VERIFY_PROGRAMS
    }


@pytest.mark.parametrize("name", _ONE_FILE_OF_EACH_KIND)
def test_a_missing_file_is_refused_by_name(checkout, name: str):
    path = checkout.published_file(name)
    path.unlink()

    assert _refusal() == (f"refusing to attest this release:\n{path}: missing")


@pytest.mark.parametrize("name", _ONE_FILE_OF_EACH_KIND)
def test_a_link_in_place_of_a_file_is_refused_by_name(checkout, name: str):
    path = checkout.published_file(name)
    original = path.rename(checkout.root / "original")
    path.symlink_to(original)

    assert _refusal() == (
        f"refusing to attest this release:\n{path}: not a regular file"
    )


@pytest.mark.parametrize("name", _ONE_FILE_OF_EACH_KIND)
def test_a_folder_in_place_of_a_file_is_refused_by_name(checkout, name: str):
    path = checkout.published_file(name)
    path.unlink()
    path.mkdir()

    assert _refusal() == (
        f"refusing to attest this release:\n{path}: not a regular file"
    )


def test_a_refusal_names_every_path_that_is_wrong(checkout):
    extras = [
        checkout.staging / name for name in ("accelerator-extra", "notes")
    ]
    for extra in extras:
        _write_file(extra)
    missing = checkout.published_file("accelerator-linux-x64")
    missing.unlink()

    refusal = _refusal()

    for path in (*extras, missing):
        assert f"\n{path}: " in refusal


def test_a_manifest_that_lists_no_runtime_archives_is_refused(checkout):
    checkout.write_manifest(binaries={})

    assert _refusal() == (
        "refusing to attest this release:\n"
        f"{checkout.manifest}: lists no driver runtime archives\n"
        f"{checkout.manifest}: lists no browser runtime archives"
    )


@pytest.mark.parametrize(
    ("listed", "omitted"), [("driver", "browser"), ("browser", "driver")]
)
def test_a_manifest_that_omits_one_runtime_is_refused_by_its_name(
    checkout, listed: str, omitted: str
):
    checkout.write_manifest(artifacts={listed: {}})

    assert _refusal() == (
        "refusing to attest this release:\n"
        f"{checkout.manifest}: lists no {omitted} runtime archives"
    )


def test_absent_runtime_archives_are_named_though_the_manifest_lists_none(
    checkout,
):
    checkout.write_manifest(binaries={})
    archives = checkout.runtime_archives()
    for archive in archives:
        archive.unlink()

    refusal = _refusal()

    assert len(archives) == 32
    for archive in archives:
        assert f"\n{archive}: missing" in refusal
