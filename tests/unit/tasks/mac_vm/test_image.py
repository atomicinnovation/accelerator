import hashlib
import json
import subprocess
import time
from datetime import UTC, datetime

import pytest

from tasks.mac_vm.fetching import FetchError
from tasks.mac_vm.image import BASE_VM, ImageError, Images
from tasks.mac_vm.image_record import ImageRecord, sum_of_vm
from tasks.mac_vm.layout import Layout
from tasks.mac_vm.network_rules import ALWAYS_CLOSED, blocks_in
from tasks.mac_vm.network_watch import Timing
from tasks.mac_vm.pins import Pin
from tasks.mac_vm.steps.facts import OLD_ROOT
from tasks.mac_vm.tart import Tart
from tests.unit.tasks.mac_vm.stand_ins import GIGABYTE, VPN_ROUTE

NOW = datetime(2027, 1, 20, 9, 30, tzinfo=UTC)
APPLE = b"apple's image"
MACOS = Pin(
    "macos",
    "26",
    "https://example.invalid/image",
    hashlib.sha256(APPLE).hexdigest(),
    "x",
)
OWN_RULES = {"192.168.7.20/32", "192.168.7.0/24", "8.8.4.4/32"}


@pytest.fixture
def images(layout, mac, stand_in):
    import io

    layout.commit.parent.mkdir()
    layout.commit.write_text("c" * 40 + "\n")
    stand_in.guest["-"] = {"says": '{"prepared": true}\n'}
    stand_in.guest["now"] = {}
    stand_in.save()
    stand_in.mark("shut-down")
    return Images(
        layout,
        Tart(layout, mac),
        mac,
        timing=Timing(0.05, 60, 60, 60, 30),
        now=lambda: NOW,
        macos=MACOS,
        opener=lambda url: io.BytesIO(APPLE),
    )


def _add_base(layout, stand_in):
    stand_in.add(BASE_VM, "the base")
    layout.base_record.write_text(
        ImageRecord(BASE_VM, "-", NOW, "c" * 40).to_json()
    )


def test_the_base_is_made_from_the_checked_image_with_the_walls_up(
    images, stand_in, layout
):
    images.make_the_base()

    created = next(c for c in stand_in.calls if c[0] == "create")
    assert created[1] == BASE_VM
    assert created[2].startswith(f"--from-ipsw={layout.volume}/downloads/")
    assert "--disk-format=raw" in created
    [start] = stand_in.starts()
    assert {*ALWAYS_CLOSED, *OWN_RULES} <= blocks_in(start)
    assert "--no-graphics" not in start


def test_a_changed_apple_image_makes_no_vm(images, stand_in):
    images.macos = Pin("macos", "26", "https://x", "0" * 64, "x")

    with pytest.raises(FetchError, match="wrong sum"):
        images.make_the_base()
    assert stand_in.vms == []


def test_a_base_that_was_begun_is_opened_again_and_not_replaced(
    images, stand_in
):
    images.make_the_base()
    images.make_the_base()

    assert [c[0] for c in stand_in.calls].count("create") == 1
    assert len(stand_in.starts()) == 2


def test_a_base_counts_only_when_its_agent_answers(images, stand_in, layout):
    images.make_the_base()
    (stand_in.state / "shut-down").unlink()

    images.accept_the_base()

    assert ImageRecord.read(layout.base_record).name == BASE_VM
    assert list((layout.volume / "downloads").iterdir()) == []
    assert "--no-graphics" in stand_in.starts()[-1]


def test_a_base_without_an_agent_is_not_accepted(images, stand_in, layout):
    images.timing = Timing(0.05, 60, 60, 60, 1)
    images.make_the_base()
    (stand_in.state / "shut-down").unlink()
    stand_in.guest["/usr/bin/true"] = {"exit": 1}
    stand_in.save()

    with pytest.raises(ImageError, match="guest agent"):
        images.accept_the_base()
    assert not layout.base_record.exists()


def _build(images, stand_in):
    (stand_in.state / "shut-down").unlink(missing_ok=True)
    return images.build()


def test_a_job_image_is_made_from_a_copy_of_the_base(images, stand_in, layout):
    _add_base(layout, stand_in)

    record = _build(images, stand_in)

    assert record.name == "image-20270120-0930"
    assert ["clone", BASE_VM, record.name] in stand_in.calls
    assert record.sum == sum_of_vm(layout.disk_of(record.name))
    assert record.commit == "c" * 40
    assert ImageRecord.read(layout.image_record) == record
    assert layout.image_record.stat().st_mode & 0o777 == 0o644


def test_the_image_is_built_behind_the_walls(images, stand_in, layout):
    _add_base(layout, stand_in)
    _build(images, stand_in)

    assert {*ALWAYS_CLOSED, *OWN_RULES} <= blocks_in(stand_in.starts()[-1])


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"routes": VPN_ROUTE}, "a VPN is up"),
        ({"free": 10}, "less than 50 GB"),
        ({"mains": False}, "battery"),
    ],
)
def test_no_image_is_built_at_a_poor_moment(
    images, stand_in, layout, mac, change, reason
):
    _add_base(layout, stand_in)
    for name, value in change.items():
        setattr(mac, name, value)

    with pytest.raises(ImageError, match=reason):
        _build(images, stand_in)
    assert stand_in.vms == [BASE_VM]


def test_a_failed_build_keeps_the_old_image(images, stand_in, layout):
    _add_base(layout, stand_in)
    layout.image_record.write_text("the old record")
    stand_in.guest["-"] = {"exit": 1}
    stand_in.save()

    with pytest.raises(ImageError, match="set-up of the image failed"):
        _build(images, stand_in)
    assert stand_in.vms == [BASE_VM]
    assert layout.image_record.read_text() == "the old record"


def test_there_is_no_image_without_a_base(images, stand_in):
    with pytest.raises(ImageError, match="no base"):
        _build(images, stand_in)


def test_pruning_keeps_the_base_and_the_image_in_use(images, stand_in, layout):
    _add_base(layout, stand_in)
    record = _build(images, stand_in)
    stand_in.add("image-20261201-0900")
    downloads = layout.volume / "downloads"
    downloads.mkdir(exist_ok=True)
    (downloads / "macos.ipsw").write_text("x")

    images.prune()

    assert stand_in.vms == [BASE_VM, record.name]
    assert not (downloads / "macos.ipsw").exists()


def test_deleting_all_leaves_nothing(images, stand_in, layout):
    _add_base(layout, stand_in)
    _build(images, stand_in)

    images.delete_all()

    assert stand_in.vms == []
    assert not layout.base_record.exists()
    assert not layout.image_record.exists()


def test_the_guest_gets_the_package_without_the_build_tooling(images):
    request = images.preparation()

    assert "job.py" in request["files"]
    assert "hook.sh" in request["files"]
    assert "network_rules.py" in request["package"]
    assert "commands.py" not in request["package"]
    assert request["resolvers"] == ["9.9.9.9", "1.1.1.1"]
    json.dumps(request)


def test_a_failed_update_of_apples_software_is_said(
    images, stand_in, layout, capsys
):
    _add_base(layout, stand_in)
    stand_in.guest["-"] = {"says": '{"updated": false}\n'}
    stand_in.save()

    _build(images, stand_in)

    assert "updates were not installed" in capsys.readouterr().out


def test_a_base_needs_room_for_the_download_and_the_machine(
    images, stand_in, mac
):
    mac.free = 99 * GIGABYTE

    with pytest.raises(ImageError, match="100 GB"):
        images.make_the_base()
    assert stand_in.vms == []


def test_a_base_that_was_begun_needs_no_room_for_the_download(
    images, stand_in, mac
):
    images.make_the_base()
    mac.free = 60 * GIGABYTE

    images.make_the_base()


def _never_shuts_down(images, stand_in, monkeypatch):
    monkeypatch.setattr("tasks.mac_vm.image._SHUT_DOWN_SECONDS", 0.3)
    stand_in.save(ignores_shutdown=True)
    (stand_in.state / "shut-down").unlink(missing_ok=True)


def test_an_image_that_does_not_shut_down_is_not_recorded(
    images, stand_in, layout, monkeypatch
):
    _add_base(layout, stand_in)
    _never_shuts_down(images, stand_in, monkeypatch)

    with pytest.raises(ImageError, match="did not shut down"):
        images.build()

    assert stand_in.vms == [BASE_VM]
    assert not layout.image_record.exists()


def test_a_base_that_does_not_shut_down_is_not_recorded(
    images, stand_in, layout, monkeypatch
):
    images.make_the_base()
    _never_shuts_down(images, stand_in, monkeypatch)

    with pytest.raises(ImageError, match="did not shut down"):
        images.accept_the_base()

    assert not layout.base_record.exists()


@pytest.mark.parametrize("part", ["config.json", "disk.img", "nvram.bin"])
def test_an_image_without_one_of_its_parts_has_no_sum(
    images, stand_in, layout, part
):
    _add_base(layout, stand_in)
    record = _build(images, stand_in)

    (layout.disk_of(record.name) / part).unlink()

    assert sum_of_vm(layout.disk_of(record.name)) is None


def test_an_image_without_one_of_its_parts_is_not_recorded(
    images, stand_in, layout
):
    stand_in.add(BASE_VM)
    (layout.disk_of(BASE_VM) / "nvram.bin").unlink()
    (stand_in.state / "shut-down").unlink()

    with pytest.raises(ImageError, match="part"):
        images.accept_the_base()

    assert not layout.base_record.exists()


@pytest.mark.parametrize("name", [BASE_VM, "image-20270101-0000"])
def test_a_machine_that_a_closed_terminal_left_is_ended_first(
    images, stand_in, layout, name
):
    _add_base(layout, stand_in)
    if name != BASE_VM:
        stand_in.add(name)
    (stand_in.state / "shut-down").unlink()
    left = subprocess.Popen(
        [layout.tart, "run", name],
        env={"TART_HOME": str(layout.tart_home)},
        start_new_session=True,
    )
    while not stand_in.is_running(name):
        time.sleep(0.01)

    record = images.build()

    assert left.wait(60) != 0
    assert stand_in.vms == sorted([BASE_VM, record.name])


def _with_an_old_program_put_aside(layout, stand_in):
    stand_in.add("image-20261201-0900", "the old image")
    old = ImageRecord(
        "image-20261201-0900",
        sum_of_vm(layout.disk_of("image-20261201-0900")),
        NOW,
        "a" * 40,
    )
    layout.old_image_record.parent.mkdir(parents=True)
    layout.old_image_record.write_text(old.to_json())
    return old


def test_an_upgrade_keeps_the_old_image_until_the_old_program_goes(
    images, stand_in, layout
):
    old = _with_an_old_program_put_aside(layout, stand_in)
    stand_in.add("image-20261202-0900", "a build that broke off")

    images.make_the_base()
    (stand_in.state / "shut-down").unlink()
    images.accept_the_base()
    new = images.build()
    images.prune()

    assert stand_in.vms == sorted([BASE_VM, old.name, new.name])
    assert sum_of_vm(layout.disk_of(old.name)) == old.sum
    layout.old_image_record.unlink()
    images.prune()
    assert stand_in.vms == [BASE_VM, new.name]


def test_a_deletion_of_all_images_leaves_no_note_in_the_old_program(
    images, stand_in, layout
):
    _with_an_old_program_put_aside(layout, stand_in)
    layout.old_base_record.write_text("the old base")

    images.delete_all()

    assert stand_in.vms == []
    assert not layout.old_image_record.exists()
    assert not layout.old_base_record.exists()


def test_the_old_record_is_where_an_upgrade_puts_it():
    assert str(Layout().old_image_record) == f"{OLD_ROOT}/run/image.json"
