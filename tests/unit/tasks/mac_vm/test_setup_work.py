import io
import json
from pathlib import Path

import pytest

from tasks.mac_vm import program, setup_work
from tasks.mac_vm.layout import Layout
from tasks.mac_vm.pins import pinned
from tasks.mac_vm.program_archive import ProgramSources
from tasks.mac_vm.setup_work import LiveWork
from tests.unit.tasks.mac_vm.test_walls import PretendSite

SOURCES = ProgramSources(
    "c" * 40, {"tasks/mac_vm/program.py": b"", "tasks/mac_vm/pins.toml": b""}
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
    from tasks.mac_vm.step_runner import StepStoppedError

    with pytest.raises(StepStoppedError, match="wrong sum"):
        work.fetch()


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
    assert sorted(path.name for path in Path(first).iterdir()) == [
        "program.tar.gz",
        "python.tar.gz",
        "softnet.tar.gz",
        "tart.tar.gz",
    ]
    work.forget_the_downloads()
    assert not Path(first).exists()
    assert not Path(second).exists()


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
