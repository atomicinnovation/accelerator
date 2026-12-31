import json
import os
from dataclasses import dataclass
from pathlib import Path

from invoke import Context, task

from tasks import github
from tasks.shared.hashing import compute_sha256
from tasks.shared.paths import (
    RELEASE_MANIFEST,
    RELEASE_STAGING,
    TREE_ARTEFACTS,
    cli_binary_path,
)
from tasks.shared.targets import TARGETS

SUBJECT_CHECKSUMS_OUTPUT = "subject-checksums"


class UnexpectedReleaseFilesError(Exception): ...


@dataclass(frozen=True, slots=True)
class StagedRelease:
    published: tuple[Path, ...]
    verify_programs: frozenset[Path]
    staging: Path
    manifest: Path

    @classmethod
    def in_checkout(cls) -> StagedRelease:
        return cls(
            published=tuple(github.published_files()),
            verify_programs=frozenset(
                cli_binary_path("accelerator-verify", platform)
                for _triple, platform in TARGETS
            ),
            staging=RELEASE_STAGING,
            manifest=RELEASE_MANIFEST,
        )

    def require_exactly_the_published_files(self) -> None:
        refusals = [
            *self._unexpected_entries(),
            *self._unusable_published_files(),
            *self._runtime_archives_the_manifest_omits(),
        ]
        if refusals:
            raise UnexpectedReleaseFilesError(
                "refusing to attest this release:\n" + "\n".join(refusals)
            )

    def checksums(self) -> str:
        return "".join(
            f"{compute_sha256(path)}  {path.name}\n" for path in self.published
        )

    def _unexpected_entries(self) -> list[str]:
        return [
            f"{entry}: the release does not publish it"
            for entry in sorted(self.staging.iterdir())
            if entry not in self.published
            and not (entry in self.verify_programs and _is_regular_file(entry))
        ]

    def _unusable_published_files(self) -> list[str]:
        return [
            f"{path}: not a regular file"
            if path.exists(follow_symlinks=False)
            else f"{path}: missing"
            for path in self.published
            if not _is_regular_file(path)
        ]

    def _runtime_archives_the_manifest_omits(self) -> list[str]:
        if not _is_regular_file(self.manifest):
            return []
        listed = json.loads(self.manifest.read_text()).get("artifacts", {})
        return [
            f"{self.manifest}: lists no {name} runtime archives"
            for name in TREE_ARTEFACTS
            if name not in listed
        ]


def _is_regular_file(path: Path) -> bool:
    return path.is_file(follow_symlinks=False)


@task
def check_published_files(context: Context) -> None:
    """Hand the release's published files to the attest step as checksums."""
    release = StagedRelease.in_checkout()
    release.require_exactly_the_published_files()
    checksums = Path(os.environ["RUNNER_TEMP"]) / "published-files.sha256"
    checksums.write_text(release.checksums())
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"{SUBJECT_CHECKSUMS_OUTPUT}={checksums}\n")
