import io
import subprocess
import sys
import tarfile

import pytest

from tasks.mac_vm.program_archive import (
    LAUNCHERS,
    NotAWorkspaceError,
    ProgramSources,
    program_archive,
    sources_at,
)

SOURCES = ProgramSources(
    commit="a" * 40,
    files={
        "tasks/mac_vm/__init__.py": b"",
        "tasks/mac_vm/program.py": b"print('hello')\n",
        "tasks/mac_vm/commands.py": b"import invoke\n",
        "tasks/mac_vm/steps/make_base_image.py": b"",
        "tasks/ci_experiment/mac_vm_label.py": b"MAC_VM_LABEL_PREFIX = 'x'\n",
    },
)


def _members(archive: bytes) -> dict[str, tarfile.TarInfo]:
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as opened:
        return {member.name: member for member in opened.getmembers()}


def test_the_same_commit_gives_the_same_bytes():
    assert program_archive(SOURCES) == program_archive(SOURCES)


def test_the_archive_holds_the_package_the_launchers_and_the_commit():
    members = _members(program_archive(SOURCES))

    assert set(members) == {
        "program/COMMIT",
        "program/mac_vm/__init__.py",
        "program/mac_vm/program.py",
        "program/mac_vm/steps/make_base_image.py",
        "program/mac_vm_label.py",
        *LAUNCHERS,
    }


def test_the_part_that_needs_the_build_tooling_stays_out():
    assert "program/mac_vm/commands.py" not in _members(
        program_archive(SOURCES)
    )


def test_every_member_belongs_to_root_and_only_launchers_can_be_run():
    for name, member in _members(program_archive(SOURCES)).items():
        assert (member.uid, member.gid, member.mtime) == (0, 0, 0)
        assert member.mode == (0o755 if name in LAUNCHERS else 0o644)


def test_a_launcher_uses_only_the_python_that_root_owns():
    for text in LAUNCHERS.values():
        assert text.startswith("#!/opt/ci-vm/python/bin/python3 -I\n")
        compile(text, "launcher", "exec")


@pytest.fixture
def _repository(tmp_path):
    def jj(*arguments: str) -> str:
        return subprocess.run(
            [
                "jj",
                "--config=user.name=T",
                "--config=user.email=t@example.invalid",
                *arguments,
            ],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    jj("git", "init", ".")
    package = tmp_path / "tasks" / "mac_vm"
    package.mkdir(parents=True)
    (package / "program.py").write_text("reviewed")
    jj("commit", "-m", "the program")
    (tmp_path / "other").write_text("x")
    jj("commit", "-m", "something else")
    (package / "program.py").write_text("changed by somebody afterwards")
    return tmp_path


def test_the_sources_are_those_of_the_last_commit_of_the_program(_repository):
    sources = sources_at(None, _repository)

    assert sources.files == {"tasks/mac_vm/program.py": b"reviewed"}
    assert len(sources.commit) == 40


def test_a_plain_folder_gives_no_sources(tmp_path):
    with pytest.raises(NotAWorkspaceError, match="jj workspace"):
        sources_at(None, tmp_path)


def test_a_git_clone_inside_a_workspace_is_not_taken_for_it(_repository):
    clone = _repository / "workspaces" / "clone"
    (clone / ".git").mkdir(parents=True)

    with pytest.raises(NotAWorkspaceError, match="jj workspace"):
        sources_at(None, clone)


def test_a_mac_without_jj_gives_no_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(NotAWorkspaceError, match="jj"):
        sources_at(None, tmp_path)


def test_a_workspace_without_the_program_gives_no_sources(tmp_path):
    subprocess.run(
        ["jj", "git", "init", "."],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )

    with pytest.raises(NotAWorkspaceError, match="parent"):
        sources_at(None, tmp_path)


def test_a_launcher_starts_the_package_beside_it(tmp_path):
    with tarfile.open(
        fileobj=io.BytesIO(program_archive(SOURCES)), mode="r:gz"
    ) as opened:
        opened.extractall(tmp_path, filter="data")
    launcher = (tmp_path / "program/ci-vm").read_text()
    moved = launcher.replace("/opt/ci-vm/program", str(tmp_path / "program"))

    result = subprocess.run(
        [sys.executable, "-I", "-c", moved],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.stdout == "hello\n"
