import io
import json
import signal
from pathlib import Path

import pytest

from tasks.mac_vm import program, setup_work
from tasks.mac_vm.layout import Layout
from tasks.mac_vm.pins import pinned
from tasks.mac_vm.program_archive import (
    LABEL_MODULE,
    NotAWorkspaceError,
    ProgramSources,
)
from tasks.mac_vm.setup_work import REGISTRARS_FILES, LiveWork
from tasks.mac_vm.step_runner import (
    ClosedFromOutside,
    StepStoppedError,
    unwind_when_the_terminal_closes,
)
from tasks.mac_vm.walls import Row
from tests.unit.tasks.mac_vm.test_walls import PretendSite

SOURCES = ProgramSources(
    "c" * 40,
    {
        "tasks/mac_vm/program.py": b"",
        "tasks/mac_vm/pins.toml": b"",
        LABEL_MODULE: b"",
    },
)


@pytest.fixture
def work(tmp_path, layout):
    return LiveWork(
        layout,
        tmp_path / "settings",
        sources=lambda: SOURCES,
        opener=lambda url: io.BytesIO(b"an archive"),
    )


def test_a_download_with_a_wrong_sum_is_a_stopped_step(work):
    with pytest.raises(StepStoppedError, match="wrong sum"):
        work.fetch()


def test_a_folder_that_is_no_workspace_stops_before_the_download(
    layout, tmp_path
):
    def no_sources():
        raise NotAWorkspaceError("this is not a jj workspace")

    def no_download(url):
        raise AssertionError(url)

    settings = tmp_path / "settings"
    work = LiveWork(layout, settings, sources=no_sources, opener=no_download)

    with pytest.raises(StepStoppedError, match="jj workspace"):
        work.fetch()
    assert not settings.exists()


def test_the_downloads_are_in_one_new_folder_and_go_again(
    work, monkeypatch, tmp_path
):
    import hashlib
    from dataclasses import replace

    good = hashlib.sha256(b"an archive").hexdigest()
    monkeypatch.setattr(
        setup_work, "pinned", lambda name: replace(pinned(name), sha256=good)
    )

    first, second = work.fetch(), work.fetch()

    assert first != second
    assert work.commit_to_install() == SOURCES.commit
    assert sorted(path.name for path in Path(first).iterdir()) == [
        "program.tar.gz",
        "python.tar.gz",
        "softnet.tar.gz",
        "tart.tar.gz",
    ]
    work.forget_the_downloads()
    assert not Path(first).exists()
    assert not Path(second).exists()


def test_the_removal_deletes_what_the_registrar_noted(work, tmp_path):
    settings = work._settings
    settings.mkdir(parents=True, exist_ok=True)
    other = settings / "walls.txt"
    for file in (*map(settings.joinpath, REGISTRARS_FILES), other):
        file.touch()

    work.forget_the_registrar()
    work.forget_the_registrar()

    assert list(settings.iterdir()) == [other]


def test_the_installed_version_is_its_commit_and_its_image(work, layout):
    assert work.version() is None

    layout.commit.parent.mkdir(parents=True)
    layout.commit.write_text("c" * 40 + "\n")
    layout.image_record.parent.mkdir()
    layout.image_record.write_text(
        json.dumps(
            {
                "name": "image-1",
                "sum": "5" * 64,
                "made": "2027-01-01T00:00:00+00:00",
                "commit": "c" * 40,
            }
        )
    )

    assert work.version() == {"commit": "c" * 40, "image": "5" * 64}


def test_the_address_of_the_bootstrap_names_the_installed_commit(work, layout):
    address, expected = work.bootstrap()
    assert "<the installed commit>" in address
    layout.commit.parent.mkdir(parents=True)
    layout.commit.write_text("c" * 40)

    address, expected = work.bootstrap()

    assert address == (
        "https://raw.githubusercontent.com/atomicinnovation/accelerator/"
        + "c" * 40
        + "/tasks/mac_vm/guest/bootstrap.py"
    )
    assert len(expected) == 64


def test_the_report_of_the_walls_is_kept_without_addresses(
    work, monkeypatch, tmp_path
):
    monkeypatch.setattr(work, "_site", lambda *given: PretendSite())

    holds, report = work.try_the_walls(None, "192.168.7.30", ())

    kept = (tmp_path / "settings/walls.txt").read_text()
    assert holds
    assert kept == report + "\n"
    assert "192.168.7" not in kept


def test_the_report_after_the_restart_keeps_the_one_before(
    work, monkeypatch, tmp_path
):
    monkeypatch.setattr(work, "_site", lambda *given: PretendSite())
    monkeypatch.setattr(work, "_plain_site", PretendSite)
    row = Row("nothing after the restart", "-", excuse="not tried")
    monkeypatch.setattr(
        setup_work, "rows_after_a_restart", lambda site, held: [row]
    )
    work.try_the_walls(None, "192.168.7.30", ())
    kept = tmp_path / "settings/walls.txt"
    before = kept.read_text()

    _, report = work.try_after_the_restart("test-1")

    assert kept.read_text() == before
    after = tmp_path / "settings/walls-after-restart.txt"
    assert after.read_text() == report + "\n"


@pytest.mark.parametrize(
    "arguments",
    [[], ["image"], ["image", "delete"], ["keeper", "start"], ["shell"]],
)
def test_the_program_refuses_an_unknown_request(arguments, capsys):
    assert program.main(arguments) == 2
    assert "ci-vm image" in capsys.readouterr().err


def test_the_program_refuses_a_mac_without_the_volume(capsys, tmp_path):
    missing = Layout(tmp_path / "opt", tmp_path / "volume")

    assert program.main(["image", "build"], missing) == 1
    assert "own volume" in capsys.readouterr().err


def test_a_signal_from_a_closed_terminal_unwinds_the_program():
    before = [signal.getsignal(s) for s in (signal.SIGHUP, signal.SIGTERM)]
    try:
        unwind_when_the_terminal_closes()
        for name in (signal.SIGHUP, signal.SIGTERM):
            with pytest.raises(ClosedFromOutside):
                signal.raise_signal(name)
    finally:
        for name, handler in zip(
            (signal.SIGHUP, signal.SIGTERM), before, strict=True
        ):
            signal.signal(name, handler)


class Service:
    def __init__(self, *, ends):
        self.ends = ends

    def install(self):
        return True

    def remove(self):
        return self.ends


def test_the_removal_of_a_keeper_whose_vm_runs_on_is_told(
    work, layout, monkeypatch
):
    layout.socket.parent.mkdir(parents=True)
    layout.socket.touch()
    monkeypatch.setattr(
        setup_work, "keeper_service", lambda: Service(ends=False)
    )

    with pytest.raises(StepStoppedError, match="still runs"):
        work.remove_the_keeper()
    assert layout.socket.exists()


def test_a_socket_file_alone_is_no_started_keeper(work, layout, monkeypatch):
    layout.socket.parent.mkdir(parents=True)
    layout.socket.touch()
    monkeypatch.setattr(setup_work, "_KEEPER_SECONDS", 0.1)
    monkeypatch.setattr(
        setup_work, "keeper_service", lambda: Service(ends=True)
    )

    assert not work.keeper_answers()
    with pytest.raises(StepStoppedError, match="did not start"):
        work.install_the_keeper()


@pytest.mark.parametrize("ends", [True, False])
def test_the_program_tells_when_a_keeper_is_not_removed(monkeypatch, ends):
    monkeypatch.setattr(program, "keeper_service", lambda: Service(ends=ends))

    assert program.main(["keeper", "remove"]) == (0 if ends else 1)
