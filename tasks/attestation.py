import os
from dataclasses import dataclass
from pathlib import Path

from invoke import Context, task

from tasks import github
from tasks.shared.hashing import compute_sha256

SUBJECT_CHECKSUMS_OUTPUT = "subject-checksums"


@dataclass(frozen=True, slots=True)
class StagedRelease:
    published: tuple[Path, ...]

    @classmethod
    def in_checkout(cls) -> StagedRelease:
        return cls(published=tuple(github.published_files()))

    def checksums(self) -> str:
        return "".join(
            f"{compute_sha256(path)}  {path.name}\n" for path in self.published
        )


@task
def check_published_files(context: Context) -> None:
    """Hand the release's published files to the attest step as checksums."""
    release = StagedRelease.in_checkout()
    checksums = Path(os.environ["RUNNER_TEMP"]) / "published-files.sha256"
    checksums.write_text(release.checksums())
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"{SUBJECT_CHECKSUMS_OUTPUT}={checksums}\n")
