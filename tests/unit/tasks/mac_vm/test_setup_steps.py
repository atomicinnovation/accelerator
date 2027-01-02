import os
import re
import shlex
from pathlib import Path

import pytest

from tasks.mac_vm.pins import pinned
from tasks.mac_vm.setup_steps import COMING, STEPS, main, overview, step_named
from tasks.mac_vm.step_runner import (
    ClosedFromOutside,
    Desk,
    Mode,
    Notes,
    StepStoppedError,
    run_step,
)
from tests.unit.tasks.mac_vm.pretend_mac import (
    BACKUP_SETTINGS,
    SUDO,
    PretendMac,
    secrets_in,
)

MAINTAINER, VM = "tester", "ci-vm"
CUT_OFF = "the restart of the Mac"
COPIED_LOG = "/var/root/ci-vm-log.1/log"
IN_ORDER = [
    "accept-licences",
    "create-account",
    "install-programs",
    "make-base-image",
    "make-job-image",
    "test-walls",
    "decide",
]
OTHERS = ["upgrade-programs", "emergency-stop", "remove-everything"]
WITH_A_PASSWORD = ["create-account", "install-programs", "test-walls", *OTHERS]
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

    def wait(self, text, then):
        self._answer(f"{text}\n{then}", default=None)

    def type_in(self, question):
        shown = re.findall(r"^ *Name +(.+)$", self.text, re.MULTILINE)
        return self._answer(question, default=shown[-1] if shown else "")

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
        self.commit = "c" * 40
        self.image = "i" * 64
        self.base_is_begun_already = False

    def fetch(self):
        self.done.append("fetch")
        self.packed = self.commit
        folder = "/Users/tester/.config/accelerator-mac-vm/build-1"
        self.mac.add(folder)
        for name, content in self.sums.items():
            self.mac.add(f"{folder}/{name}.tar.gz", content)
        return folder

    def commit_to_install(self):
        return self.packed

    def base_is_begun(self):
        return self.base_is_begun_already

    def forget_the_downloads(self):
        for path in list(self.mac.files):
            if "/build-1" in path:
                del self.mac.files[path]

    def forget_the_registrar(self):
        self.done.append("forget the registrar")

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
        return {"commit": self.commit, "image": self.image}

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
            ended = CUT_OFF if key == "test-walls" else 0
            assert self.run(key) == ended, self.console.text
            if key == "test-walls":
                self.mac.boot += "1"
                assert self.run(key) == 0, self.console.text


@pytest.fixture
def rehearsal(tmp_path):
    return Rehearsal(tmp_path)


def _before(key):
    return {
        "upgrade-programs": IN_ORDER[:6],
        "emergency-stop": IN_ORDER[:5],
        "remove-everything": IN_ORDER[:5],
    }.get(key, IN_ORDER[: IN_ORDER.index(key)] if key in IN_ORDER else [])


def test_the_steps_are_in_the_order_of_the_plan():
    assert [step.key for step in STEPS] == [*IN_ORDER, *OTHERS]
    assert [key for key, _, _ in COMING] == [
        "rehearse-failures",
        "approve-use",
        "renew-job-image",
    ]


def test_all_steps_can_be_done_in_order(rehearsal):
    rehearsal.finish(*IN_ORDER)

    assert all(step_named(key).is_complete(rehearsal.desk) for key in IN_ORDER)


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


@pytest.mark.parametrize(
    "key",
    [
        "accept-licences",
        "create-account",
        "install-programs",
        "make-base-image",
        "make-job-image",
        "decide",
    ],
)
def test_a_second_run_changes_nothing(rehearsal, key):
    rehearsal.finish(*_before(key), key)
    before, changes = rehearsal.mac.state(), len(rehearsal.mac.changes)

    assert rehearsal.run(key) == 0

    assert rehearsal.mac.state() == before
    assert len(rehearsal.mac.changes) == changes
    assert "done already" in rehearsal.console.text


@pytest.mark.parametrize(
    "key",
    [
        "accept-licences",
        "create-account",
        "install-programs",
        "make-base-image",
        "make-job-image",
        "test-walls",
        "decide",
    ],
)
def test_the_undo_takes_back_what_the_step_did_and_works_twice(rehearsal, key):
    rehearsal.finish(*_before(key))
    if key == "make-job-image":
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


@pytest.mark.parametrize(
    "key",
    ["create-account", "install-programs", "test-walls", "upgrade-programs"],
)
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
    rehearsal.finish("accept-licences")
    rehearsal.mac.failing = "enableOwnership"
    assert rehearsal.run("create-account") == 1
    rehearsal.mac.failing = None

    assert rehearsal.run("create-account") == 0
    assert rehearsal.run("create-account", Mode.CHECK) == 0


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
    for key in ("upgrade-programs", "remove-everything"):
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
    rehearsal.finish("accept-licences", "create-account")

    used = [words for words in rehearsal.mac.commands if words[0] == SUDO]
    assert used[-1] == (SUDO, "-k")


def test_no_step_shows_or_keeps_a_password(rehearsal):
    rehearsal.finish(*IN_ORDER)

    assert secrets_in(rehearsal.mac.commands) == []
    assert "password" not in rehearsal.notes.path.read_text()


def test_an_account_in_staff_stops_its_creation(rehearsal):
    rehearsal.finish("accept-licences")
    rehearsal.mac.new_users_join = {"staff"}

    assert rehearsal.run("create-account") == 1

    assert "staff" in rehearsal.console.text
    assert "--undo" in rehearsal.console.text


def test_a_volume_that_somebody_else_made_is_not_touched(rehearsal):
    rehearsal.finish("accept-licences")
    rehearsal.mac.make_volume()

    assert rehearsal.run("create-account") == 1

    assert rehearsal.mac.files["/Volumes/ci-vm"].owner == "other:staff"


def test_a_wrong_sum_installs_nothing(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.work.sums["softnet"] = "0" * 64

    assert rehearsal.run("install-programs") == 1

    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert "softnet" in rehearsal.console.text


def test_sums_that_the_person_does_not_find_again_install_nothing(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.console.answers["the same four sums"] = False

    assert rehearsal.run("install-programs") == 1

    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert not rehearsal.mac.exists("/opt/ci-vm-install")


def test_the_downloads_do_not_stay_after_the_installation(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")

    assert not [path for path in rehearsal.mac.files if "build-1" in path]


def test_the_sums_are_read_in_the_folder_of_root(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")

    [read] = [w for w in rehearsal.mac.commands if "/usr/bin/shasum" in w]
    assert read[0] == SUDO
    assert all(p.startswith("/opt/ci-vm-install/") for p in read[4:])


def test_softnet_ends_with_roots_right_for_the_vm_account_alone(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")

    softnet = rehearsal.mac.files["/opt/ci-vm/bin/softnet"]
    assert (softnet.owner, softnet.mode) == ("root:ci-vm", 0o4750)
    assert rehearsal.mac.files["/opt/ci-vm/maintainer"].content == "501\n"


def test_walls_that_do_not_hold_stop_their_test(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.holds = False

    assert rehearsal.run("test-walls") == 1

    assert rehearsal.mac.aliases == set()
    assert "held" not in rehearsal.work.done
    assert rehearsal.run("test-walls", Mode.CHECK) == 1


def test_the_walls_count_only_for_the_version_that_was_tried(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.work.version = lambda: {"commit": "d" * 40, "image": "i" * 64}

    assert rehearsal.run("test-walls", Mode.CHECK) == 1


def test_the_walls_are_complete_only_after_a_restart(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    assert rehearsal.run("test-walls") == CUT_OFF
    assert rehearsal.work.done.count("held") == 1
    assert rehearsal.run("test-walls", Mode.CHECK) == 1
    assert rehearsal.run("test-walls") == CUT_OFF
    assert rehearsal.work.done.count("held") == 2
    assert rehearsal.work.done.count("walls") == 1
    rehearsal.mac.boot = "2"
    assert rehearsal.run("test-walls") == 0
    assert rehearsal.run("test-walls", Mode.CHECK) == 0


def test_a_temporary_address_that_is_in_use_stops_the_walls(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.aliases.add("10.213.77.1")

    assert rehearsal.run("test-walls") == 1

    assert rehearsal.mac.aliases == {"10.213.77.1"}


def test_a_no_after_the_walls_is_kept_and_names_the_removal(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["Do the walls hold"] = "no"

    assert rehearsal.run("decide") == 0

    assert "mise run mac-vm:remove-everything" in rehearsal.console.text
    assert rehearsal.notes.read("decide")["answer"] == "no"


def test_an_upgrade_keeps_the_old_program_until_the_walls_hold(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["/opt/ci-vm/make-job-image --undo"] = (
        rehearsal.work.remove_the_keeper
    )

    assert rehearsal.run("upgrade-programs") == 0
    assert rehearsal.mac.exists("/opt/ci-vm-old")
    assert "mise run mac-vm:install-programs" in rehearsal.console.text
    assert rehearsal.run("upgrade-programs") == 1
    assert rehearsal.mac.exists("/opt/ci-vm-old")

    rehearsal.work.version = lambda: {"commit": "d" * 40, "image": "j" * 64}
    rehearsal.finish(
        "install-programs", "make-base-image", "make-job-image", "test-walls"
    )
    assert rehearsal.run("upgrade-programs") == 0
    assert not rehearsal.mac.exists("/opt/ci-vm-old")


def test_a_finished_base_is_used_again_without_clicks(rehearsal):
    rehearsal.finish(
        "accept-licences",
        "create-account",
        "install-programs",
        "make-base-image",
    )
    del rehearsal.mac.files["/opt/ci-vm/run/base.json"]

    rehearsal.finish("make-base-image")

    assert rehearsal.work.done.count("base") == 1
    assert not [q for q in rehearsal.console.asked if "window" in q]


def test_an_upgrade_before_the_first_job_image_repeats_no_clicks(rehearsal):
    rehearsal.finish(*IN_ORDER[:4])

    assert rehearsal.run("upgrade-programs") == 0, rehearsal.console.text
    assert not [q for q in rehearsal.console.asked if "make-job-image" in q]
    rehearsal.work.has_a_finished_base = True
    rehearsal.finish(*IN_ORDER[2:])

    assert rehearsal.work.done.count("base") == 1
    assert rehearsal.run("upgrade-programs") == 0, rehearsal.console.text
    assert step_named("decide").is_complete(rehearsal.desk)


def test_an_upgrade_can_be_taken_back(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["/opt/ci-vm/make-job-image --undo"] = (
        rehearsal.work.remove_the_keeper
    )
    before = rehearsal.mac.state()
    rehearsal.run("upgrade-programs")
    rehearsal.finish("install-programs")

    assert rehearsal.run("upgrade-programs", Mode.UNDO) == 0, (
        rehearsal.console.text
    )

    assert not rehearsal.mac.exists("/opt/ci-vm-old")
    assert rehearsal.mac.exists("/opt/ci-vm/run/image.json")
    assert before != rehearsal.mac.state()


def test_the_printed_undo_of_the_walls_names_each_address(rehearsal):
    rehearsal.run("test-walls", Mode.PRINT_UNDO)

    assert rehearsal.console.text.count("lo0 -alias") == 11


def test_a_failing_backup_tool_does_not_hold_up_the_escape(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.online = False
    rehearsal.mac.failing = "tmutil removeexclusion"

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text


def test_after_an_escape_an_unknown_volume_is_not_taken_for_ours(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.online = False
    rehearsal.run("emergency-stop")
    rehearsal.mac.make_volume()

    assert rehearsal.run("create-account") == 1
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

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text

    assert _everything(rehearsal) == []
    assert "ci-vm" not in rehearsal.mac.users | rehearsal.mac.groups
    assert rehearsal.mac.files[COPIED_LOG].content == "evidence"


def _mode_of_softnet(rehearsal):
    return rehearsal.mac.files["/opt/ci-vm/bin/softnet"].mode


def test_softnet_without_roots_right_is_not_installed(rehearsal):
    rehearsal.finish(*IN_ORDER[:3])
    assert _mode_of_softnet(rehearsal) == 0o4750
    rehearsal.mac.files["/opt/ci-vm/bin/softnet"].mode = 0o750

    assert rehearsal.run("install-programs", Mode.CHECK) == 1


def test_an_installed_program_goes_and_comes_again_beside_the_account(
    rehearsal,
):
    rehearsal.finish("accept-licences", "create-account")
    with_the_account = rehearsal.mac.state()
    rehearsal.finish("install-programs")

    assert rehearsal.run("install-programs", Mode.UNDO) == 0

    assert rehearsal.mac.state() == with_the_account
    assert not [q for q in rehearsal.console.asked if "Sign the account" in q]
    rehearsal.finish("install-programs")


SESSION = (
    "/System/Library/CoreServices/loginwindow.app/Contents/MacOS/loginwindow"
)
MACHINE = (
    "/System/Library/Frameworks/Virtualization.framework/Versions/A"
    "/XPCServices/com.apple.Virtualization.VirtualMachine.xpc/Contents/MacOS"
    "/com.apple.Virtualization.VirtualMachine"
)


@pytest.mark.parametrize(
    "program",
    [SESSION, MACHINE, "-zsh", "/bin/sh", "/opt/ci-vm/bin/softnet"],
)
def test_the_programs_stay_while_the_account_is_signed_in(rehearsal, program):
    rehearsal.finish(*IN_ORDER[:3])
    rehearsal.mac.processes = {program}

    assert rehearsal.run("install-programs", Mode.UNDO) == 1

    assert rehearsal.mac.exists("/opt/ci-vm")
    assert [q for q in rehearsal.console.asked if "Sign the account" in q]
    assert "restart the Mac" in rehearsal.console.text


@pytest.mark.parametrize(
    ("key", "mode"),
    [
        ("create-account", Mode.UNDO),
        ("install-programs", Mode.UNDO),
        ("remove-everything", Mode.RUN),
    ],
)
def test_a_program_with_a_name_of_macos_is_ended_before_a_deletion(
    rehearsal, key, mode
):
    made = 2 if key == "create-account" else 3
    rehearsal.finish(*IN_ORDER[:made])
    rehearsal.mac.processes = {"/usr/libexec/cfprefsd-of-a-stranger"}
    still_ran = []
    for deletion in ("/bin/rm -rf /opt/ci-vm", "deleteVolume", "-deleteUser"):
        rehearsal.mac.while_running[deletion] = lambda: still_ran.extend(
            rehearsal.mac.processes
        )

    assert rehearsal.run(key, mode) == 0, rehearsal.console.text

    assert still_ran == []
    assert rehearsal.mac.processes == set()


def test_a_name_of_macos_does_not_hide_a_program_from_the_escape(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"/usr/libexec/cfprefsd-of-a-stranger"}
    rehearsal.mac.kills_needed = 10**6

    assert rehearsal.run("emergency-stop") == 1

    assert "cannot be ended" in rehearsal.console.text


def test_a_log_that_is_a_link_never_leads_a_copy_elsewhere(rehearsal):
    _ready_for_the_escape(rehearsal)
    _forget_everything(rehearsal)
    log = "/Volumes/ci-vm/log"
    rehearsal.mac.links[log] = "/etc/sudoers.d/log"

    assert rehearsal.run("emergency-stop") == 1
    assert "The log could not be copied" in rehearsal.console.text
    assert "The log is in" not in rehearsal.console.text

    del rehearsal.mac.links[log]
    assert rehearsal.run("emergency-stop") == 1
    assert "The log is in /var/root/ci-vm-log.2" in rehearsal.console.text
    assert not rehearsal.mac.exists("/etc/sudoers.d/log")


def test_a_network_of_the_machines_alone_is_no_way_out(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.online = True
    rehearsal.mac.way_out = "  interface: bridge100\n"
    rehearsal.mac.way_out_of_version_6 = (
        "default            link#30            UCSIg     bridge100      !\n"
    )

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text


def test_only_another_device_is_offered_as_another_device(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    offered = []
    rehearsal.console.choose = lambda _, options: (
        offered.extend(options) or options[0]
    )

    rehearsal.run("test-walls")

    assert offered == ["192.168.7.30"]


CARD_WITHOUT_AN_ADDRESS_SERVER = """\
en11: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet {address} netmask 0xffff0000 broadcast 169.254.255.255
"""


@pytest.mark.parametrize(
    ("address", "ended"), [("169.254.9.9", CUT_OFF), ("169.254.213.77", 1)]
)
def test_a_card_that_gave_itself_an_address_does_not_stop_the_walls(
    rehearsal, address, ended
):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.cards = CARD_WITHOUT_AN_ADDRESS_SERVER.format(address=address)

    assert rehearsal.run("test-walls") == ended


def test_the_escape_starts_only_without_a_network(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    assert rehearsal.run("emergency-stop") == 1

    assert "ci-vm" in rehearsal.mac.users
    assert "network" in rehearsal.console.text


def test_a_way_out_without_a_router_is_a_network_too(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.way_out = "interface: utun9\n"

    assert rehearsal.run("emergency-stop") == 1
    assert "ci-vm" in rehearsal.mac.users


def test_the_escape_works_without_the_help_of_the_vm_account(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.online = False
    rehearsal.work.keeper_answers = None

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text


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
    rehearsal.console.answers["/opt/ci-vm/make-job-image --undo"] = (
        rehearsal.work.remove_the_keeper
    )

    assert rehearsal.run("remove-everything") == 0, rehearsal.console.text
    assert rehearsal.mac.state() == clean
    assert not rehearsal.notes.path.exists()
    assert "forget the registrar" in rehearsal.work.done
    assert rehearsal.run("remove-everything", Mode.CHECK) == 0
    assert rehearsal.run("remove-everything") == 0


def test_the_removal_leaves_a_network_setting_that_is_not_softnets(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.settings = {"bootpd": {"DHCPLeaseTimeSecs": 86400}}
    rehearsal.console.answers["/opt/ci-vm/make-job-image --undo"] = (
        rehearsal.work.remove_the_keeper
    )

    rehearsal.run("remove-everything")

    assert rehearsal.mac.settings == {"bootpd": {"DHCPLeaseTimeSecs": 86400}}


def test_the_overview_names_the_next_step(rehearsal):
    assert "Next: mise run mac-vm:accept-licences" in overview(rehearsal.desk)

    rehearsal.finish("accept-licences", "create-account", "install-programs")

    text = overview(rehearsal.desk)
    assert "Next: /opt/ci-vm/make-base-image" in text
    assert "in the account ci-vm" in text
    for key in (*IN_ORDER, "renew-job-image"):
        assert key in text


def test_the_overview_names_the_start_once_all_is_done(rehearsal):
    rehearsal.finish(*IN_ORDER)

    last = overview(rehearsal.desk).splitlines()[-1]

    assert last.startswith("Next: mise run mac-vm:start -- --hours 8")


def test_an_unknown_word_is_refused(capsys):
    assert main("create-account", ["--yes"]) == 2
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
    [
        ("create-account", Mode.RUN),
        ("create-account", Mode.UNDO),
        ("remove-everything", Mode.RUN),
    ],
)
def test_what_somebody_else_made_is_neither_changed_nor_deleted(
    rehearsal, make, key, mode
):
    rehearsal.finish("accept-licences")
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

    assert rehearsal.run("emergency-stop") == 1

    assert rehearsal.mac.state() == before


@pytest.mark.parametrize(
    "key", ["create-account", "remove-everything", "emergency-stop"]
)
@pytest.mark.parametrize("kind", ["/Users", "/Groups", "volume"])
def test_a_part_that_was_replaced_since_is_not_deleted(rehearsal, key, kind):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    if kind == "volume":
        rehearsal.mac.volumes.clear()
        foreign = rehearsal.mac.make_volume()
    else:
        foreign = "ID-of-another"
        rehearsal.mac.identities[f"{kind}/ci-vm"] = foreign

    assert (
        rehearsal.run(key, Mode.UNDO if key == "create-account" else Mode.RUN)
        == 1
    )

    assert foreign in {
        *rehearsal.mac.volumes,
        *rehearsal.mac.identities.values(),
    }


UNDOS = [
    ("create-account", Mode.UNDO),
    ("remove-everything", Mode.RUN),
    ("emergency-stop", Mode.RUN),
]


@pytest.mark.parametrize("mounted", [True, False])
@pytest.mark.parametrize(("key", "mode"), UNDOS)
def test_a_renamed_volume_is_still_found_and_deleted(
    rehearsal, key, mode, mounted
):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    rehearsal.mac.rename_the_volume("Holiday", mounted=mounted)

    assert rehearsal.run(key, mode) == 0, rehearsal.console.text

    assert rehearsal.mac.volumes == {}


@pytest.mark.parametrize("kind", ["/Users", "/Groups"])
@pytest.mark.parametrize(("key", "mode"), UNDOS[:2])
def test_a_renamed_account_or_group_is_refused_and_keeps_its_note(
    rehearsal, key, mode, kind
):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    identities = rehearsal.mac.identities
    identities[f"{kind}/holiday"] = identities.pop(f"{kind}/ci-vm")
    before = rehearsal.mac.state()

    assert rehearsal.run(key, mode) == 1

    assert "now has the name holiday" in rehearsal.console.text
    assert rehearsal.mac.state() == before
    assert rehearsal.notes.read("create-account")


def test_a_volume_is_deleted_by_its_identity(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    [ours] = rehearsal.mac.volumes
    other = rehearsal.mac.make_volume(mounted=False)

    rehearsal.run("create-account", Mode.UNDO)

    [deleted] = [w for w in rehearsal.mac.commands if "deleteVolume" in w]
    assert deleted[-1] == ours
    assert other in rehearsal.mac.volumes


def test_a_volume_that_appears_after_the_first_look_is_not_deleted(rehearsal):
    rehearsal.finish("accept-licences", "create-account")

    def replace():
        rehearsal.mac.volumes.clear()
        rehearsal.mac.make_volume()

    rehearsal.mac.while_running["removeexclusion"] = replace

    assert rehearsal.run("create-account", Mode.UNDO) == 1
    assert len(rehearsal.mac.volumes) == 1


def test_an_account_that_was_replaced_after_the_first_look_stays(rehearsal):
    rehearsal.finish("accept-licences", "create-account")

    def replace():
        rehearsal.mac.identities["/Users/ci-vm"] = "ID-of-another"

    rehearsal.mac.while_running["deleteVolume"] = replace

    assert rehearsal.run("create-account", Mode.UNDO) == 1
    assert "ci-vm" in rehearsal.mac.users


def test_the_own_volume_that_is_not_mounted_is_used_again(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.unmount()
    assert rehearsal.run("create-account", Mode.CHECK) == 1

    rehearsal.finish("create-account")

    assert len(rehearsal.mac.volumes) == 1


def test_the_own_volume_that_is_not_mounted_is_deleted_by_the_undo(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.unmount()

    assert rehearsal.run("create-account", Mode.UNDO) == 0, (
        rehearsal.console.text
    )

    assert rehearsal.mac.volumes == {}


@pytest.mark.parametrize("tool", ["dscl . -list", "apfs list"])
def test_a_list_that_cannot_be_read_is_not_an_empty_one(rehearsal, tool):
    rehearsal.finish("accept-licences")
    rehearsal.mac.failing = tool

    assert rehearsal.run("create-account") == 1

    assert rehearsal.mac.changes == []
    assert "cannot be read" in rehearsal.console.text


@pytest.mark.parametrize("part", ["dseditgroup -o create", "-addUser"])
def test_a_stop_during_a_creation_still_notes_what_was_made(rehearsal, part):
    rehearsal.finish("accept-licences")
    carry_out = rehearsal.mac.run

    def stopped(words, given=None):
        worked = carry_out(words, given)
        if part in " ".join(words):
            raise KeyboardInterrupt
        return worked

    rehearsal.mac.run = stopped
    assert rehearsal.run("create-account") == 1
    rehearsal.mac.run = carry_out

    assert rehearsal.run("create-account", Mode.UNDO) == 0, (
        rehearsal.console.text
    )
    assert "ci-vm" not in {*rehearsal.mac.users, *rehearsal.mac.groups}


def test_the_account_stays_while_a_program_with_roots_right_is_there(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")

    assert rehearsal.run("create-account", Mode.UNDO) == 1

    assert "ci-vm" in rehearsal.mac.users
    assert "mac-vm:install-programs --undo" in rehearsal.console.text


FOLDERS = ["/opt/ci-vm", "/opt/ci-vm-old", "/opt/ci-vm-leaving"]


@pytest.mark.parametrize(
    ("key", "mode", "folder"),
    [
        *(("create-account", Mode.UNDO, folder) for folder in FOLDERS),
        ("install-programs", Mode.UNDO, "/opt/ci-vm"),
        ("install-programs", Mode.UNDO, "/opt/ci-vm-install"),
        ("install-programs", Mode.RUN, "/opt/ci-vm-install"),
        *(("remove-everything", Mode.RUN, folder) for folder in FOLDERS),
        ("remove-everything", Mode.RUN, "/opt/ci-vm-install"),
        ("upgrade-programs", Mode.RUN, "/opt/ci-vm"),
        ("upgrade-programs", Mode.RUN, "/opt/ci-vm-leaving"),
    ],
)
def test_a_folder_that_somebody_else_made_is_left_alone(
    rehearsal, key, mode, folder
):
    rehearsal.finish("accept-licences", "create-account")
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
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    rehearsal.mac.add(f"{folder}", "")
    rehearsal.mac.add(f"{folder}/letters", "to a friend")

    assert rehearsal.run("emergency-stop") == 1

    assert rehearsal.mac.exists(f"{folder}/letters")
    assert rehearsal.mac.volumes == {}
    assert "ci-vm" not in rehearsal.mac.users


@pytest.mark.parametrize(
    ("key", "mode"),
    [
        ("install-programs", Mode.UNDO),
        ("remove-everything", Mode.RUN),
        ("emergency-stop", Mode.RUN),
    ],
)
def test_a_deletion_of_the_programs_that_stopped_halfway_goes_on(
    rehearsal, key, mode
):
    rehearsal.finish("accept-licences", "create-account", "install-programs")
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
    notes.write("create-account", {"volume": "ID-1"})
    done = []

    def sync(file):
        done.append("synced")

    def fail(old, new):
        done.append("renamed")
        raise OSError("the power is gone")

    monkeypatch.setattr(os, "fsync", sync)
    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError, match="power"):
        notes.write("decide", {"answer": "yes"})

    assert done == ["synced", "renamed"]
    assert Notes(notes.path).read("create-account") == {"volume": "ID-1"}


DELETIONS = [
    ("create-account", Mode.UNDO, ["deleteVolume", "-deleteUser", "-o delete"]),
    ("install-programs", Mode.UNDO, ["rm -rf /opt/ci-vm"]),
    (
        "remove-everything",
        Mode.RUN,
        ["deleteVolume", "-deleteUser", "-o delete", "rm -rf /opt/ci-vm"],
    ),
    (
        "emergency-stop",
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
    rehearsal.finish(
        *(IN_ORDER[:2] if key == "create-account" else IN_ORDER[:5])
    )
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

    assert rehearsal.run("install-programs") == 1

    assert rehearsal.mac.state() == before
    assert "mac-vm:install-programs --undo" in rehearsal.console.text


def test_a_folder_of_the_programs_name_that_is_not_ours_stays(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.add("/opt/ci-vm", owner="root:wheel")

    assert rehearsal.run("install-programs") == 1

    assert "--undo" not in rehearsal.console.text.partition("It failed")[2]


def test_everything_gets_its_owner_where_only_root_can_look(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    begun = len(rehearsal.mac.commands)
    rehearsal.finish("install-programs")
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


@pytest.mark.parametrize("key", ["install-programs", "upgrade-programs"])
def test_root_deletes_the_vm_accounts_folder_only_after_its_sign_out(
    rehearsal, key
):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.keeper = False
    if key == "upgrade-programs":
        assert rehearsal.run(key) == 0
        rehearsal.finish("install-programs")
    rehearsal.mac.processes = {"a hostile program"}

    assert rehearsal.run(key, Mode.UNDO) == 1

    assert rehearsal.mac.exists("/opt/ci-vm")


def test_programs_that_cannot_be_looked_through_are_not_guarded(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")
    rehearsal.mac.failing = "/usr/bin/find"

    assert rehearsal.run("install-programs", Mode.CHECK) == 1


def test_a_stop_in_the_last_deletion_never_brings_a_broken_program_back(
    rehearsal,
):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.work.keeper = False
    rehearsal.run("upgrade-programs")
    rehearsal.work.version = lambda: {"commit": "d" * 40, "image": "j" * 64}
    rehearsal.finish(
        "install-programs", "make-base-image", "make-job-image", "test-walls"
    )
    rehearsal.mac.failing = "rm -rf"
    assert rehearsal.run("upgrade-programs") == 1
    rehearsal.mac.failing = None

    assert rehearsal.run("upgrade-programs", Mode.UNDO) == 0, (
        rehearsal.console.text
    )
    assert rehearsal.mac.exists("/opt/ci-vm/bin/softnet")
    assert rehearsal.run("upgrade-programs") == 0
    assert not [path for path in rehearsal.mac.files if "/ci-vm-" in path]


def test_an_address_that_was_there_before_survives_the_undo(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.aliases.add("10.213.77.1")
    rehearsal.run("test-walls")

    assert rehearsal.run("test-walls", Mode.UNDO) == 0

    assert rehearsal.mac.aliases == {"10.213.77.1"}


def test_the_undo_removes_the_addresses_that_a_crash_left(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.failing = "-alias"
    rehearsal.run("test-walls")
    rehearsal.mac.failing = None
    assert len(rehearsal.mac.aliases) == 11

    assert rehearsal.run("test-walls", Mode.UNDO) == 0, rehearsal.console.text

    assert rehearsal.mac.aliases == set()


def test_an_unexpected_error_still_runs_the_closing_commands(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    def broken(*given):
        raise RuntimeError("nobody expected this")

    rehearsal.work.try_the_walls = broken

    assert rehearsal.run("test-walls") == 1

    assert rehearsal.mac.aliases == set()
    assert rehearsal.mac.commands[-1] == (SUDO, "-k")
    assert "nobody expected this" in rehearsal.console.text


def test_a_closed_terminal_still_runs_the_closing_commands(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])

    def closed(*given):
        raise ClosedFromOutside

    rehearsal.work.try_the_walls = closed

    assert rehearsal.run("test-walls") == 1

    assert rehearsal.mac.aliases == set()
    assert rehearsal.mac.commands[-1] == (SUDO, "-k")


def test_a_refused_machine_does_not_ask_for_the_restart(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.refuses_a_vm = True

    assert rehearsal.run("test-walls") == 1

    assert "on battery" in rehearsal.console.text
    rehearsal.mac.boot = "2"
    assert rehearsal.run("test-walls") == 1
    assert "after the restart" not in rehearsal.work.done
    assert rehearsal.run("test-walls", Mode.CHECK) == 1


def test_the_look_after_the_restart_names_the_machine_before_it(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])

    assert rehearsal.work.held == "test-1"


def test_a_machine_that_ended_before_the_restart_proves_nothing(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.hold_a_vm_until_the_restart = lambda note: note("test-1")

    assert rehearsal.run("test-walls") == 1
    rehearsal.mac.boot = "2"

    assert rehearsal.run("test-walls") == 1
    assert "after the restart" not in rehearsal.work.done


def test_a_mac_that_does_not_say_when_it_started_was_not_restarted(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.run("test-walls")
    rehearsal.mac.boot = ""

    assert rehearsal.run("test-walls") == 1
    assert "after the restart" not in rehearsal.work.done


ODD = {"DHCPLeaseTimeSecs": -1, "dhcp_ignore_client_identifier": True}


@pytest.mark.parametrize("key", ["remove-everything", "emergency-stop"])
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

    assert rehearsal.run("remove-everything") == 1


def _ready_for_the_escape(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.mac.add("/Volumes/ci-vm/log", "evidence", "ci-vm:ci-vm")
    rehearsal.mac.online = False


def test_the_escape_kills_until_nothing_is_left(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"one that starts itself again"}
    rehearsal.mac.kills_needed = 4

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text

    assert _everything(rehearsal) == []


def test_the_escape_takes_the_timed_programs_away_before_it_kills(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.run("emergency-stop")

    tools = [w[1] for w in rehearsal.mac.commands if w[0] == SUDO]
    assert tools.index("/usr/bin/crontab") < tools.index("/usr/bin/pkill")


def test_the_escape_does_not_wait_for_an_answer_about_timed_programs(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.timed_programs = True

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text

    assert not rehearsal.mac.timed_programs
    assert rehearsal.mac.unanswered_questions == 0


def test_a_program_that_cannot_be_ended_stops_the_escape_with_advice(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"one that never ends"}
    rehearsal.mac.kills_needed = 10**6

    assert rehearsal.run("emergency-stop") == 1

    assert "restart the Mac" in rehearsal.console.text
    assert "--undo" not in rehearsal.console.text.partition("It failed")[2]


@pytest.mark.parametrize("failing", ["/usr/bin/find", "deleteVolume"])
def test_a_failure_does_not_keep_the_escape_from_the_account(
    rehearsal, failing
):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.failing = failing

    rehearsal.run("emergency-stop")

    assert "ci-vm" not in rehearsal.mac.users
    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert "did not work" in rehearsal.console.text


@pytest.mark.parametrize("answer", [True, False])
def test_the_only_evidence_is_not_deleted_without_a_yes(rehearsal, answer):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.failing = "/bin/cp"
    rehearsal.console.answers["only evidence"] = answer

    assert rehearsal.run("emergency-stop") == (0 if answer else 1)

    assert bool(rehearsal.mac.volumes) is not answer
    assert "log is in /var/root" not in "".join(rehearsal.console.asked)


def test_the_log_of_an_unmounted_volume_is_kept_too(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.unmount()

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text

    assert rehearsal.mac.files[COPIED_LOG].content == "evidence"


def test_a_network_of_version_6_alone_is_a_network(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.way_out_of_version_6 = "default  fe80::1%en0  UGcg  en0\n"

    assert rehearsal.run("emergency-stop") == 1
    assert "ci-vm" in rehearsal.mac.users


def test_a_socket_that_a_dead_keeper_left_is_no_keeper(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    rehearsal.work.keeper = False

    assert rehearsal.mac.exists("/opt/ci-vm/run/keeper.sock")
    assert rehearsal.run("make-job-image", Mode.CHECK) == 1


def test_the_account_step_says_first_that_it_needs_full_disk_access(rehearsal):
    rehearsal.finish("accept-licences")
    rehearsal.console.answers["Shall this start"] = False

    rehearsal.run("create-account")

    assert "Full Disk Access" in rehearsal.console.text
    assert rehearsal.mac.changes == []


def test_a_terminal_without_full_disk_access_changes_nothing(rehearsal):
    rehearsal.finish("accept-licences")
    rehearsal.mac.has_full_disk_access = False

    assert rehearsal.run("create-account") == 1

    assert rehearsal.mac.changes == []
    assert "System Settings, Privacy & Security" in rehearsal.console.text
    rehearsal.mac.has_full_disk_access = True
    assert rehearsal.run("create-account") == 0, rehearsal.console.text


@pytest.mark.parametrize("answer", [True, False])
def test_an_access_that_cannot_be_looked_up_is_asked_about(rehearsal, answer):
    rehearsal.finish("accept-licences")
    del rehearsal.mac.files[BACKUP_SETTINGS]
    rehearsal.console.answers["Full Disk Access"] = answer

    assert rehearsal.run("create-account") == (0 if answer else 1)

    assert bool(rehearsal.mac.changes) is answer


def test_the_account_step_goes_on_after_its_last_command_failed(rehearsal):
    rehearsal.finish("accept-licences")
    rehearsal.mac.failing = "tmutil addexclusion"
    assert rehearsal.run("create-account") == 1
    rehearsal.mac.failing = None
    made = {*rehearsal.mac.volumes, *rehearsal.mac.identities.values()}

    assert rehearsal.run("create-account") == 0, rehearsal.console.text

    assert made == {*rehearsal.mac.volumes, *rehearsal.mac.identities.values()}


def test_an_exclusion_that_macos_reports_by_itself_is_written_all_the_same(
    rehearsal,
):
    rehearsal.finish("accept-licences")
    rehearsal.mac.excluded.add("/Volumes/ci-vm")
    rehearsal.mac.has_full_disk_access = False
    assert rehearsal.run("create-account") == 1
    assert rehearsal.mac.changes == []
    rehearsal.mac.has_full_disk_access = True

    rehearsal.finish("create-account")

    assert [w for w in rehearsal.mac.commands if "addexclusion" in w]


@pytest.mark.parametrize("ends_by", ["a failure", "an undo"])
def test_the_word_on_taking_access_back_comes_at_every_end(rehearsal, ends_by):
    rehearsal.finish("accept-licences")
    if ends_by == "a failure":
        rehearsal.mac.tmutil_refuses = True
        assert rehearsal.run("create-account") == 1
    else:
        rehearsal.finish("create-account")
        assert rehearsal.run("create-account", Mode.UNDO) == 0

    assert "take it back" in rehearsal.console.text


def test_the_account_step_ends_with_a_word_on_taking_access_back(rehearsal):
    rehearsal.finish("accept-licences", "create-account")

    said = rehearsal.console.lines
    assert "take it back" in "".join(said[-3:])


@pytest.mark.parametrize(
    ("key", "mode"),
    [("create-account", Mode.UNDO), ("remove-everything", Mode.RUN)],
)
def test_a_deletion_goes_on_without_full_disk_access(rehearsal, key, mode):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.has_full_disk_access = False

    assert rehearsal.run(key, mode) == 0, rehearsal.console.text
    assert rehearsal.mac.volumes == {}


def test_the_question_about_the_sums_says_where_each_one_is(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")

    [question] = [q for q in rehearsal.console.asked if "four sums" in q]
    assert "tasks/mac_vm/pins.toml" in question
    assert "pull request" in question
    page = "https://github.com/atomicinnovation/accelerator"
    text = rehearsal.console.text
    assert f"{page}/blob/{'c' * 40}/tasks/mac_vm/pins.toml" in text
    assert f"{page}/commit/{'c' * 40}" in text
    for name in ("tart", "softnet", "python", "program"):
        assert f"{SUMS[name]}  {name}" in text
    for name in ("tart", "softnet", "python"):
        assert pinned(name).published_in in text
    assert "answer no" in text


def test_the_base_waits_for_a_return_that_starts_the_download(rehearsal):
    rehearsal.finish(
        "accept-licences",
        "create-account",
        "install-programs",
        "make-base-image",
    )

    [clicks] = [q for q in rehearsal.console.asked if "xcode-select" in q]
    assert "when this is done" not in clicks
    assert "Press Return to start the download" in clicks


def test_no_prompt_asks_for_a_work_that_there_is_not(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")
    rehearsal.run("upgrade-programs", Mode.PRINT)
    for key in ("remove-everything", "emergency-stop"):
        rehearsal.run(key, Mode.UNDO)
        assert "when this is done" not in rehearsal.console.asked[-1]


def test_the_base_names_the_setting_of_softnet_and_its_removal(rehearsal):
    rehearsal.run("make-base-image", Mode.PRINT)

    text = rehearsal.console.text
    assert "nothing else" not in text
    assert "lease time" in text
    assert "mise run mac-vm:remove-everything" in text


@pytest.mark.parametrize("version", ["26.7.5", "26.7.10", "26.8"])
def test_the_base_is_made_on_the_planned_macos_or_a_later_minor_one(
    rehearsal, version
):
    rehearsal.finish("accept-licences", "create-account", "install-programs")
    rehearsal.mac.macos = version

    assert rehearsal.run("make-base-image") == 0, rehearsal.console.text


@pytest.mark.parametrize(
    ("version", "advice"),
    [
        ("26.7.4", "Software Update"),
        ("26.6", "Software Update"),
        ("15.7", "Software Update"),
        ("27.0", "no network"),
        ("", "cannot be read"),
        ("twenty", "cannot be read"),
    ],
)
def test_the_base_is_not_begun_on_another_macos(rehearsal, version, advice):
    rehearsal.finish("accept-licences", "create-account", "install-programs")
    rehearsal.mac.macos = version
    rehearsal.work.has_a_finished_base = True
    before = rehearsal.mac.state()

    assert rehearsal.run("make-base-image") == 1

    assert advice in rehearsal.console.text
    assert rehearsal.mac.state() == before


def _overview_line(rehearsal, key):
    return next(
        line
        for line in overview(rehearsal.desk).splitlines()
        if step_named(key).command in line
    )


def test_a_no_is_shown_as_a_no_and_completes_nothing(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["Do the walls hold"] = "no"
    rehearsal.finish("decide")

    assert "Done" not in rehearsal.console.text
    assert not step_named("decide").is_complete(rehearsal.desk)
    assert rehearsal.run("decide", Mode.CHECK) == 1
    assert "[no]" in _overview_line(rehearsal, "decide")
    last = overview(rehearsal.desk).splitlines()[-1]
    assert last.startswith("Next: nothing")
    assert "no" in last
    assert "mise run mac-vm:remove-everything" in last


def test_a_yes_is_shown_as_a_yes(rehearsal):
    rehearsal.finish(*IN_ORDER)

    assert step_named("decide").is_complete(rehearsal.desk)
    assert "[yes]" in _overview_line(rehearsal, "decide")


def test_a_no_can_become_a_yes_only_by_a_new_answer(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["Do the walls hold"] = "no"
    rehearsal.finish("decide")
    del rehearsal.console.answers["Do the walls hold"]

    rehearsal.finish("decide")

    assert [q for q in rehearsal.console.asked if "Do the walls hold" in q]
    assert step_named("decide").is_complete(rehearsal.desk)


@pytest.mark.parametrize("note", [{"answer": "maybe"}, {"date": "today"}])
def test_an_answer_that_is_not_a_yes_completes_nothing(rehearsal, note):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.notes.write("decide", note)

    assert not step_named("decide").is_complete(rehearsal.desk)


def _note_another_volume(rehearsal, **properties):
    identity = rehearsal.mac.make_volume("Photos")
    for name, value in properties.items():
        setattr(rehearsal.mac.volumes[identity], name, value)
    noted = rehearsal.notes.read("create-account")
    rehearsal.notes.write("create-account", {**noted, "volume": identity})
    return identity


NEVER_DELETED = [
    *({"roles": (role,)} for role in ("System", "Data", "Preboot")),
    *({"roles": (role,)} for role in ("Recovery", "VM", "Backup")),
    {"group": "GROUP-1"},
    {"device": "disk3s5"},
    {"container": "disk9"},
]


@pytest.mark.parametrize("properties", NEVER_DELETED)
@pytest.mark.parametrize(("key", "mode"), UNDOS)
def test_a_changed_note_never_deletes_a_volume_that_the_mac_needs(
    rehearsal, key, mode, properties
):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    needed = _note_another_volume(rehearsal, **properties)

    assert rehearsal.run(key, mode) == 1

    assert needed in rehearsal.mac.volumes
    assert "is never deleted" in rehearsal.console.text
    assert not [w for w in rehearsal.mac.commands if "deleteVolume" in w]


@pytest.mark.parametrize("properties", NEVER_DELETED)
@pytest.mark.parametrize(
    ("key", "mode"),
    [("create-account", Mode.UNDO), ("remove-everything", Mode.RUN)],
)
def test_such_a_volume_stops_a_deletion_before_its_first_change(
    rehearsal, key, mode, properties
):
    rehearsal.finish("accept-licences", "create-account")
    _note_another_volume(rehearsal, **properties)
    rehearsal.mac.variables = {"ACCELERATOR_MAC_VM_UNTIL"}
    rehearsal.mac.processes = {"a program of ci-vm"}
    before = rehearsal.mac.state()

    assert rehearsal.run(key, mode) == 1

    if key == "remove-everything":
        assert rehearsal.mac.variables == set()
        rehearsal.mac.variables = {"ACCELERATOR_MAC_VM_UNTIL"}
    assert rehearsal.mac.state() == before
    assert not [q for q in rehearsal.console.asked if "Sign the account" in q]
    assert "delete the volume ci-vm by hand" in rehearsal.console.text


def test_a_note_that_changes_during_the_sign_out_is_judged_again(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.processes = {"a program of ci-vm"}

    def signed_out():
        rehearsal.mac.processes = set()
        _note_another_volume(rehearsal, roles=("Data",))

    rehearsal.console.answers["Sign the account"] = signed_out

    assert rehearsal.run("create-account", Mode.UNDO) == 1

    assert "is never deleted" in rehearsal.console.text
    assert len(rehearsal.mac.volumes) == 2


def _mounts_or_copies(rehearsal):
    return [
        words
        for words in rehearsal.mac.commands
        if words[:3] == (SUDO, "/usr/sbin/diskutil", "mount")
        or words[:2] == (SUDO, "/bin/cp")
    ]


def test_the_escape_ends_after_the_right_volume_was_deleted_by_hand(rehearsal):
    _ready_for_the_escape(rehearsal)
    needed = _note_another_volume(rehearsal, roles=("Data",))
    assert rehearsal.run("emergency-stop") == 1
    for identity in [*rehearsal.mac.volumes]:
        if identity != needed:
            del rehearsal.mac.volumes[identity]

    assert rehearsal.run("emergency-stop", Mode.CHECK) == 0

    assert [*rehearsal.mac.volumes] == [needed]


def test_the_escape_goes_on_beside_a_volume_that_it_may_not_delete(rehearsal):
    _ready_for_the_escape(rehearsal)
    done = len(_mounts_or_copies(rehearsal))
    _note_another_volume(rehearsal, roles=("Data",))

    assert rehearsal.run("emergency-stop") == 1

    assert len(rehearsal.mac.volumes) == 2
    assert "delete it by hand" in rehearsal.console.text
    [copied] = _mounts_or_copies(rehearsal)[done:]
    assert copied[2:4] == ("-R", "/Volumes/ci-vm/log")
    assert "ci-vm" not in rehearsal.mac.users
    assert not rehearsal.mac.exists("/opt/ci-vm")


@pytest.mark.parametrize("tool", ["/usr/bin/stat -L -f %Sd", "info -plist /"])
def test_a_volume_that_cannot_be_judged_is_not_deleted(rehearsal, tool):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.failing = tool

    assert rehearsal.run("create-account", Mode.UNDO) == 1

    assert len(rehearsal.mac.volumes) == 1
    assert "cannot be read" in rehearsal.console.text


@pytest.mark.parametrize(("key", "mode"), UNDOS)
def test_a_volume_is_shown_before_it_is_deleted(rehearsal, key, mode):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    [identity] = rehearsal.mac.volumes

    rehearsal.run(key, mode)

    text = rehearsal.console.text.partition("deleteVolume")[0]
    for fact in ("ci-vm", identity, "150.0 GB", "61.5 GB", "/Volumes/ci-vm"):
        assert fact in text, fact


@pytest.mark.parametrize("typed", ["", "yes", "ci-v", "CI-VM"])
@pytest.mark.parametrize(
    ("key", "mode"),
    [("create-account", Mode.UNDO), ("remove-everything", Mode.RUN)],
)
def test_only_the_volumes_own_name_deletes_it(rehearsal, key, mode, typed):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.console.answers["Type the name"] = typed

    assert rehearsal.run(key, mode) == 1

    assert len(rehearsal.mac.volumes) == 1
    assert "ci-vm" in rehearsal.mac.users
    del rehearsal.console.answers["Type the name"]
    assert rehearsal.run(key, mode) == 0, rehearsal.console.text


def test_a_volume_with_another_name_is_deleted_by_that_name_with_a_warning(
    rehearsal,
):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.rename_the_volume("Holiday")
    rehearsal.console.answers["Type the name"] = "Holiday"

    assert rehearsal.run("create-account", Mode.UNDO) == 0, (
        rehearsal.console.text
    )

    assert "These steps named it ci-vm" in rehearsal.console.text


def test_an_accent_in_a_name_may_be_typed_in_either_form(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.rename_the_volume("Cafe\u0301")
    rehearsal.console.answers["Type the name"] = "Caf\u00e9"

    assert rehearsal.run("create-account", Mode.UNDO) == 0, (
        rehearsal.console.text
    )


def test_a_volume_without_a_name_is_named_by_its_identity(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    [(identity, volume)] = rehearsal.mac.volumes.items()
    rehearsal.mac.unmount()
    volume.name = " "
    rehearsal.console.answers["Type the"] = ""
    assert rehearsal.run("create-account", Mode.UNDO) == 1

    rehearsal.console.answers["Type the"] = identity

    assert rehearsal.run("create-account", Mode.UNDO) == 0, (
        rehearsal.console.text
    )


@pytest.mark.parametrize(
    ("key", "mode", "question"),
    [
        ("create-account", Mode.UNDO, "Type the name"),
        ("emergency-stop", Mode.RUN, "Delete"),
    ],
)
def test_a_note_that_changes_after_the_answer_deletes_no_other_volume(
    rehearsal, key, mode, question
):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    others = []

    def answer():
        others.append(_note_another_volume(rehearsal))
        return True if question == "Delete" else "ci-vm"

    rehearsal.console.answers[question] = answer

    assert rehearsal.run(key, mode) == 1

    assert list(rehearsal.mac.volumes) == others


def test_the_escape_asks_one_short_question_about_the_volume(rehearsal):
    _ready_for_the_escape(rehearsal)

    assert rehearsal.run("emergency-stop") == 0, rehearsal.console.text

    [question] = [
        q for q in rehearsal.console.asked if q.startswith("Delete the volume")
    ]
    assert "ci-vm" in question
    assert len(question) < 80


def test_a_no_keeps_the_volume_and_the_escape_goes_on(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.unmount()
    done = len(_mounts_or_copies(rehearsal))
    rehearsal.console.answers["Delete"] = False

    assert rehearsal.run("emergency-stop") == 1

    assert len(rehearsal.mac.volumes) == 1
    assert "ci-vm" not in rehearsal.mac.users
    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert "the volume is gone" in rehearsal.console.text
    assert "The volume stays, with its log" in rehearsal.console.text
    assert len(_mounts_or_copies(rehearsal)) == done


def test_a_switch_that_cannot_be_read_is_not_taken_for_a_missing_one(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.variables = {"ACCELERATOR_MAC_VM_UNTIL"}
    rehearsal.mac.failing = "gh variable list"
    before = rehearsal.mac.state()

    assert rehearsal.run("remove-everything") == 1

    assert rehearsal.mac.state() == before
    assert "gh auth status" in rehearsal.console.text


def test_an_unreadable_volume_does_not_stop_the_escape(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.failing = "info -plist ID-"

    assert rehearsal.run("emergency-stop") == 1

    assert len(rehearsal.mac.volumes) == 1
    assert "ci-vm" not in rehearsal.mac.users


def test_each_step_says_which_one_of_how_many_it_is(rehearsal):
    rehearsal.run("install-programs", Mode.PRINT)

    assert rehearsal.console.lines[0] == "Step 3 of 7: install the programs"
    text = overview(rehearsal.desk)
    for number, key in enumerate(IN_ORDER, start=1):
        step = step_named(key)
        assert f"step {number} of 7: {step.title} " in text
        assert step.command in text


@pytest.mark.parametrize("key", [*IN_ORDER, *OTHERS])
def test_no_text_of_a_step_speaks_in_numbers_of_the_plan(rehearsal, key):
    for mode in (Mode.PRINT, Mode.CHECK):
        rehearsal.run(key, mode)
        found = re.search(r"\b[uU]\d+\b", rehearsal.console.text)
        assert found is None, found
    assert re.search(r"\b[uU]\d+\b", overview(rehearsal.desk)) is None


def test_a_step_that_waits_names_the_one_before_it(rehearsal):
    rehearsal.run("create-account")

    text = rehearsal.console.text
    assert "Step 1 of 7: accept the licences" in text
    assert "mise run mac-vm:accept-licences" in text


def test_a_step_of_any_time_has_no_number(rehearsal):
    rehearsal.run("remove-everything", Mode.PRINT)

    assert "of 7" not in rehearsal.console.lines[0]


@pytest.mark.parametrize("key", ["create-account", "emergency-stop"])
def test_another_name_than_the_given_one_is_pointed_out(rehearsal, key):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    rehearsal.mac.rename_the_volume("Holiday")

    rehearsal.run(key, Mode.UNDO if key == "create-account" else Mode.RUN)

    assert "These steps named it ci-vm" in rehearsal.console.text


@pytest.mark.parametrize(
    "missing", ["APFSVolumeGroupID", "APFSContainerReference"]
)
def test_a_start_up_disk_that_is_half_told_deletes_nothing(rehearsal, missing):
    rehearsal.finish("accept-licences", "create-account")
    del rehearsal.mac.start_up_info[missing]

    assert rehearsal.run("create-account", Mode.UNDO) == 1

    assert "cannot be read" in rehearsal.console.text
    assert len(rehearsal.mac.volumes) == 1


def test_a_volume_that_diskutil_gives_no_facts_about_is_kept(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.unknown_to_info = {*rehearsal.mac.volumes}

    assert rehearsal.run("create-account", Mode.UNDO) == 1

    assert "cannot be read" in rehearsal.console.text
    assert len(rehearsal.mac.volumes) == 1


def test_a_volume_without_a_limit_or_a_place_is_shown_as_such(rehearsal):
    rehearsal.finish("accept-licences", "create-account")
    [volume] = rehearsal.mac.volumes.values()
    rehearsal.mac.unmount()
    volume.limit = 0
    volume.name = "Photos\u202egpj"

    assert rehearsal.run("create-account", Mode.UNDO) == 0

    text = rehearsal.console.text
    assert "no limit but the disk's 1000.0 GB" in text
    assert "not mounted" in text
    assert "Photos?gpj" in text
    assert "\u202e" not in text


def test_a_yes_counts_only_for_the_program_that_was_judged(rehearsal):
    rehearsal.finish(*IN_ORDER)
    rehearsal.work.commit = "d" * 40

    assert not step_named("decide").is_complete(rehearsal.desk)
    assert "[open again]" in _overview_line(rehearsal, "decide")


def test_the_decision_says_where_the_table_of_the_walls_is(rehearsal):
    rehearsal.finish(*IN_ORDER)

    asked = "".join(rehearsal.console.asked)
    assert "~/.config/accelerator-mac-vm/walls.txt" in asked


def test_a_base_that_was_begun_is_not_announced_as_a_download(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")
    rehearsal.work.base_is_begun_already = True

    rehearsal.finish("make-base-image")

    [clicks] = [q for q in rehearsal.console.asked if "xcode-select" in q]
    assert "no download" in clicks
    assert "Press Return to open the window" in clicks
    assert "20 GB" not in clicks


def test_the_restart_is_asked_for_only_when_the_machine_is_ready(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    spoken = []

    def hold(note):
        spoken.append(rehearsal.console.text)
        note("test-1")
        spoken.append(rehearsal.console.text)
        raise ClosedFromOutside

    rehearsal.work.hold_a_vm_until_the_restart = hold
    rehearsal.run("test-walls")

    before, after = spoken
    assert "Do not restart yet" in before
    assert "restart the Mac now" not in before
    assert "restart the Mac now" in after


def test_a_finished_step_names_the_next_one_and_its_account(rehearsal):
    rehearsal.finish("accept-licences", "create-account", "install-programs")

    assert rehearsal.console.lines[-1] == (
        "Next: step 4 of 7: make the base image. Run "
        "/opt/ci-vm/make-base-image in the account ci-vm (choose it in the "
        "user menu)."
    )


def test_the_undo_names_its_command_as_it_is_typed(rehearsal):
    rehearsal.finish("accept-licences")
    rehearsal.run("accept-licences", Mode.UNDO)

    assert rehearsal.console.lines[:2] == [
        "This takes back step 1 of 7: accept the licences.",
        "mise run mac-vm:accept-licences --undo forgets the noted yes",
    ]


@pytest.mark.parametrize("key", ["emergency-stop", "remove-everything"])
def test_what_cannot_be_undone_is_said_and_not_asked(rehearsal, key):
    assert rehearsal.run(key, Mode.UNDO) == 0

    assert "takes back" not in rehearsal.console.text
    assert not [q for q in rehearsal.console.asked if "Shall this" in q]


def test_the_overview_leads_to_the_end_of_an_upgrade(rehearsal):
    rehearsal.finish(*IN_ORDER)
    rehearsal.work.keeper = False
    rehearsal.run("upgrade-programs")
    assert "upgrade-programs [half done]" in overview(rehearsal.desk)
    rehearsal.work.commit = "d" * 40
    rehearsal.finish(*IN_ORDER[2:6])

    last = overview(rehearsal.desk).splitlines()[-1]
    assert last.startswith("Next: mise run mac-vm:upgrade-programs once more")

    assert rehearsal.run("upgrade-programs") == 0, rehearsal.console.text
    assert "half done" not in overview(rehearsal.desk)


@pytest.mark.parametrize("answer", [True, False])
def test_a_wrong_note_is_forgotten_by_the_program_after_a_yes(
    rehearsal, answer
):
    rehearsal.finish("accept-licences", "create-account")
    [ours] = rehearsal.mac.volumes
    needed = _note_another_volume(rehearsal, roles=("Data",))
    rehearsal.console.answers["forget this wrong note"] = answer

    assert rehearsal.run("create-account", Mode.UNDO) == 1

    noted = rehearsal.notes.read("create-account")
    assert ("volume" in noted) is not answer
    assert {"group", "account"} <= set(noted)
    assert {ours, needed} == set(rehearsal.mac.volumes)
    if answer:
        del rehearsal.mac.volumes[ours]
        assert rehearsal.run("create-account", Mode.UNDO) == 0
        assert [*rehearsal.mac.volumes] == [needed]


def test_a_no_about_an_old_program_does_not_hide_the_next_step(rehearsal):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["Do the walls hold"] = "no"
    rehearsal.finish("decide")
    rehearsal.work.keeper = False
    rehearsal.run("upgrade-programs")

    last = overview(rehearsal.desk).splitlines()[-1]
    assert last == "Next: mise run mac-vm:install-programs in your account"


def test_a_yes_for_no_program_completes_nothing(rehearsal):
    rehearsal.notes.write("decide", {"answer": "yes"})

    assert not step_named("decide").is_complete(rehearsal.desk)


def _forget_everything(rehearsal):
    rehearsal.notes.path.unlink()


def _forget_what_was_made(rehearsal):
    rehearsal.notes.forget("create-account")


def _forget_the_account(rehearsal):
    noted = rehearsal.notes.read("create-account")
    del noted["account"]
    rehearsal.notes.write("create-account", noted)


LOST = [_forget_everything, _forget_what_was_made, _forget_the_account]


@pytest.mark.parametrize("lose", LOST)
def test_the_escape_ends_the_programs_also_without_a_note(rehearsal, lose):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"a hostile program"}
    lose(rehearsal)

    assert rehearsal.run("emergency-stop") == 1

    assert rehearsal.mac.processes == set()
    assert rehearsal.mac.cannot_sign_in == {"ci-vm"}
    assert "ci-vm" in rehearsal.mac.users
    assert "/Users/ci-vm" in rehearsal.mac.files
    text = rehearsal.console.text
    assert "Ended: every program of the account ci-vm" in text
    assert "The account ci-vm stays" in text
    assert "System Settings, Users & Groups" in text
    assert "-enableuser" in text


@pytest.mark.parametrize("lose", LOST[:2])
def test_the_log_of_a_volume_without_a_note_is_copied_first(rehearsal, lose):
    _ready_for_the_escape(rehearsal)
    lose(rehearsal)

    assert rehearsal.run("emergency-stop") == 1

    assert rehearsal.mac.files[COPIED_LOG].content == "evidence"
    assert len(rehearsal.mac.volumes) == 1
    text = rehearsal.console.text
    assert text.index("The log is in /var/root") < text.index("Disk Utility")


@pytest.mark.parametrize("mounted", [True, False])
def test_a_log_that_was_not_copied_is_named_before_its_volume_may_go(
    rehearsal, mounted
):
    _ready_for_the_escape(rehearsal)
    _forget_what_was_made(rehearsal)
    if mounted:
        rehearsal.mac.failing = "/bin/cp"
    else:
        rehearsal.mac.unmount()

    assert rehearsal.run("emergency-stop") == 1

    assert not rehearsal.mac.exists(COPIED_LOG)
    [advice] = [
        line for line in rehearsal.console.lines if "Disk Utility" in line
    ]
    copying = "sudo cp -R /Volumes/ci-vm/log"
    assert advice.index(copying) < advice.index("delete it in Disk Utility")


def test_the_escape_deletes_what_is_noted_beside_an_unknown_account(rehearsal):
    _ready_for_the_escape(rehearsal)
    _forget_the_account(rehearsal)

    assert rehearsal.run("emergency-stop") == 1

    assert rehearsal.mac.volumes == {}
    assert not rehearsal.mac.exists("/opt/ci-vm")
    assert "ci-vm" not in rehearsal.mac.groups
    assert "ci-vm" in rehearsal.mac.users


@pytest.mark.parametrize("is_noted", [True, False])
def test_only_an_account_without_a_note_is_asked_about(rehearsal, is_noted):
    _ready_for_the_escape(rehearsal)
    if not is_noted:
        _forget_the_account(rehearsal)

    rehearsal.run("emergency-stop")

    asked = [q for q in rehearsal.console.asked if "no note" in q]
    assert len(asked) == (0 if is_noted else 1)
    assert all(len(question) < 120 for question in asked)


def test_a_no_to_the_end_of_an_unknown_accounts_programs_ends_nothing(
    rehearsal,
):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"somebody's work"}
    _forget_what_was_made(rehearsal)
    rehearsal.console.answers["no note"] = False
    before = rehearsal.mac.state()

    assert rehearsal.run("emergency-stop") == 1

    assert rehearsal.mac.processes == {"somebody's work"}
    assert rehearsal.mac.cannot_sign_in == set()
    assert rehearsal.mac.state() == before
    assert "no program was ended" in rehearsal.console.text


def test_the_timed_programs_of_an_unknown_account_are_not_deleted(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.timed_programs = True
    _forget_the_account(rehearsal)

    rehearsal.run("emergency-stop")

    assert rehearsal.mac.timed_programs
    assert "crontab -u ci-vm -r" in rehearsal.console.text


def test_the_programs_are_ended_before_any_note_is_compared(rehearsal):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"a hostile program"}
    rehearsal.mac.failing = "dscl . -list"

    rehearsal.run("emergency-stop")

    assert rehearsal.mac.processes == set()


def test_a_changed_note_never_ends_the_programs_of_another_account(rehearsal):
    _ready_for_the_escape(rehearsal)
    noted = rehearsal.notes.read("create-account")
    own = rehearsal.mac.identities["/Users/tester"]
    rehearsal.notes.write("create-account", {**noted, "account": own})

    rehearsal.run("emergency-stop")

    for words in rehearsal.mac.commands:
        if "pkill" in words[1] or "pwpolicy" in words[1]:
            assert "tester" not in words
    assert "tester" in rehearsal.mac.users


@pytest.mark.parametrize("kind", ["/Users", "/Groups"])
def test_a_renamed_account_or_group_does_not_stop_the_escape(rehearsal, kind):
    _ready_for_the_escape(rehearsal)
    identities = rehearsal.mac.identities
    identities[f"{kind}/holiday"] = identities.pop(f"{kind}/ci-vm")

    assert rehearsal.run("emergency-stop") == 1

    assert f"{kind}/holiday" in identities
    assert rehearsal.mac.volumes == {}
    assert "now has the name holiday" in rehearsal.console.text


def test_the_escape_says_when_nothing_stays(rehearsal):
    _ready_for_the_escape(rehearsal)

    assert rehearsal.run("emergency-stop") == 0

    assert "Nothing of these steps stays" in rehearsal.console.text


def test_the_removal_ends_the_service_before_it_compares_the_notes(rehearsal):
    rehearsal.finish(*IN_ORDER[:5])
    _forget_what_was_made(rehearsal)
    rehearsal.mac.variables = {"ACCELERATOR_MAC_VM_UNTIL"}
    rehearsal.console.answers["make-job-image --undo"] = (
        rehearsal.work.remove_the_keeper
    )

    assert rehearsal.run("remove-everything") == 1

    assert rehearsal.mac.variables == set()
    assert not rehearsal.work.keeper
    assert "ci-vm" in rehearsal.mac.users
    assert len(rehearsal.mac.volumes) == 1


def _with_another_image(rehearsal):
    rehearsal.work.image = "j" * 64


def _with_newer_walls_that_failed(rehearsal):
    assert rehearsal.run("test-walls", Mode.UNDO) == 0
    rehearsal.work.holds = False
    assert rehearsal.run("test-walls") == 1


def _with_newer_walls_that_hold(rehearsal):
    assert rehearsal.run("test-walls", Mode.UNDO) == 0
    rehearsal.finish("test-walls")


def _with_walls_that_were_forgotten(rehearsal):
    assert rehearsal.run("test-walls", Mode.UNDO) == 0


@pytest.mark.parametrize("answer", ["yes", "no"])
@pytest.mark.parametrize(
    "change",
    [
        _with_another_image,
        _with_newer_walls_that_failed,
        _with_newer_walls_that_hold,
        _with_walls_that_were_forgotten,
    ],
)
def test_an_answer_counts_only_for_the_walls_that_were_judged(
    rehearsal, change, answer
):
    rehearsal.finish(*IN_ORDER[:6])
    rehearsal.console.answers["Do the walls hold"] = answer
    rehearsal.finish("decide")

    change(rehearsal)

    assert not step_named("decide").is_complete(rehearsal.desk)
    assert "[open again]" in _overview_line(rehearsal, "decide")
    assert "Next: nothing" not in overview(rehearsal.desk)


def test_the_programs_step_says_that_it_needs_a_jj_workspace(rehearsal):
    rehearsal.run("install-programs", Mode.PRINT)

    assert "jj workspace" in rehearsal.console.text


WRONG = [("account", "/Users/tester"), ("group", "/Groups/staff")]


def _note_another(rehearsal, kind, path):
    noted = rehearsal.notes.read("create-account")
    identity = rehearsal.mac.identities[path]
    rehearsal.notes.write("create-account", {**noted, kind: identity})


@pytest.mark.parametrize(("kind", "path"), WRONG)
@pytest.mark.parametrize("has_a_namesake", [True, False])
def test_the_escape_forgets_a_note_about_something_of_the_person(
    rehearsal, kind, path, has_a_namesake
):
    _ready_for_the_escape(rehearsal)
    _note_another(rehearsal, kind, path)
    if not has_a_namesake:
        name = "/Users/ci-vm" if kind == "account" else "/Groups/ci-vm"
        del rehearsal.mac.identities[name]
        if kind == "account":
            del rehearsal.mac.users["ci-vm"]
            del rehearsal.mac.files["/Users/ci-vm"]
        else:
            del rehearsal.mac.groups["ci-vm"]

    ended = rehearsal.run("emergency-stop")

    assert ended == (1 if has_a_namesake else 0), rehearsal.console.text
    assert path in rehearsal.mac.identities
    assert kind not in rehearsal.notes.read("create-account")
    assert "name ci-vm back" not in rehearsal.console.text


@pytest.mark.parametrize(("kind", "path"), WRONG)
@pytest.mark.parametrize("answer", [True, False])
@pytest.mark.parametrize(("key", "mode"), UNDOS[:2])
def test_a_note_about_something_of_the_person_never_asks_for_a_new_name(
    rehearsal, kind, path, answer, key, mode
):
    rehearsal.finish("accept-licences", "create-account")
    _note_another(rehearsal, kind, path)
    rehearsal.console.answers["forget this wrong note"] = answer
    before = rehearsal.mac.state()

    assert rehearsal.run(key, mode) == 1

    assert rehearsal.mac.state() == before
    assert "name ci-vm back" not in rehearsal.console.text
    noted = rehearsal.notes.read("create-account")
    assert (kind in noted) is not answer


def test_the_escape_says_that_a_renamed_account_runs_on(rehearsal):
    _ready_for_the_escape(rehearsal)
    mac = rehearsal.mac
    mac.identities["/Users/holiday"] = mac.identities.pop("/Users/ci-vm")
    mac.users["holiday"] = mac.users.pop("ci-vm")

    assert rehearsal.run("emergency-stop") == 1

    text = rehearsal.console.text
    assert "programs were NOT ended" in text
    assert "Ended: nothing" in text
    assert not [w for w in mac.commands if "holiday" in w]


def test_a_list_that_cannot_be_read_does_not_hide_the_end_of_the_escape(
    rehearsal,
):
    _ready_for_the_escape(rehearsal)
    rehearsal.mac.processes = {"a hostile program"}
    rehearsal.mac.failing = "dscl . -list"

    assert rehearsal.run("emergency-stop") == 1

    assert [q for q in rehearsal.console.asked if "cannot be read" in q]
    text = rehearsal.console.text
    assert "Ended: every program of the account ci-vm" in text
    assert "whether the account ci-vm stays cannot be read" in text
    assert [q for q in rehearsal.console.asked if "Restart the Mac" in q]
    assert "ci-vm" in rehearsal.mac.users
    assert rehearsal.notes.read("create-account")


def test_a_home_folder_without_its_account_is_named(rehearsal):
    _ready_for_the_escape(rehearsal)
    del rehearsal.mac.users["ci-vm"]
    del rehearsal.mac.identities["/Users/ci-vm"]

    assert rehearsal.run("emergency-stop") == 1

    assert "/Users/ci-vm stays" in rehearsal.console.text
    assert "Nothing of these steps stays" not in rehearsal.console.text


@pytest.mark.parametrize("kind", ["/Users", "/Groups"])
@pytest.mark.parametrize(("key", "mode"), UNDOS)
def test_a_note_about_somebody_else_is_forgotten_after_a_no(
    rehearsal, key, mode, kind
):
    rehearsal.finish("accept-licences", "create-account")
    rehearsal.mac.online = False
    mac = rehearsal.mac
    mac.identities[f"{kind}/anna"] = mac.identities.pop(f"{kind}/ci-vm")
    (mac.users if kind == "/Users" else mac.groups).pop("ci-vm")
    mac.files.pop("/Users/ci-vm")
    rehearsal.console.answers["Was it ci-vm before"] = False

    rehearsal.run(key, mode)

    noted = rehearsal.notes.read("create-account")
    assert ("account" if kind == "/Users" else "group") not in noted
    rehearsal.run(key, mode)
    assert rehearsal.run(key, Mode.CHECK) == (1 if mode == Mode.UNDO else 0)
    assert f"{kind}/anna" in mac.identities
    assert mac.volumes == {}


def test_a_log_that_cannot_be_copied_does_not_hide_the_end(rehearsal):
    _ready_for_the_escape(rehearsal)
    _forget_the_account(rehearsal)
    rehearsal.mac.failing = "/bin/cp"
    rehearsal.console.answers["only evidence"] = False

    assert rehearsal.run("emergency-stop") == 1

    assert len(rehearsal.mac.volumes) == 1
    text = rehearsal.console.text
    assert "The volume stays, with its log" in text
    assert "Ended: every program of the account ci-vm" in text
    assert "crontab -u ci-vm -r" in text
