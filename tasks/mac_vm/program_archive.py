import gzip
import io
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

PACKAGE = "tasks/mac_vm"
_NEEDS_THE_BUILD_TOOLING = f"{PACKAGE}/commands.py"
_LAUNCHER = """\
#!/opt/ci-vm/python/bin/python3 -I
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "/opt/ci-vm/program")

from mac_vm.{module} import main

sys.exit(main({arguments}))
"""
LAUNCHERS = {
    "program/ci-vm": _LAUNCHER.format(module="program", arguments=""),
    "make-base-image": _LAUNCHER.format(
        module="setup_steps", arguments='"make-base-image"'
    ),
    "make-job-image": _LAUNCHER.format(
        module="setup_steps", arguments='"make-job-image"'
    ),
}


@dataclass(frozen=True)
class ProgramSources:
    commit: str
    files: dict[str, bytes]


def _jj(repository: Path, *arguments: str) -> bytes:
    return subprocess.run(
        ["jj", "--ignore-working-copy", *arguments],
        cwd=repository,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout


def sources_at(commit: str | None, repository: Path) -> ProgramSources:
    revision = commit or f'latest(::@- & files("{PACKAGE}"))'
    identity = _jj(
        repository, "log", "-r", revision, "--no-graph", "-T", "commit_id"
    ).decode()
    names = _jj(repository, "file", "list", "-r", identity, PACKAGE).decode()
    return ProgramSources(
        commit=identity,
        files={
            name: _jj(repository, "file", "show", "-r", identity, name)
            for name in names.splitlines()
        },
    )


def _contents(sources: ProgramSources) -> dict[str, bytes]:
    package = {
        str("program/mac_vm" / PurePosixPath(name).relative_to(PACKAGE)): text
        for name, text in sources.files.items()
        if name != _NEEDS_THE_BUILD_TOOLING
    }
    launchers = {name: text.encode() for name, text in LAUNCHERS.items()}
    return {
        "program/COMMIT": f"{sources.commit}\n".encode(),
        **package,
        **launchers,
    }


def program_archive(sources: ProgramSources) -> bytes:
    packed = io.BytesIO()
    with (
        gzip.GzipFile(
            fileobj=packed, mode="wb", filename="", mtime=0
        ) as zipped,
        tarfile.open(
            fileobj=zipped, mode="w", format=tarfile.USTAR_FORMAT
        ) as archive,
    ):
        for name, content in sorted(_contents(sources).items()):
            member = tarfile.TarInfo(name)
            member.size = len(content)
            member.mode = 0o755 if name in LAUNCHERS else 0o644
            archive.addfile(member, io.BytesIO(content))
    return packed.getvalue()
