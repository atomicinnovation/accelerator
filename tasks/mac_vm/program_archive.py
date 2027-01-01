import gzip
import io
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

PACKAGE = "tasks/mac_vm"
LABEL_MODULE = "tasks/ci_experiment/mac_vm_label.py"
_NEEDS_THE_BUILD_TOOLING = f"{PACKAGE}/commands.py"
_LAUNCHER = """\
#!/opt/ci-vm/python/bin/python3 -I
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "/opt/ci-vm/program")

from mac_vm.{module} import main
{more}
sys.exit(main({arguments}))
"""


def _launcher(module: str, arguments: str = "", more: str = "") -> str:
    return _LAUNCHER.format(module=module, arguments=arguments, more=more)


LAUNCHERS = {
    "program/ci-vm": _launcher("program"),
    "program/registrar": _launcher(
        "serving",
        "MAC_VM_LABEL_PREFIX",
        "from mac_vm_label import MAC_VM_LABEL_PREFIX\n",
    ),
    "make-base-image": _launcher("setup_steps", '"make-base-image"'),
    "make-job-image": _launcher("setup_steps", '"make-job-image"'),
}


class NotAWorkspaceError(Exception):
    pass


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
        stderr=subprocess.PIPE if arguments == ("root",) else None,
    ).stdout


def _require_a_workspace(folder: Path) -> None:
    try:
        root = _jj(folder, "root").decode().strip()
    except OSError, subprocess.CalledProcessError:
        root = ""
    if not root or Path(root).resolve() != folder.resolve():
        raise NotAWorkspaceError(
            f"{folder} is not a jj workspace, and jj packs our program from "
            "its commit. A plain git clone does not do. Run this in a jj "
            "workspace with the merged main as its parent"
        )


def sources_at(commit: str | None, repository: Path) -> ProgramSources:
    _require_a_workspace(repository)
    revision = commit or f'latest(::@- & files("{PACKAGE}"))'
    identity = _jj(
        repository, "log", "-r", revision, "--no-graph", "-T", "commit_id"
    ).decode()
    if not identity:
        raise NotAWorkspaceError(
            "no parent of this workspace holds the program. Make the merged "
            "main its parent"
        )
    names = _jj(
        repository, "file", "list", "-r", identity, PACKAGE, LABEL_MODULE
    ).decode()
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
        if name not in {_NEEDS_THE_BUILD_TOOLING, LABEL_MODULE}
    }
    launchers = {name: text.encode() for name, text in LAUNCHERS.items()}
    return {
        "program/COMMIT": f"{sources.commit}\n".encode(),
        "program/mac_vm_label.py": sources.files[LABEL_MODULE],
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
