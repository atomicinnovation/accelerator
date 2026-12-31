import os
import re
import shlex
from pathlib import Path

import pytest

from tasks.mac_vm.setup_steps import COMING, STEPS, main, overview, step_named
from tasks.mac_vm.step_runner import (
    ClosedFromOutside,
    Desk,
    Mode,
    Notes,
    StepStoppedError,
    run_step,
)
from tests.unit.tasks.mac_vm.pretend_mac import SUDO, PretendMac, secrets_in

MAINTAINER, VM = "tester", "ci-vm"
CUT_OFF = "the restart of the Mac"
IN_ORDER = ["u2", "u3", "u4", "u5", "u6", "u7", "u8"]
OTHERS = ["upgrade", "escape", "remove"]
WITH_A_PASSWORD = ["u3", "u4", "u7", *OTHERS]
SUMS = {
    "tart": "5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411",
    "softnet": (
        "8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82"
    ),
    "python": (
        "1484d8e95022ead98930a7adb668a33f318c23e99ac148b416d8b9c31f37fcd9"
    ),
    "program": "f" * 64,
}


class PretendConsole:
    """Says yes to everything, or what a test tells it to say."""

    def __init__(self):
        self.lines: list[str] = []
        self.asked: list[str] = []
        self.answers: dict[str, object] = {}
        self.is_a_person = True

    def say(self, text=""):
        self.lines.append(text)

    def _answer(self, question, default):
        self.asked.append(question)
        for part, answer in self.answers.items():
            if part in question:
                return answer() if callable(answer) else answer
        return default

    def confirm(self, question):
        return self._answer(question, default=True)

    def wait(self, text):
        self._answer(text, default=None)

    def choose(self, question, options):
        return self._answer(question, default=options[0])

    @property
    def text(self):
        return "\n".join(self.lines)


class PretendWork:
    def __init__(self, mac):
        self.mac = mac
        self.sums = dict(SUMS)
        self.holds = True
        self.keeper = False
        self.has_a_finished_base = False
        self.done: list[str] = []
        self.refuses_a_vm = False
        self.held: str | None = None

    def fetch(self):
        self.done.append("fetch")
        folder = "/Users/tester/.config/accelerator-mac-vm/build-1"
        self.mac.add(folder)
        for name, content in self.sums.items():
            self.mac.add(f"{folder}/{name}.tar.gz", content)
        return folder

    def forget_the_downloads(self):
        for path in list(self.mac.files):
            if "/build-1" in path:
                del self.mac.files[path]

    def accept_an_existing_base(self):
        if not self.has_a_finished_base:
            return False
        self.mac.add("/opt/ci-vm/run/base.json", "{}", "ci-vm:ci-vm")
        return True

    def make_the_base(self):
        self.has_a_finished_base = True
        self.done.append("base")
        self.mac.add("/opt/ci-vm/run/base.json", "{}", "ci-vm:ci-vm")

    def delete_the_images(self):
        self.has_a_finished_base = False
        for name in ("base", "image"):
            self.mac.files.pop(f"/opt/ci-vm/run/{name}.json", None)

    def build_the_image(self):
        self.done.append("image")
        self.mac.add("/opt/ci-vm/run/image.json", "{}", "ci-vm:ci-vm")

    def install_the_keeper(self):
        self.keeper = True
        self.mac.add("/opt/ci-vm/run/keeper.sock", "", "ci-vm:ci-vm")

    def remove_the_keeper(self):
        self.keeper = False
        self.mac.files.pop("/opt/ci-vm/run/keeper.sock", None)

    def keeper_is_installed(self):
        return self.keeper

    def keeper_answers(self):
        return self.keeper

    def version(self):
        if not self.mac.exists("/opt/ci-vm/run/image.json"):
            return None
        return {"commit": "c" * 40, "image": "i" * 64}

    def bootstrap(self):
        return ("https://example.invalid/bootstrap.py", "b" * 64)

    def try_the_walls(self, console, device, commands):
        self.done.append("walls")
        assert len(self.mac.aliases) == 11
        return self.holds, "the report"

    def hold_a_vm_until_the_restart(self, note):
        if self.refuses_a_vm:
            raise StepStoppedError("no test VM: the Mac is on battery")
        self.done.append("held")
        note("test-1")
        raise ClosedFromOutside

    def try_after_the_restart(self, held):
        self.done.append("after the restart")
        self.held = held
        return self.holds, "the second report"


class Rehearsal:
    def __init__(self, tmp_path):
        self.mac = PretendMac()
        self.console = PretendConsole()
        self.work = PretendWork(self.mac)
        self.notes = Notes(tmp_path / "steps.json")

    @property
    def desk(self):
        return Desk(self.mac, self.console, self.notes, self.work)

    def run(self, key, mode=Mode.RUN):
        self.mac.account = step_named(key).account
        if self.mac.account == "the maintainer's account":
            self.mac.account = MAINTAINER
        self.console.lines.clear()
        self.console.asked.clear()
        try:
            return run_step(step_named(key), self.desk, mode)
        except ClosedFromOutside:
            return CUT_OFF

    def finish(self, *keys):
        for key in keys:
            ended = CUT_OFF if key == "u7" else 0
            assert self.run(key) == ended, self.console.text
            if key == "u7":
                self.mac.boot += "1"
                assert self.run(key) == 0, self.console.text


@pytest.fixture
def rehearsal(tmp_path):
    return Rehearsal(tmp_path)


def _before(key):
    return {
        "upgrade": IN_ORDER[:6],
        "escape": IN_ORDER[:5],
        "remove": IN_ORDER[:5],
    }.get(key, IN_ORDER[: IN_ORDER.index(key)] if key in IN_ORDER else [])


def test_the_steps_are_in_the_order_of_the_plan():
    assert [step.key for step in STEPS] == [*IN_ORDER, *OTHERS]
    assert [key for key, _, _ in COMING] == ["u9", "u10", "u11", "u12"]


def test_all_steps_can_be_done_in_order(rehearsal):
    rehearsal.finish(*IN_ORDER)

    text = overview(rehearsal.desk)
    assert text.count("done") >= len(IN_ORDER)


@pytest.mark.parametrize("key", [*IN_ORDER, *OTHERS])
def test_a_step_first_says_what_it_does(rehearsal, key):
    rehearsal.finish(*_before(key))
    rehearsal.console.answers["Shall this start"] = False
    rehearsal.run(key)

    for part in ("It changes", "It takes", "password", "To undo"):
        assert part in rehearsal.console.text, part


@pytest.mark.parametrize("key", [*IN_ORDER, *OTHERS])
def test_no_changes_nothing(rehearsal, key):
    rehearsal.finish(*_before(key))
    before, changes = rehearsal.mac.state(), len(rehearsal.mac.changes)
    rehearsal.console.answers["Shall this start"] = False

    assert rehearsal.run(key) == 1

    assert rehearsal.mac.state() == before
    assert len(rehearsal.mac.changes) == changes
    assert "Nothing was changed" in rehearsal.console.text


@pytest.mark.parametrize("key", [*IN_ORDER, *OTHERS])
@pytest.mark.parametrize("mode", [Mode.PRINT, Mode.CHECK, Mode.PRINT_UNDO])
def test_printing_and_checking_change_nothing_and_ask_nothing(
    rehearsal, key, mode
):
    rehearsal.finish(*_before(key))
    before, commands = rehearsal.mac.state(), len(rehearsal.mac.commands)

    rehearsal.run(key, mode)

    assert rehearsal.mac.state() == before
    assert rehearsal.console.asked == []
    assert not [w for w in rehearsal.mac.commands[commands:] if w[0] == SUDO]


@pytest.mark.parametrize("key", WITH_A_PASSWORD)
def test_printing_shows_every_command_that_the_run_starts(rehearsal, key):
    rehearsal.finish(*_before(key))
    rehearsal.run(key, Mode.PRINT)
    printed = [
        re.sub(
            r"<[^>]*>",
            ".+",
            re.escape(line.partition("$ ")[2].rpartition(" | ")[2]),
        )
        for line in rehearsal.console.lines
        if "$ " in line
    ]
    commands = len(rehearsal.mac.commands)

    rehearsal.run(key)

    for words in rehearsal.mac.commands[commands:]:
        if words[0] == SUDO and words[1] != "-k":
            text = shlex.join(words)
            assert any(re.fullmatch(shown, text) for shown in printed), text


@pytest.mark.parametrize("key", ["u2", "u3", "u4", "u5", "u6", "u8"])
def test_a_second_run_changes_nothing(rehearsal, key):
    rehearsal.finish(*_before(key), key)
    before, changes = rehearsal.mac.state(), len(rehearsal.mac.changes)

    assert rehearsal.run(key) == 0

    assert rehearsal.mac.state() == before
    assert len(rehearsal.mac.changes) == changes
    assert "done already" in rehearsal.console.text


@pytest.mark.parametrize("key", ["u2", "u3", "u4", "u5", "u6", "u7", "u8"])
def test_the_undo_takes_back_what_the_step_did_and_works_twice(rehearsal, key):
    rehearsal.finish(*_before(key))
    if key == "u6":
        rehearsal.work.build_the_image()
    before = rehearsal.mac.state()
    rehearsal.finish(key)

    assert rehearsal.run(key, Mode.UNDO) == 0, rehearsal.console.text
    assert rehearsal.mac.state() == before
    assert rehearsal.run(key, Mode.UNDO) == 0, rehearsal.console.text
    assert rehearsal.mac.state() == before


def test_all_undos_in_reverse_leave_nothing(rehearsal):
    clean = rehearsal.mac.state()
    rehearsal.finish(*IN_ORDER)

    for key in reversed(IN_ORDER):
        assert rehearsal.run(key, Mode.UNDO) == 0, rehearsal.console.text

    assert rehearsal.mac.state() == clean


def _sudo_commands_of(tmp_path_factory, key):
    rehearsal = Rehearsal(tmp_path_factory.mktemp("plain"))
    rehearsal.finish(*_before(key))
    begun = len(rehearsal.mac.commands)
    rehearsal.run(key)
    return [
        " ".join(words[1:])
        for words in rehearsal.mac.commands[begun:]
        if words[0] == SUDO and words[1] != "-k"
    ]


@pytest.mark.parametrize("key", ["u3", "u4", "u7", "upgrade"])
def test_an_error_stops_the_step_at_once(rehearsal, key, tmp_path_factory):
    for command in dict.fromkeys(_sudo_commands_of(tmp_path_factory, key)):
        one = Rehearsal(tmp_path_factory.mktemp("failing"))
        one.finish(*_before(key))
        one.mac.failing = command

        assert one.run(key) == 1, command

        failed = next(
            i
            for i, words in enumerate(one.mac.commands)
            if words[0] == SUDO and command in " ".join(words)
        )
        later = [
            w
            for w in one.mac.commands[failed + 1 :]
            if w[0] == SUDO
            and w[1] != "-k"
            and "-alias" not in w
            and w[-1] != "/opt/ci-vm-install"
        ]
        assert later == [], command
        assert "It failed" in one.console.text


def test_a_step_can_go_on_after_an_error(rehearsal):
    rehearsal.finish("u2")
    rehearsal.mac.failing = "enableOwnership"
    assert rehearsal.run("u3") == 1
    rehearsal.mac.failing = None

    assert rehearsal.run("u3") == 0
    assert rehearsal.run("u3", Mode.CHECK) == 0


@pytest.mark.parametrize("key", IN_ORDER[1:])
def test_a_step_waits_for_the_one_before(rehearsal, key):
    assert rehearsal.run(key) == 1

    assert "is not complete" in rehearsal.console.text
    assert rehearsal.mac.changes == []


@pytest.mark.parametrize("key", [*IN_ORDER, *OTHERS])
def test_the_wrong_account_is_told_where_to_go(rehearsal, key):
    rehearsal.mac.account = VM if step_named(key).account != VM else MAINTAINER

    assert run_step(step_named(key), rehearsal.desk, Mode.RUN) == 1

    assert step_named(key).command in rehearsal.console.text
    assert rehearsal.mac.changes == []


@pytest.mark.parametrize("key", [*IN_ORDER, *OTHERS])
def test_only_a_person_at_a_terminal_can_start_a_step(rehearsal, key):
    rehearsal.finish(*_before(key))
    rehearsal.console.is_a_person = False
    before = rehearsal.mac.state()

    assert rehearsal.run(key) == 1
    assert rehearsal.run(key, Mode.UNDO) == 1

    assert rehearsal.mac.state() == before


def test_sudo_starts_single_commands_and_never_a_shell(rehearsal):
    rehearsal.finish(*IN_ORDER)
    for key in ("upgrade", "remove"):
        rehearsal.run(key)
    single = re.compile(r"/(usr/)?s?bin/[a-z]+|/usr/sbin/[A-Za-z]+")

    started = [
        w for w in rehearsal.mac.commands if w[0] == SUDO and w[1] != "-k"
    ]

    assert started
    for words in started:
        tool = words[5] if words[1] == "-u" else words[1]
        assert single.fullmatch(tool), words
        assert tool.rsplit("/", 1)[-1] not in {
            "sh",
            "bash",
            "zsh",
            "python3",
            "env",
        }


def test_the_right_to_use_sudo_ends_with_the_step(rehearsal):
    rehearsal.finish("u2", "u3")

    used = [words for words in rehearsal.mac.commands if words[0] == SUDO]
    assert used[-1] == (SUDO, "-k")


def test_no_step_shows_or_keeps_a_password(rehearsal):
    rehearsal.finish(*IN_ORDER)

    assert secrets_in(rehearsal.mac.commands) == []
    assert "password" not in rehearsal.notes.path.read_text()


def test_an_account_in_staff_stops_the_third_step(rehearsal):
    rehearsal.finish("u2")
    rehearsal.mac.new_users_join = {"staff"}

    assert rehearsal.run("u3") == 1

    assert "staff" in rehearsal.console.text
    assert "--undo" in rehearsal.console.text


def test_a_volume_that_somebody_else_made_is_not_touched(rehearsal):
    rehearsal.finish("u2")
    rehearsal.mac.make_volume()

    assert rehearsal.run("u3") == 1

    assert rehearsal.mac.files["/Volumes/ci-vm"].owner == "other:staff"


def test_a_wrong_sum_installs_nothing(rehearsal):
    rehearsal.finish("u2", "u3")
    rehearsal.work.sums["softnet"] = "0" * 64

    assert rehearsal.run("u4") == 1

    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert "softnet" in rehearsal.console.text


def test_sums_that_the_person_does_not_find_again_install_nothing(rehearsal):
    rehearsal.finish("u2", "u3")
    rehearsal.console.answers["the same four sums"] = False

    assert rehearsal.run("u4") == 1

    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert not rehearsal.mac.exists("/opt/ci-vm-install")


def test_the_downloads_do_not_stay_after_the_installation(rehearsal):
    rehearsal.finish("u2", "u3", "u4")

    assert not [path for path in rehearsal.mac.files if "build-1" in path]


def test_the_sums_are_read_in_the_folder_of_root(rehearsal):
    rehearsal.finish("u2", "u3", "u4")

    [read] = [w for w in rehearsal.mac.commands if "/usr/bin/shasum" in w]
    assert read[0] == SUDO
    assert all(p.startswith("/opt/ci-vm-install/") for p in read[4:])


def test_softnet_ends_with_roots_right_for_the_vm_account_alone(rehearsal):
    rehearsal.finish("u2", "u3", "u4")

    softnet = rehearsal.mac.files["/opt/ci-vm/bin/softnet"]
    assert (softnet.owner, softnet.mode) == ("root:ci-vm", 0o4750)
    assert rehearsal.mac.files["/opt/ci-vm/maintainer"].content == "501\n"


def test_walls_that_do_not_hold_stop_the_seventh_step(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.holds = False

    assert rehearsal.run("u7") == 1

    assert rehearsal.mac.aliases == set()
    assert "held" not in rehearsal.work.done
    assert rehearsal.run("u7", Mode.CHECK) == 1


def test_the_walls_count_only_for_the_version_that_was_tried(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.work.version = lambda: {"commit": "d" * 40, "image": "i" * 64}

    assert rehearsal.run("u7", Mode.CHECK) == 1


def test_the_walls_are_complete_only_after_a_restart(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    assert rehearsal.run("u7") == CUT_OFF
    assert rehearsal.work.done.count("held") == 1
    assert rehearsal.run("u7", Mode.CHECK) == 1
    assert rehearsal.run("u7") == CUT_OFF
    assert rehearsal.work.done.count("held") == 2
    assert rehearsal.work.done.count("walls") == 1
    rehearsal.mac.boot = "2"
    assert rehearsal.run("u7") == 0
    assert rehearsal.run("u7", Mode.CHECK) == 0


def test_a_temporary_address_that_is_in_use_stops_the_walls(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.aliases.add("10.213.77.1")

    assert rehearsal.run("u7") == 1

    assert rehearsal.mac.aliases == {"10.213.77.1"}


def test_a_no_after_the_walls_is_kept_and_names_the_removal(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["Do the walls hold"] = "no"

    assert rehearsal.run("u8") == 0

    assert "mise run mac-vm:remove" in rehearsal.console.text
    assert rehearsal.notes.read("u8")["answer"] == "no"


def test_an_upgrade_keeps_the_old_program_until_the_walls_hold(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["/opt/ci-vm/u6 --undo"] = (
        rehearsal.work.remove_the_keeper
    )

    assert rehearsal.run("upgrade") == 0
    assert rehearsal.mac.exists("/opt/ci-vm-old")
    assert "mise run mac-vm:u4" in rehearsal.console.text
    assert rehearsal.run("upgrade") == 1
    assert rehearsal.mac.exists("/opt/ci-vm-old")

    rehearsal.work.version = lambda: {"commit": "d" * 40, "image": "j" * 64}
    rehearsal.finish("u4", "u5", "u6", "u7")
    assert rehearsal.run("upgrade") == 0
    assert not rehearsal.mac.exists("/opt/ci-vm-old")


def test_a_finished_base_is_used_again_without_clicks(rehearsal):
    rehearsal.finish("u2", "u3", "u4", "u5")
    del rehearsal.mac.files["/opt/ci-vm/run/base.json"]

    rehearsal.finish("u5")

    assert rehearsal.work.done.count("base") == 1
    assert not [q for q in rehearsal.console.asked if "window" in q]


def test_an_upgrade_can_be_taken_back(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["/opt/ci-vm/u6 --undo"] = (
        rehearsal.work.remove_the_keeper
    )
    before = rehearsal.mac.state()
    rehearsal.run("upgrade")
    rehearsal.finish("u4")

    assert rehearsal.run("upgrade", Mode.UNDO) == 0, rehearsal.console.text

    assert not rehearsal.mac.exists("/opt/ci-vm-old")
    assert rehearsal.mac.exists("/opt/ci-vm/run/image.json")
    assert before != rehearsal.mac.state()


def test_the_printed_undo_of_the_walls_names_each_address(rehearsal):
    rehearsal.run("u7", Mode.PRINT_UNDO)

    assert rehearsal.console.text.count("lo0 -alias") == 11


def test_a_failing_backup_tool_does_not_hold_up_the_escape(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.online = False
    rehearsal.mac.failing = "tmutil removeexclusion"

    assert rehearsal.run("escape") == 0, rehearsal.console.text


def test_after_an_escape_an_unknown_volume_is_not_taken_for_ours(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.online = False
    rehearsal.run("escape")
    rehearsal.mac.make_volume()

    assert rehearsal.run("u3") == 1
    assert rehearsal.mac.files["/Volumes/ci-vm"].owner == "other:staff"


def _everything(rehearsal):
    return [
        path
        for path in rehearsal.mac.files
        if "ci-vm" in path and not path.startswith("/var/root/")
    ]


def test_the_escape_removes_the_account_and_keeps_only_the_log(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.add("/Volumes/ci-vm/log", "evidence", "ci-vm:ci-vm")
    rehearsal.mac.processes = {"ci-vm"}
    rehearsal.mac.online = False

    assert rehearsal.run("escape") == 0, rehearsal.console.text

    assert _everything(rehearsal) == []
    assert "ci-vm" not in rehearsal.mac.users | rehearsal.mac.groups
    assert rehearsal.mac.files["/var/root/ci-vm-log"].content == "evidence"


def test_the_escape_starts_only_without_a_network(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    assert rehearsal.run("escape") == 1

    assert "ci-vm" in rehearsal.mac.users
    assert "network" in rehearsal.console.text


def test_a_way_out_without_a_router_is_a_network_too(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.way_out = "interface: utun9\n"

    assert rehearsal.run("escape") == 1
    assert "ci-vm" in rehearsal.mac.users


def test_the_escape_works_without_the_help_of_the_vm_account(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.online = False
    rehearsal.work.keeper_answers = None

    assert rehearsal.run("escape") == 0, rehearsal.console.text


def test_the_removal_leaves_nothing_and_works_twice(rehearsal):
    clean = rehearsal.mac.state()
    rehearsal.finish(*IN_ORDER)
    rehearsal.mac.variables = {"ACCELERATOR_MAC_VM_UNTIL"}
    rehearsal.mac.settings = {
        "bootpd": {
            "DHCPLeaseTimeSecs": 600,
            "dhcp_ignore_client_identifier": True,
        }
    }
    rehearsal.console.answers["/opt/ci-vm/u6 --undo"] = (
        rehearsal.work.remove_the_keeper
    )

    assert rehearsal.run("remove") == 0, rehearsal.console.text
    assert rehearsal.mac.state() == clean
    assert not rehearsal.notes.path.exists()
    assert rehearsal.run("remove", Mode.CHECK) == 0
    assert rehearsal.run("remove") == 0


def test_the_removal_leaves_a_network_setting_that_is_not_softnets(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.settings = {"bootpd": {"DHCPLeaseTimeSecs": 86400}}
    rehearsal.console.answers["/opt/ci-vm/u6 --undo"] = (
        rehearsal.work.remove_the_keeper
    )

    rehearsal.run("remove")

    assert rehearsal.mac.settings == {"bootpd": {"DHCPLeaseTimeSecs": 86400}}


def test_the_overview_names_the_next_step(rehearsal):
    assert "Next: mise run mac-vm:u2" in overview(rehearsal.desk)

    rehearsal.finish("u2", "u3", "u4")

    text = overview(rehearsal.desk)
    assert "Next: /opt/ci-vm/u5" in text
    assert "in the account ci-vm" in text
    for key in (*IN_ORDER, "u9", "u12"):
        assert key.upper() in text


def test_an_unknown_word_is_refused(capsys):
    assert main("u3", ["--yes"]) == 2
    assert "--check" in capsys.readouterr().err


def _foreign_volume(mac):
    mac.make_volume()


def _foreign_volume_that_is_not_mounted(mac):
    mac.make_volume(mounted=False)


def _foreign_volume_in_other_letters(mac):
    mac.make_volume("CI-VM")


def _foreign_account(mac):
    mac.make_account()


def _foreign_group(mac):
    mac.groups["ci-vm"] = 777
    mac.identities["/Groups/ci-vm"] = "ID-of-a-foreign-group"


FOREIGN = [
    _foreign_volume,
    _foreign_volume_that_is_not_mounted,
    _foreign_volume_in_other_letters,
    _foreign_account,
    _foreign_group,
]


@pytest.mark.parametrize("make", FOREIGN)
@pytest.mark.parametrize(
    ("key", "mode"),
    [("u3", Mode.RUN), ("u3", Mode.UNDO), ("remove", Mode.RUN)],
)
def test_what_somebody_else_made_is_neither_changed_nor_deleted(
    rehearsal, make, key, mode
):
    rehearsal.finish("u2")
    make(rehearsal.mac)
    before = rehearsal.mac.state()

    assert rehearsal.run(key, mode) == 1

    assert rehearsal.mac.state() == before
    assert "did not make" in rehearsal.console.text
    failure = rehearsal.console.text.partition("It failed")[2]
    assert "--undo" not in failure


@pytest.mark.parametrize("make", FOREIGN)
def test_the_escape_deletes_nothing_that_somebody_else_made(rehearsal, make):
    rehearsal.mac.online = False
    make(rehearsal.mac)
    before = rehearsal.mac.state()

    assert rehearsal.run("escape") == 1

    assert rehearsal.mac.state() == before


@pytest.mark.parametrize("key", ["u3", "remove", "escape"])
@pytest.mark.parametrize("kind", ["/Users", "/Groups", "volume"])
def test_a_part_that_was_replaced_since_is_not_deleted(rehearsal, key, kind):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.online = False
    if kind == "volume":
        rehearsal.mac.volumes.clear()
        foreign = rehearsal.mac.make_volume()
    else:
        foreign = "ID-of-another"
        rehearsal.mac.identities[f"{kind}/ci-vm"] = foreign

    assert rehearsal.run(key, Mode.UNDO if key == "u3" else Mode.RUN) == 1

    assert foreign in {
        *rehearsal.mac.volumes,
        *rehearsal.mac.identities.values(),
    }


UNDOS = [("u3", Mode.UNDO), ("remove", Mode.RUN), ("escape", Mode.RUN)]


@pytest.mark.parametrize("mounted", [True, False])
@pytest.mark.parametrize(("key", "mode"), UNDOS)
def test_a_renamed_volume_is_still_found_and_deleted(
    rehearsal, key, mode, mounted
):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.online = False
    rehearsal.mac.rename_the_volume("Holiday", mounted=mounted)

    assert rehearsal.run(key, mode) == 0, rehearsal.console.text

    assert rehearsal.mac.volumes == {}


@pytest.mark.parametrize("kind", ["/Users", "/Groups"])
@pytest.mark.parametrize(("key", "mode"), UNDOS)
def test_a_renamed_account_or_group_is_refused_and_keeps_its_note(
    rehearsal, key, mode, kind
):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.online = False
    identities = rehearsal.mac.identities
    identities[f"{kind}/holiday"] = identities.pop(f"{kind}/ci-vm")
    before = rehearsal.mac.state()

    assert rehearsal.run(key, mode) == 1

    assert "now has the name holiday" in rehearsal.console.text
    assert rehearsal.mac.state() == before
    assert rehearsal.notes.read("u3")


def test_a_volume_is_deleted_by_its_identity(rehearsal):
    rehearsal.finish("u2", "u3")
    [ours] = rehearsal.mac.volumes
    other = rehearsal.mac.make_volume(mounted=False)

    rehearsal.run("u3", Mode.UNDO)

    [deleted] = [w for w in rehearsal.mac.commands if "deleteVolume" in w]
    assert deleted[-1] == ours
    assert other in rehearsal.mac.volumes


def test_a_volume_that_appears_after_the_first_look_is_not_deleted(rehearsal):
    rehearsal.finish("u2", "u3")

    def replace():
        rehearsal.mac.volumes.clear()
        rehearsal.mac.make_volume()

    rehearsal.mac.while_running["removeexclusion"] = replace

    assert rehearsal.run("u3", Mode.UNDO) == 1
    assert len(rehearsal.mac.volumes) == 1


def test_an_account_that_was_replaced_after_the_first_look_stays(rehearsal):
    rehearsal.finish("u2", "u3")

    def replace():
        rehearsal.mac.identities["/Users/ci-vm"] = "ID-of-another"

    rehearsal.mac.while_running["deleteVolume"] = replace

    assert rehearsal.run("u3", Mode.UNDO) == 1
    assert "ci-vm" in rehearsal.mac.users


def test_the_own_volume_that_is_not_mounted_is_used_again(rehearsal):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.unmount()
    assert rehearsal.run("u3", Mode.CHECK) == 1

    rehearsal.finish("u3")

    assert len(rehearsal.mac.volumes) == 1


def test_the_own_volume_that_is_not_mounted_is_deleted_by_the_undo(rehearsal):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.unmount()

    assert rehearsal.run("u3", Mode.UNDO) == 0, rehearsal.console.text

    assert rehearsal.mac.volumes == {}


@pytest.mark.parametrize("tool", ["dscl . -list", "apfs list"])
def test_a_list_that_cannot_be_read_is_not_an_empty_one(rehearsal, tool):
    rehearsal.finish("u2")
    rehearsal.mac.failing = tool

    assert rehearsal.run("u3") == 1

    assert rehearsal.mac.changes == []
    assert "cannot be read" in rehearsal.console.text


@pytest.mark.parametrize("part", ["dseditgroup -o create", "-addUser"])
def test_a_stop_during_a_creation_still_notes_what_was_made(rehearsal, part):
    rehearsal.finish("u2")
    carry_out = rehearsal.mac.run

    def stopped(words, given=None):
        worked = carry_out(words, given)
        if part in " ".join(words):
            raise KeyboardInterrupt
        return worked

    rehearsal.mac.run = stopped
    assert rehearsal.run("u3") == 1
    rehearsal.mac.run = carry_out

    assert rehearsal.run("u3", Mode.UNDO) == 0, rehearsal.console.text
    assert "ci-vm" not in {*rehearsal.mac.users, *rehearsal.mac.groups}


def test_the_account_stays_while_a_program_with_roots_right_is_there(rehearsal):
    rehearsal.finish("u2", "u3", "u4")

    assert rehearsal.run("u3", Mode.UNDO) == 1

    assert "ci-vm" in rehearsal.mac.users
    assert "mac-vm:u4 --undo" in rehearsal.console.text


FOLDERS = ["/opt/ci-vm", "/opt/ci-vm-old", "/opt/ci-vm-leaving"]


@pytest.mark.parametrize(
    ("key", "mode", "folder"),
    [
        *(("u3", Mode.UNDO, folder) for folder in FOLDERS),
        ("u4", Mode.UNDO, "/opt/ci-vm"),
        ("u4", Mode.UNDO, "/opt/ci-vm-install"),
        ("u4", Mode.RUN, "/opt/ci-vm-install"),
        *(("remove", Mode.RUN, folder) for folder in FOLDERS),
        ("remove", Mode.RUN, "/opt/ci-vm-install"),
        ("upgrade", Mode.RUN, "/opt/ci-vm"),
        ("upgrade", Mode.RUN, "/opt/ci-vm-leaving"),
    ],
)
def test_a_folder_that_somebody_else_made_is_left_alone(
    rehearsal, key, mode, folder
):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.add(folder)
    rehearsal.mac.add(f"{folder}/letters", "to a friend")
    before = rehearsal.mac.state()

    assert rehearsal.run(key, mode) == 1

    assert rehearsal.mac.state() == before
    assert folder in rehearsal.console.text
    failure = rehearsal.console.text.partition("It failed")[2]
    assert "--undo" not in failure


@pytest.mark.parametrize("folder", FOLDERS)
def test_the_escape_goes_on_beside_a_folder_of_somebody_else(rehearsal, folder):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.online = False
    rehearsal.mac.add(f"{folder}", "")
    rehearsal.mac.add(f"{folder}/letters", "to a friend")

    assert rehearsal.run("escape") == 1

    assert rehearsal.mac.exists(f"{folder}/letters")
    assert rehearsal.mac.volumes == {}
    assert "ci-vm" not in rehearsal.mac.users


@pytest.mark.parametrize(
    ("key", "mode"),
    [("u4", Mode.UNDO), ("remove", Mode.RUN), ("escape", Mode.RUN)],
)
def test_a_deletion_of_the_programs_that_stopped_halfway_goes_on(
    rehearsal, key, mode
):
    rehearsal.finish("u2", "u3", "u4")
    rehearsal.mac.online = False
    carry_out = rehearsal.mac.run

    def stopped(words, given=None):
        if words[1:] == ["/bin/rm", "-rf", "/opt/ci-vm"]:
            del rehearsal.mac.files["/opt/ci-vm/program/COMMIT"]
            raise KeyboardInterrupt
        return carry_out(words, given)

    rehearsal.mac.run = stopped
    assert rehearsal.run(key, mode) == 1
    rehearsal.mac.run = carry_out

    assert rehearsal.run(key, mode) == 0, rehearsal.console.text
    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert rehearsal.notes.read("folders") == {}


def test_notes_survive_a_failure_while_new_ones_are_written(
    tmp_path, monkeypatch
):
    notes = Notes(tmp_path / "steps.json")
    notes.write("u3", {"volume": "ID-1"})
    done = []

    def sync(file):
        done.append("synced")

    def fail(old, new):
        done.append("renamed")
        raise OSError("the power is gone")

    monkeypatch.setattr(os, "fsync", sync)
    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError, match="power"):
        notes.write("u8", {"answer": "yes"})

    assert done == ["synced", "renamed"]
    assert Notes(notes.path).read("u3") == {"volume": "ID-1"}


DELETIONS = [
    ("u3", Mode.UNDO, ["deleteVolume", "-deleteUser", "-o delete"]),
    ("u4", Mode.UNDO, ["rm -rf /opt/ci-vm"]),
    (
        "remove",
        Mode.RUN,
        ["deleteVolume", "-deleteUser", "-o delete", "rm -rf /opt/ci-vm"],
    ),
    (
        "escape",
        Mode.RUN,
        ["deleteVolume", "-deleteUser", "-o delete", "rm -rf /opt/ci-vm"],
    ),
]


@pytest.mark.parametrize(
    ("key", "mode", "deletion"),
    [(key, mode, one) for key, mode, all_ in DELETIONS for one in all_],
)
@pytest.mark.parametrize("says_so", [True, False])
def test_a_deletion_that_fails_is_never_called_done(
    rehearsal, key, mode, deletion, says_so
):
    rehearsal.finish(*(IN_ORDER[:2] if key == "u3" else IN_ORDER[:5]))
    rehearsal.work.keeper = False
    rehearsal.mac.online = False
    if says_so:
        rehearsal.mac.failing = deletion
    else:
        carry_out = rehearsal.mac.run
        rehearsal.mac.run = lambda words, given=None: (
            deletion in " ".join(words) or carry_out(words, given)
        )

    assert rehearsal.run(key, mode) == 1

    assert "It failed" in rehearsal.console.text
    assert "Done" not in rehearsal.console.text
    assert "taken back." not in rehearsal.console.text

    rehearsal.mac.failing = None
    if not says_so:
        rehearsal.mac.run = carry_out
    assert rehearsal.run(key, mode) == 0, rehearsal.console.text


def test_every_undo_that_changes_something_checks_its_result():
    for step in STEPS:
        assert step.undone or not step.can_be_undone, step.key


def test_a_second_installation_never_enters_the_folder_of_the_vm_account(
    rehearsal,
):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.files["/opt/ci-vm/bin/softnet"].mode = 0o755
    before = rehearsal.mac.state()

    assert rehearsal.run("u4") == 1

    assert rehearsal.mac.state() == before
    assert "mac-vm:u4 --undo" in rehearsal.console.text


def test_a_folder_of_the_programs_name_that_is_not_ours_stays(rehearsal):
    rehearsal.finish("u2", "u3")
    rehearsal.mac.add("/opt/ci-vm", owner="root:wheel")

    assert rehearsal.run("u4") == 1

    assert "--undo" not in rehearsal.console.text.partition("It failed")[2]


def test_everything_gets_its_owner_where_only_root_can_look(rehearsal):
    rehearsal.finish("u2", "u3")
    begun = len(rehearsal.mac.commands)
    rehearsal.finish("u4")
    later = [
        " ".join(words[1:])
        for words in rehearsal.mac.commands[begun:]
        if words[0] == SUDO
    ]

    moved = later.index("/bin/mv /opt/ci-vm-install/new /opt/ci-vm")
    unpacking = [text for text in later if "/tar " in text]
    recursive = [text for text in later if " -R " in text]
    assert len(unpacking) == 4
    assert all("--no-same-owner" in text for text in unpacking)
    assert all("--no-same-permissions" in text for text in unpacking)
    for text in (*unpacking, *recursive):
        assert "/opt/ci-vm-install/new" in text
        assert later.index(text) < moved
        assert later.index(text) < next(
            i for i, other in enumerate(later) if other.endswith("/new/run")
        )
    assert not [text for text in later[moved + 1 :] if " /opt/ci-vm" in text][
        :-1
    ]


@pytest.mark.parametrize("key", ["u4", "upgrade"])
def test_root_deletes_the_vm_accounts_folder_only_after_its_sign_out(
    rehearsal, key
):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.keeper = False
    if key == "upgrade":
        assert rehearsal.run(key) == 0
        rehearsal.finish("u4")
    rehearsal.mac.processes = {"a hostile program"}

    assert rehearsal.run(key, Mode.UNDO) == 1

    assert rehearsal.mac.exists("/opt/ci-vm")


def test_programs_that_cannot_be_looked_through_are_not_guarded(rehearsal):
    rehearsal.finish("u2", "u3", "u4")
    rehearsal.mac.failing = "/usr/bin/find"

    assert rehearsal.run("u4", Mode.CHECK) == 1


def test_a_stop_in_the_last_deletion_never_brings_a_broken_program_back(
    rehearsal,
):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.work.keeper = False
    rehearsal.run("upgrade")
    rehearsal.work.version = lambda: {"commit": "d" * 40, "image": "j" * 64}
    rehearsal.finish("u4", "u5", "u6", "u7")
    rehearsal.mac.failing = "rm -rf"
    assert rehearsal.run("upgrade") == 1
    rehearsal.mac.failing = None

    assert rehearsal.run("upgrade", Mode.UNDO) == 0, rehearsal.console.text
    assert rehearsal.mac.exists("/opt/ci-vm/bin/softnet")
    assert rehearsal.run("upgrade") == 0
    assert not [path for path in rehearsal.mac.files if "/ci-vm-" in path]


def test_an_address_that_was_there_before_survives_the_undo(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.aliases.add("10.213.77.1")
    rehearsal.run("u7")

    assert rehearsal.run("u7", Mode.UNDO) == 0

    assert rehearsal.mac.aliases == {"10.213.77.1"}


def test_the_undo_removes_the_addresses_that_a_crash_left(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.failing = "-alias"
    rehearsal.run("u7")
    rehearsal.mac.failing = None
    assert len(rehearsal.mac.aliases) == 11

    assert rehearsal.run("u7", Mode.UNDO) == 0, rehearsal.console.text

    assert rehearsal.mac.aliases == set()


def test_an_unexpected_error_still_runs_the_closing_commands(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    def broken(*given):
        raise RuntimeError("nobody expected this")

    rehearsal.work.try_the_walls = broken

    assert rehearsal.run("u7") == 1

    assert rehearsal.mac.aliases == set()
    assert rehearsal.mac.commands[-1] == (SUDO, "-k")
    assert "nobody expected this" in rehearsal.console.text


def test_a_closed_terminal_still_runs_the_closing_commands(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    def closed(*given):
        raise ClosedFromOutside

    rehearsal.work.try_the_walls = closed

    assert rehearsal.run("u7") == 1

    assert rehearsal.mac.aliases == set()
    assert rehearsal.mac.commands[-1] == (SUDO, "-k")


def test_a_refused_machine_does_not_ask_for_the_restart(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.refuses_a_vm = True

    assert rehearsal.run("u7") == 1

    assert "on battery" in rehearsal.console.text
    rehearsal.mac.boot = "2"
    assert rehearsal.run("u7") == 1
    assert "after the restart" not in rehearsal.work.done
    assert rehearsal.run("u7", Mode.CHECK) == 1


def test_the_look_after_the_restart_names_the_machine_before_it(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])

    assert rehearsal.work.held == "test-1"


def test_a_machine_that_ended_before_the_restart_proves_nothing(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.hold_a_vm_until_the_restart = lambda note: note("test-1")

    assert rehearsal.run("u7") == 1
    rehearsal.mac.boot = "2"

    assert rehearsal.run("u7") == 1
    assert "after the restart" not in rehearsal.work.done


def test_a_mac_that_does_not_say_when_it_started_was_not_restarted(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.run("u7")
    rehearsal.mac.boot = ""

    assert rehearsal.run("u7") == 1
    assert "after the restart" not in rehearsal.work.done


ODD = {"DHCPLeaseTimeSecs": -1, "dhcp_ignore_client_identifier": True}


@pytest.mark.parametrize("key", ["remove", "escape"])
@pytest.mark.parametrize("answer", [True, False])
def test_an_odd_lease_time_in_softnets_form_is_told_and_asked_about(
    rehearsal, key, answer
):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.keeper = False
    rehearsal.mac.online = False
    rehearsal.mac.settings = {"bootpd": dict(ODD)}
    rehearsal.console.answers["lease time"] = answer

    assert rehearsal.run(key, Mode.CHECK) == 1
    assert rehearsal.run(key) == (0 if answer else 1)

    assert [q for q in rehearsal.console.asked if "-1 seconds" in q]
    assert rehearsal.mac.settings == ({} if answer else {"bootpd": ODD})


def test_a_network_setting_that_cannot_be_read_is_not_gone(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.keeper = False
    rehearsal.mac.failing = "defaults export"

    assert rehearsal.run("remove") == 1


def _ready_for_the_escape(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.add("/Volumes/ci-vm/log", "evidence", "ci-vm:ci-vm")
    rehearsal.mac.online = False


def test_the_escape_kills_until_nothing_is_left(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"one that starts itself again"}
    rehearsal.mac.kills_needed = 4

    assert rehearsal.run("escape") == 0, rehearsal.console.text

    assert _everything(rehearsal) == []


def test_the_escape_takes_the_timed_programs_away_before_it_kills(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.run("escape")

    tools = [w[1] for w in rehearsal.mac.commands if w[0] == SUDO]
    assert tools.index("/usr/bin/crontab") < tools.index("/usr/bin/pkill")


def test_a_program_that_cannot_be_ended_stops_the_escape_with_advice(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"one that never ends"}
    rehearsal.mac.kills_needed = 10**6

    assert rehearsal.run("escape") == 1

    assert "restart the Mac" in rehearsal.console.text
    assert "--undo" not in rehearsal.console.text.partition("It failed")[2]


@pytest.mark.parametrize("failing", ["/usr/bin/find", "deleteVolume"])
def test_a_failure_does_not_keep_the_escape_from_the_account(
    rehearsal, failing
):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.failing = failing

    rehearsal.run("escape")

    assert "ci-vm" not in rehearsal.mac.users
    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert "did not work" in rehearsal.console.text


@pytest.mark.parametrize("answer", [True, False])
def test_the_only_evidence_is_not_deleted_without_a_yes(rehearsal, answer):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.failing = "/bin/cp"
    rehearsal.console.answers["only evidence"] = answer

    assert rehearsal.run("escape") == (0 if answer else 1)

    assert bool(rehearsal.mac.volumes) is not answer
    assert "log is in /var/root" not in "".join(rehearsal.console.asked)


def test_the_log_of_an_unmounted_volume_is_kept_too(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.unmount()

    assert rehearsal.run("escape") == 0, rehearsal.console.text

    assert rehearsal.mac.files["/var/root/ci-vm-log"].content == "evidence"


def test_a_network_of_version_6_alone_is_a_network(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.way_out_of_version_6 = "default  fe80::1%en0  UGcg  en0\n"

    assert rehearsal.run("escape") == 1
    assert "ci-vm" in rehearsal.mac.users


def test_a_socket_that_a_dead_keeper_left_is_no_keeper(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.keeper = False

    assert rehearsal.mac.exists("/opt/ci-vm/run/keeper.sock")
    assert rehearsal.run("u6", Mode.CHECK) == 1
