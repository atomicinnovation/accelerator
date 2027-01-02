import os
import signal
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

import pytest

from tasks.ci_experiment.mac_vm_label import MAC_VM_LABEL_PREFIX
from tasks.mac_vm.github import GitHub
from tasks.mac_vm.registrar_words import Obstacle
from tasks.mac_vm.serving import OnePlace, Post, main
from tasks.mac_vm.step_runner import Desk, Notes, StepStoppedError
from tasks.mac_vm.steps import decide, facts
from tests.unit.tasks.mac_vm.pretend_github import SECRET, SWITCH, text_of
from tests.unit.tasks.mac_vm.pretend_keeper import COMMIT, IMAGE
from tests.unit.tasks.mac_vm.recorded import told_by_gh
from tests.unit.tasks.mac_vm.served import Served
from tests.unit.tasks.mac_vm.stand_ins import VPN_ROUTE

HOUR = 3600
SWITCH_PATH = f"actions/variables/{SWITCH}"


class PretendPerson:
    def __init__(self) -> None:
        self.is_a_person = True
        self.says_yes = True
        self.lines: list[str] = []
        self.asked: list[str] = []

    def say(self, text=""):
        self.lines.append(text)

    def confirm(self, question):
        self.asked.append(question)
        return self.says_yes

    @property
    def text(self):
        return "\n".join(self.lines)


class PretendWork:
    def version(self):
        return {"commit": COMMIT, "image": IMAGE}


@pytest.fixture
def served(tmp_path) -> Served:
    served = Served(tmp_path)
    served.the_job_runs_for(300)
    return served


@pytest.fixture
def person() -> PretendPerson:
    return PretendPerson()


@pytest.fixture
def post(served, person, monkeypatch) -> Post:
    monkeypatch.setattr(decide, "said_yes", lambda desk: True)
    monkeypatch.setattr(
        facts, "only_root_can_change_the_programs", lambda desk: True
    )
    monkeypatch.setattr(
        served.asked,
        "listen",
        lambda: served.lines.append(f"listens, switch {served.switch_is_on}"),
    )
    return Post(
        desk=Desk(None, person, None, PretendWork()),
        github=GitHub(served.github),
        keeper=served.keeper,
        host=served.mac,
        notes=served.notes,
        place=OnePlace(served.folder / "registrar.lock"),
        log=served.log,
        label_prefix=MAC_VM_LABEL_PREFIX,
        clocks=served.clocks,
        asked=served.asked,
        sleep=served.world.wait,
    )


def _start(post, hours="1"):
    return main("", ["start", "--hours", hours], lambda _: post)


def _stop(post, *more):
    return main("", ["stop", *more], lambda _: post)


def _changes(served):
    return [call for call in served.github.calls if call[0] != "GET"]


def _no_person(served, person, monkeypatch):
    person.is_a_person = False


def _no_yes(served, person, monkeypatch):
    monkeypatch.setattr(decide, "said_yes", lambda desk: False)


def _changed_programs(served, person, monkeypatch):
    monkeypatch.setattr(
        facts, "only_root_can_change_the_programs", lambda desk: False
    )


def _a_vpn(served, person, monkeypatch):
    served.mac.routes += VPN_ROUTE


def _an_unknown_runner(served, person, monkeypatch):
    served.github.runners = [{"id": 9, "name": "x", "labels": []}]


def _with(part, **changes):
    def change(served, person, monkeypatch):
        for name, value in changes.items():
            setattr(getattr(served, part), name, value)

    return change


FAULTS = {
    "no person": _no_person,
    "no yes": _no_yes,
    "changed programs": _changed_programs,
    "battery": _with("mac", mains=False),
    "VPN": _a_vpn,
    "no keeper": _with("keeper", is_there=False),
    "another keeper": _with("keeper", commit="e" * 40),
    "another image": _with("keeper", image="e" * 64),
    "a changed image": _with("keeper", sum_now="e" * 64),
    "no sum": _with("keeper", sum_now=None),
    "weaker approval": _with("github", approval="first_time_contributors"),
    "unknown runner": _an_unknown_runner,
    "silence": _with("github", silent=True),
}


class TestTheStartCommand:
    def test_it_serves_until_its_end_time(self, served, post, person):
        assert _start(post, "3") == 0

        assert served.github.registered
        assert 3 * HOUR <= served.world.passed < 3 * HOUR + 60
        assert not served.switch_is_on
        assert served.reasons == [Obstacle.TIME_IS_OVER.value]
        assert "no\nsample" in person.text

    def test_the_switch_names_the_end_time(self, served, post):
        seen = []
        served.world.at(
            60, lambda: seen.append(served.github.variables[SWITCH])
        )
        until = served.world.now() + timedelta(hours=8)
        served.world.at(90, served.asks_to_stop)

        _start(post, "8")

        assert seen == [text_of(until)]

    @pytest.mark.parametrize(
        "hours", ["13", "0", "-1", "8.5", "", "nan", "1_2", "99999999", "٣"]
    )
    def test_any_other_number_of_hours_is_refused(
        self, served, post, hours, capsys
    ):
        assert _start(post, hours) == 1

        assert served.github.calls == []
        assert "1 to 12" in capsys.readouterr().err

    def test_twelve_hours_are_the_most(self, served, post):
        served.world.at(60, served.asks_to_stop)

        assert _start(post, "12") == 0

    @pytest.mark.parametrize(
        "words",
        [
            [],
            ["start"],
            ["start", "--hours"],
            ["start", "--hours", "8", "--no-check"],
            ["start", "--yes", "--hours", "8"],
            ["stop", "--later"],
            ["serve"],
        ],
    )
    def test_no_other_word_is_known(self, served, post, words, capsys):
        assert main("", words, lambda _: post) == 2

        assert served.github.calls == []
        assert "--hours" in capsys.readouterr().err

    def test_it_hears_a_stop_before_the_switch_is_set(self, served, post):
        served.world.at(60, served.asks_to_stop)

        _start(post)

        assert served.lines[0] == "listens, switch False"

    def test_a_no_changes_nothing(self, served, post, person):
        person.says_yes = False

        assert _start(post) == 1

        assert served.github.calls == []

    @pytest.mark.parametrize("name", FAULTS)
    def test_the_switch_stays_off_when_it_cannot_serve(
        self, served, post, person, name, monkeypatch
    ):
        FAULTS[name](served, person, monkeypatch)

        assert _start(post) == 1

        assert _changes(served) == []
        assert not served.switch_is_on

    def test_runners_of_a_crash_go_before_the_switch_is_set(self, served, post):
        served.runners._note("mac-vm-1-old")
        served.github.runners = [{"id": 9, "name": "mac-vm-1-old"}]
        served.world.at(60, served.asks_to_stop)

        assert _start(post) == 0

        assert _changes(served)[0] == ("DELETE", "actions/runners/9")
        assert ("PATCH", SWITCH_PATH) in _changes(served)[1:]

    def test_a_second_one_is_refused(self, served, post, capsys):
        with post.place.taken():
            assert _start(post) == 1

        assert "serves already" in capsys.readouterr().err
        assert _changes(served) == []


class TestTheSwitch:
    def test_one_that_cannot_be_set_is_cleared_again(self, served, post):
        served.github.instead["GET", SWITCH_PATH] = (0, b"nonsense")

        assert _start(post) == 1

        assert ("DELETE", SWITCH_PATH) in served.github.calls
        assert not served.github.registered

    def test_it_is_cleared_before_a_running_job_ends(self, served, post):
        seen = []
        served.world.at(200, served.asks_to_stop)
        served.world.at(
            230, lambda: seen.append((served.switch_is_on, served.keeper.vms))
        )
        served.world.at(230, lambda: seen.append(len(served.keeper.vms)))

        assert _start(post) == 0

        assert seen[0][0] is False
        assert seen[1] == 1
        assert served.github.jobs[0]["conclusion"] == "success"
        assert len(served.github.registered) == 1

    def test_one_that_was_cleared_on_github_lets_the_job_end(
        self, served, post
    ):
        served.world.at(200, served.github.variables.clear)
        served.world.at(
            390, lambda: served.github.jobs.append(served.github.new_job(7102))
        )

        assert _start(post) == 1

        assert served.github.jobs[0]["conclusion"] == "success"
        assert len(served.github.registered) == 1
        assert served.reasons == [Obstacle.SWITCH_IS_OFF.value]

    def test_one_that_is_cleared_while_a_machine_starts_gives_no_runner(
        self, served, post
    ):
        served.world.at(30, served.github.variables.clear)

        _start(post)

        assert served.keeper.requests
        assert not served.github.registered

    @pytest.mark.parametrize(
        "value",
        ["", "nonsense", "2020-01-01T00:00:00Z", "2030-01-01T00:00:00Z"],
    )
    def test_one_that_is_off_by_the_rules_registers_nothing(
        self, served, post, value
    ):
        served.world.at(
            30, lambda: served.github.variables.update({SWITCH: value})
        )

        _start(post)

        assert not served.github.registered
        assert not served.switch_is_on

    def test_a_later_time_that_somebody_set_changes_no_end(self, served, post):
        later = text_of(served.world.now() + timedelta(hours=12))
        served.world.at(
            400, lambda: served.github.variables.update({SWITCH: later})
        )

        assert _start(post, "1") == 0

        assert served.world.passed < HOUR + 60
        assert not served.switch_is_on

    def test_one_that_stays_although_github_says_gone_is_told(
        self, served, post, person
    ):
        served.world.at(400, served.asks_to_stop)
        served.github.instead["DELETE", SWITCH_PATH] = (
            0,
            told_by_gh("204 No Content"),
        )

        assert _start(post) == 0

        assert Obstacle.SWITCH_STAYS.value in served.reasons

    def test_one_that_cannot_be_cleared_is_told_and_tried_again(
        self, served, post
    ):
        served.world.at(400, served.asks_to_stop)
        served.github.instead["DELETE", SWITCH_PATH] = (1, b"")
        served.world.at(1000, served.github.instead.clear)

        assert _start(post) == 0

        assert served.reasons[-2:] == [
            Obstacle.STOP_WAS_ASKED.value,
            Obstacle.SWITCH_STAYS.value,
        ]
        assert "the switch is off" in served.results
        assert SWITCH in "\n".join(served.lines)
        assert 1000 <= served.world.passed < 1100
        assert not served.switch_is_on

    def test_it_is_tried_until_its_own_end_time(self, served, post):
        served.world.at(400, served.asks_to_stop)
        served.github.instead["DELETE", SWITCH_PATH] = (1, b"")

        _start(post)

        assert HOUR <= served.world.passed < HOUR + 60

    @pytest.mark.parametrize("at_once", [False, True])
    def test_a_further_signal_ends_the_tries(
        self, served, post, person, at_once
    ):
        served.world.at(400, served.asks_to_stop)
        served.world.at(600, lambda: served.asks_to_stop(at_once=at_once))
        served.github.instead["DELETE", SWITCH_PATH] = (1, b"")

        assert _start(post) == 1

        assert served.world.passed < 700
        assert "the switch stayed on" in served.results
        assert "may still be on" in person.text

    @pytest.mark.parametrize("name", [signal.SIGHUP, signal.SIGTERM])
    def test_a_closed_window_or_an_ordinary_stop_ends_no_tries(
        self, served, post, name
    ):
        served.world.at(400, served.asks_to_stop)
        served.world.at(600, lambda: served.asked._hear(name, None))
        served.github.instead["DELETE", SWITCH_PATH] = (1, b"")
        served.world.at(1000, served.github.instead.clear)

        assert _start(post) == 0

        assert not served.switch_is_on

    @pytest.mark.parametrize(
        "name", [signal.SIGINT, signal.SIGQUIT, signal.SIGUSR1]
    )
    def test_a_key_or_a_stop_at_once_ends_the_tries(self, served, post, name):
        served.world.at(400, served.asks_to_stop)
        served.world.at(600, lambda: served.asked._hear(name, None))
        served.github.instead["DELETE", SWITCH_PATH] = (1, b"")

        assert _start(post) == 1

        assert served.world.passed < 700

    def test_a_sleep_is_no_silence_of_github(self, served, post):
        served.github.jobs = []

        def sleep_and_wake_without_a_network():
            served.github.silent = True
            served.world.passed += 1800
            served.world.in_(25, lambda: setattr(served.github, "silent", 0))

        served.world.at(100, sleep_and_wake_without_a_network)

        assert _start(post) == 0

        assert served.reasons == [Obstacle.TIME_IS_OVER.value]

    def test_a_fault_of_this_program_clears_it(
        self, served, post, person, monkeypatch
    ):
        def faulty():
            raise ZeroDivisionError(SECRET)

        served.world.at(
            1, lambda: setattr(served.mac, "free_bytes", lambda path: faulty())
        )
        served.github.jobs = []
        served.world.at(
            40, lambda: served.github.jobs.append(served.github.new_job())
        )

        assert _start(post) == 1

        assert not served.switch_is_on
        assert "ZeroDivisionError" in person.text
        assert SECRET not in person.text
        assert served.reasons == [Obstacle.FAULT.value]

    def test_a_keeper_that_goes_away_ends_the_service(self, served, post):
        served.github.jobs = []
        served.world.at(100, lambda: setattr(served.keeper, "is_there", False))
        served.world.at(
            120, lambda: served.github.jobs.append(served.github.new_job())
        )

        assert _start(post) == 1

        assert not served.switch_is_on
        assert served.reasons == [Obstacle.KEEPER_IS_AWAY.value]

    def test_a_keeper_that_goes_away_is_missed_without_a_job(
        self, served, post
    ):
        served.github.jobs = []
        served.world.at(100, lambda: setattr(served.keeper, "is_there", False))

        assert _start(post) == 1

        assert served.world.passed < 200
        assert not served.switch_is_on

    def test_ten_minutes_without_github_end_the_service(
        self, served, post, person
    ):
        served.github.jobs = []
        served.world.at(100, lambda: setattr(served.github, "silent", True))

        assert _start(post) == 1

        assert served.reasons == [
            Obstacle.GITHUB_IS_SILENT.value,
            Obstacle.SWITCH_STAYS.value,
        ]
        assert HOUR <= served.world.passed < HOUR + 60

    def test_a_short_silence_ends_nothing(self, served, post):
        served.world.at(310, lambda: setattr(served.github, "silent", True))
        served.world.at(800, lambda: setattr(served.github, "silent", False))

        assert _start(post, "1") == 0

    def test_three_refusals_clear_it_and_say_why(self, served, post):
        bad = ["accelerator-mac-vm-1-unit"]
        served.github.jobs = []
        for number in range(3):
            served.world.at(
                60 * number,
                lambda number=number: served.github.jobs.insert(
                    0,
                    served.github.new_job(8000 + number)
                    | {
                        "labels": bad,
                        "created_at": text_of(served.world.now()),
                    },
                ),
            )
            served.world.at(60 * number + 50, served.github.jobs.clear)

        assert _start(post) == 1

        assert not served.switch_is_on
        assert served.reasons[-1] == Obstacle.THREE_REFUSALS.value


class TestTheStop:
    def test_finish_lets_the_job_end_and_starts_no_other(self, served, post):
        served.github.jobs.append(
            served.github.new_job(7102)
            | {"status": "completed", "conclusion": "skipped"}
        )
        served.world.at(200, served.asks_to_stop)

        assert _start(post) == 0

        assert served.github.jobs[0]["conclusion"] == "success"
        assert len(served.keeper.requests) == 1

    def test_at_once_deletes_the_machine_within_a_minute(self, served, post):
        seen = []
        served.world.at(200, lambda: served.asks_to_stop(at_once=True))
        served.world.at(260, lambda: seen.append(set(served.keeper.vms)))

        assert _start(post) == 0
        served.world.wait(100)

        assert seen == [set()]
        assert len(served.github.runners) == 1
        assert Obstacle.RUNNER_STAYS.value in served.reasons

    def test_at_once_does_not_wait_for_a_slow_github(self, served, post):
        closed = []
        served.keeper.machine_ends = lambda channel: (
            closed.append(served.world.passed),
            served.keeper.vms.clear(),
        )
        served.world.at(201, lambda: served.asks_to_stop(at_once=True))
        served.world.at(201, lambda: setattr(served.github, "each_takes", 19))

        _start(post)

        assert closed[0] < 205

    def test_at_once_removes_a_runner_that_still_waits(self, served, post):
        served.keeper.when_configured = lambda channel: None
        served.world.at(80, lambda: served.asks_to_stop(at_once=True))

        assert _start(post) == 0

        assert served.github.registered
        assert served.github.runners == []

    def test_a_stop_while_a_machine_starts_gives_no_runner(self, served, post):
        served.world.at(30, served.asks_to_stop)

        assert _start(post) == 0

        assert not served.github.registered
        assert served.keeper.vms == set()
        assert served.world.passed < 45

    def test_the_command_clears_the_switch_also_when_nothing_serves(
        self, served, post, person
    ):
        served.turn_the_switch_on()
        served.runners._note("mac-vm-1-old")
        served.github.runners = [{"id": 9, "name": "mac-vm-1-old"}]

        assert _stop(post) == 0

        assert served.github.calls[0] == ("DELETE", SWITCH_PATH)
        assert not served.switch_is_on
        assert served.github.runners == []
        assert "Nothing serves" in person.text

    def test_the_last_job_still_gets_its_result(self, served, post):
        served.world.at(200, served.asks_to_stop)

        _start(post)

        assert "passed" in served.results

    def test_a_note_that_cannot_be_written_hides_no_ending(
        self, served, post, person, monkeypatch
    ):
        def full(*_):
            raise OSError("no space")

        served.world.at(200, lambda: monkeypatch.setattr(Notes, "_save", full))
        served.world.at(210, lambda: served.asks_to_stop(at_once=True))
        served.world.at(211, served.github.busy.clear)

        assert _start(post) in {0, 1}

        assert "The switch is off" in person.text
        assert served.keeper.vms == set()

    def test_the_command_tells_a_runner_that_stays(self, served, post, person):
        served.runners._note("mac-vm-1-old")
        served.github.runners = [{"id": 9, "name": "mac-vm-1-old"}]
        served.github.busy = {"mac-vm-1-old"}

        assert _stop(post) == 1

        assert "runner is still registered" in person.text

    @pytest.mark.parametrize("is_there", [True, False])
    def test_the_command_does_not_call_a_machine_deleted_that_may_stay(
        self, served, post, person, is_there
    ):
        served.keeper.is_there = is_there
        served.keeper.vms = {"job-7101"}

        assert _stop(post, "--now") == 1

        assert "deleted" not in person.text.replace("not deleted", "")
        assert "machine" in person.text

    @pytest.mark.parametrize("places", [["job-7101"], None, "nonsense"])
    def test_the_command_tells_a_machine_that_is_not_made_yet(
        self, served, post, person, places
    ):
        served.keeper.places = places

        assert _stop(post, "--now") == 1

        assert "A machine may still be there" in person.text

    def test_a_stop_while_the_image_is_read_is_no_silent_start(
        self, served, post, person, monkeypatch
    ):
        report = served.keeper.report
        ended = []

        def stop_from_another_window(seconds=0, **given):
            if given.get("sums"):
                ended.append(post.place.holder())
                raise KeyboardInterrupt
            return report(seconds, **given)

        monkeypatch.setattr(served.keeper, "report", stop_from_another_window)

        assert _start(post) == 1

        assert ended == [os.getpid()]
        assert _changes(served) == []

    def test_a_stop_that_is_interrupted_promises_nothing(
        self, served, post, capsys
    ):
        def interrupt():
            raise KeyboardInterrupt

        served.turn_the_switch_on()
        served.github.just_before("DELETE", SWITCH_PATH, interrupt)

        assert _stop(post) == 1

        told = capsys.readouterr().err
        assert "may still be on" in told
        assert "Nothing serves" not in told

    def test_a_start_that_is_interrupted_speaks_of_itself_only(
        self, served, post, person, monkeypatch, capsys
    ):
        def interrupt(question):
            raise KeyboardInterrupt

        monkeypatch.setattr(person, "confirm", interrupt)
        with post.place.taken():
            assert _start(post) == 1

        assert "Nothing serves" not in capsys.readouterr().err

    def test_a_missing_switch_is_no_error(self, served, post):
        assert _stop(post, "--now") == 0

    def test_the_command_says_when_the_switch_stays(self, served, post, person):
        served.turn_the_switch_on()
        served.github.silent = True

        assert _stop(post) == 1

        assert "may still be on" in person.text

    def test_the_command_needs_no_person(self, served, post, person):
        person.is_a_person = False

        assert _stop(post) == 0


_OTHER_WINDOW = """\
import sys, time
from pathlib import Path
from tasks.mac_vm.serving import Asked, OnePlace
asked = Asked()
with OnePlace(Path(sys.argv[1])).taken():
    asked.listen()
    asked.may_serve()
    print("serves", flush=True)
    until = time.monotonic() + 60
    while not asked.to_stop and time.monotonic() < until:
        time.sleep(0.01)
    print("at once" if asked.at_once else "finish", flush=True)
"""


class TestTheOtherWindow:
    @pytest.fixture
    def other(self, tmp_path):
        process = subprocess.Popen(
            [sys.executable, "-c", _OTHER_WINDOW, tmp_path / "registrar.lock"],
            cwd=Path(__file__).parents[4],
            stdout=subprocess.PIPE,
            text=True,
        )
        assert process.stdout.readline() == "serves\n"
        yield process
        process.kill()
        process.wait()

    @pytest.fixture
    def real_time(self, post):
        post.sleep = time.sleep
        return post

    @pytest.mark.parametrize(
        ("words", "heard"), [([], "finish\n"), (["--now"], "at once\n")]
    )
    def test_it_hears_which_stop_was_asked_for(
        self, served, real_time, other, words, heard
    ):
        served.turn_the_switch_on()

        assert _stop(real_time, *words) == 0

        assert other.stdout.readline() == heard
        assert not served.switch_is_on

    @pytest.mark.parametrize(
        "name",
        [signal.SIGINT, signal.SIGHUP, signal.SIGTERM, signal.SIGQUIT],
    )
    def test_an_ordinary_signal_lets_the_job_finish(self, other, name):
        other.send_signal(name)

        assert other.stdout.readline() == "finish\n"

    def test_a_ctrl_z_does_not_freeze_it(self, other):
        other.send_signal(signal.SIGTSTP)
        other.send_signal(signal.SIGTERM)

        assert other.stdout.readline() == "finish\n"

    def test_a_frozen_one_still_hears_the_stop(self, served, real_time, other):
        other.send_signal(signal.SIGSTOP)

        assert _stop(real_time, "--now") == 0

        assert other.stdout.readline() == "at once\n"

    def test_it_holds_the_one_place(self, post, other):
        assert post.place.holder() == other.pid
        with pytest.raises(StepStoppedError), post.place.taken():
            pass


@pytest.mark.parametrize("name", [signal.SIGINT, signal.SIGTERM])
def test_a_signal_before_the_service_ends_the_start_at_once(name):
    script = (
        "import os, signal, time\n"
        "from tasks.mac_vm.serving import Asked\n"
        "Asked().listen()\n"
        "try:\n"
        f"    os.kill(os.getpid(), {int(name)})\n"
        "    time.sleep(30)\n"
        "except KeyboardInterrupt:\n"
        "    print('ended')\n"
    )

    done = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).parents[4],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )

    assert done.stdout == "ended\n"


def test_a_place_that_nobody_holds_names_nobody(tmp_path):
    place = OnePlace(tmp_path / "registrar.lock")
    assert place.holder() is None

    with place.taken():
        assert place.holder() == os.getpid()

    assert place.holder() is None
