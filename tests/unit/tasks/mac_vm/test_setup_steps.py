import re

import pytest

from tasks.mac_vm.setup_steps import COMING, STEPS, main, overview, step_named
from tasks.mac_vm.step_runner import Desk, Mode, Notes, run_step
from tests.unit.tasks.mac_vm.pretend_mac import SUDO, PretendMac, secrets_in

MAINTAINER, VM = "tester", "ci-vm"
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

    def hold_a_vm_until_the_restart(self):
        self.done.append("held")

    def try_after_the_restart(self):
        self.done.append("after the restart")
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
        return run_step(step_named(key), self.desk, mode)

    def finish(self, *keys):
        for key in keys:
            assert self.run(key) == 0, self.console.text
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
    printed = rehearsal.console.text
    commands = len(rehearsal.mac.commands)

    rehearsal.run(key)

    for words in rehearsal.mac.commands[commands:]:
        if words[0] == SUDO and words[1] != "-k":
            shown = " ".join(words[:2])
            assert shown in printed, words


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
    rehearsal.mac.volumes.add("ci-vm")
    rehearsal.mac.add("/Volumes/ci-vm", owner="other:staff")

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

    assert rehearsal.run("u7") == 0
    assert "held" in rehearsal.work.done
    assert rehearsal.run("u7", Mode.CHECK) == 1
    assert rehearsal.run("u7") == 1
    assert "was not restarted" in rehearsal.console.text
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
    rehearsal.mac.volumes.add("ci-vm")
    rehearsal.mac.add("/Volumes/ci-vm", owner="other:staff")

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
    del rehearsal.mac.files["/opt/ci-vm/run/keeper.sock"]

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
