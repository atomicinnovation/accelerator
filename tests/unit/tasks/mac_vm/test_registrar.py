import json
from contextlib import suppress
from datetime import timedelta

import pytest

from tasks.mac_vm.channel import Reason as Keepers
from tasks.mac_vm.channel import Word
from tasks.mac_vm.github import GitHubError
from tasks.mac_vm.registrar_words import MustStopError, Obstacle
from tasks.mac_vm.rules import Reason
from tests.unit.tasks.mac_vm.pretend_github import (
    BEGAN,
    JOB_NUMBER,
    SECRET,
    SWITCH,
    text_of,
)
from tests.unit.tasks.mac_vm.recorded import (
    COMMIT,
    DEPENDABOT,
    JOB,
    LABEL,
    MAINTAINER,
    RUN,
    SOMEBODY_ELSE,
    activity,
    told_by_gh,
)
from tests.unit.tasks.mac_vm.served import Served
from tests.unit.tasks.mac_vm.stand_ins import VPN_ROUTE, text_under

GENERATE = ("POST", "actions/runners/generate-jitconfig")


@pytest.fixture
def served(tmp_path) -> Served:
    served = Served(tmp_path)
    served.turn_the_switch_on()
    served.the_job_runs_for(300)
    return served


def _no_runner(served: Served) -> bool:
    return not served.github.registered and not any(
        channel.configurations for channel in served.keeper.channels
    )


class TestAnAllowedJob:
    def test_it_gets_one_machine_and_one_runner_of_its_own(self, served):
        served.registrar.look()

        assert served.keeper.requests == [
            {
                "ask": "job",
                "number": JOB_NUMBER,
                "run": RUN,
                "job": JOB,
                "commit": COMMIT,
            }
        ]
        [runner] = served.github.registered
        assert runner["asked"]["labels"] == [LABEL]
        assert runner["asked"]["name"].startswith(f"mac-vm-{RUN}-")
        [channel] = served.keeper.channels
        assert channel.configurations == [SECRET.encode()]

    def test_its_runner_is_registered_only_when_its_machine_is_ready(
        self, served
    ):
        served.world.at(59, lambda: seen.append(len(served.github.registered)))
        seen: list[int] = []

        served.registrar.look()

        assert seen == [0]
        assert served.github.registered

    def test_it_leaves_no_runner_no_machine_and_no_name(self, served):
        served.registrar.look()
        served.world.wait(360)
        served.registrar.look()

        assert served.github.runners == []
        assert served.keeper.vms == set()
        assert served.notes.read("runners") == {}
        assert len(served.keeper.requests) == 1

    def test_its_result_comes_from_github(self, served):
        served.registrar.look()
        served.registrar.look()

        assert [record["result"] for record in served.records] == [
            "begins",
            "the machine ended",
            "passed",
        ]

    def test_two_names_of_runners_are_never_the_same(self, served):
        served.registrar.look()
        served.github.jobs = [served.github.new_job(7102)]
        served.github.job["created_at"] = text_of(served.world.now())
        served.world.wait(40)
        served.github.run["created_at"] = text_of(BEGAN)
        served.registrar.look()

        names = {runner["name"] for runner in served.github.registered}
        assert len(names) == len(served.github.registered) == 2


def _with(served, **changes):
    served.github.run.update(changes)


def _fork(served):
    served.github.run["head_repository"]["full_name"] = "somebody/accelerator"
    served.github.pull_request["head"]["repo"]["full_name"] = "somebody/x"


def _base(served):
    served.github.pull_request["base"]["ref"] = "another"


def _another_repository_as_base(served):
    served.github.pull_request["base"]["repo"]["full_name"] = "somebody/x"


def _author(served):
    served.github.pull_request["user"]["id"] = SOMEBODY_ELSE


def _bot(served):
    served.github.pull_request["user"]["id"] = DEPENDABOT


def _not_a_pull_request(served):
    _with(served, event="push")


def _reopened(served):
    _with(served, created_at=text_of(BEGAN + timedelta(minutes=3)))


def _workflow(served):
    _with(served, path=".github/workflows/other.yml")


def _again(served):
    _with(served, run_attempt=2)


def _unknown_job(served):
    served.github.job["labels"] = [LABEL.replace("-unit", "-other")]


def _one_label_more(served):
    served.github.job["labels"] = [LABEL, "self-hosted"]


def _second_job(served):
    rival = served.github.new_job(7102) | {"labels": [LABEL.upper()]}
    served.github.jobs.append(rival)


def _pushed(actor=SOMEBODY_ELSE, kind="push"):
    def change(served):
        changes = served.github.activity
        commit = changes[0]["after"]
        changes[0]["after"] = "5" * 40
        changes.insert(0, activity(kind, "5" * 40, commit, actor))

    return change


def _created_by_somebody_else(served):
    served.github.activity[-1]["actor"]["id"] = SOMEBODY_ELSE


def _pushed_on_top(served):
    served.github.activity[0]["after"] = "5" * 40
    served.github.activity.insert(
        0, activity("push", "5" * 40, "6" * 40, SOMEBODY_ELSE)
    )
    served.github.pull_request["head"]["sha"] = "6" * 40


def _list_without_its_beginning(served):
    _pushed(MAINTAINER)(served)
    served.github.activity.pop()


def _no_list(served):
    served.github.activity = []


def _closed(served):
    served.github.pull_request["state"] = "closed"


def _taken_out_of_the_list(served):
    _with(served, pull_requests=[])


def _cancelled(served):
    served.github.job.update(status="completed", conclusion="cancelled")


REFUSED_BY_THE_RULES = {
    "a fork": (_fork, Reason.ANOTHER_REPOSITORY),
    "another base": (_base, Reason.ANOTHER_BASE),
    "a base elsewhere": (_another_repository_as_base, Reason.ANOTHER_BASE),
    "another author": (_author, Reason.NOT_ALLOWED),
    "Dependabot": (_bot, Reason.NOT_ALLOWED),
    "a push": (_not_a_pull_request, Reason.NOT_A_PULL_REQUEST),
    "reopened or edited": (_reopened, Reason.ANOTHER_ACTION),
    "another workflow": (_workflow, Reason.ANOTHER_WORKFLOW),
    "a second attempt": (_again, Reason.ANOTHER_ATTEMPT),
    "an unknown job": (_unknown_job, Reason.UNKNOWN_JOB),
    "one label more": (_one_label_more, Reason.UNKNOWN_JOB),
    "a second job": (_second_job, Obstacle.SEVERAL_JOBS),
}
REFUSED_WITHOUT_BLAME = {
    "somebody pushed": (_pushed(), Reason.SOMEBODY_ELSE_PUSHED),
    "somebody forced": (
        _pushed(kind="force_push"),
        Reason.SOMEBODY_ELSE_PUSHED,
    ),
    "somebody merged": (_pushed(kind="pr_merge"), Reason.SOMEBODY_ELSE_PUSHED),
    "somebody created": (
        _created_by_somebody_else,
        Reason.SOMEBODY_ELSE_PUSHED,
    ),
    "an unknown change": (
        _pushed(MAINTAINER, "merge_queue_merge"),
        Reason.UNKNOWN_CHANGE,
    ),
    "a gap": (_list_without_its_beginning, Reason.INCOMPLETE_HISTORY),
    "no list": (_no_list, Reason.INCOMPLETE_HISTORY),
    "a push on top": (_pushed_on_top, Obstacle.MOVED_ON),
    "closed": (_closed, Obstacle.MOVED_ON),
    "no pull request any more": (_taken_out_of_the_list, Obstacle.MOVED_ON),
}
ALL_REFUSED = REFUSED_BY_THE_RULES | REFUSED_WITHOUT_BLAME


class TestWhoGetsIn:
    @pytest.mark.parametrize("case", ALL_REFUSED)
    def test_no_other_job_gets_a_machine(self, served, case):
        change, reason = ALL_REFUSED[case]
        change(served)

        served.registrar.look()

        assert served.keeper.requests == []
        assert _no_runner(served)
        assert set(served.reasons) == {reason.value}

    @pytest.mark.parametrize("case", ALL_REFUSED)
    def test_a_change_while_the_machine_starts_is_seen(self, served, case):
        change, reason = ALL_REFUSED[case]
        served.world.at(30, lambda: change(served))

        served.registrar.look()

        assert len(served.keeper.requests) == 1
        assert _no_runner(served)
        assert served.reasons == [reason.value]
        assert served.keeper.vms == set()

    def test_a_job_that_was_cancelled_meanwhile_gets_no_runner(self, served):
        served.world.at(30, lambda: _cancelled(served))

        served.registrar.look()

        assert _no_runner(served)
        assert served.reasons == [Obstacle.NO_LONGER_WAITS.value]

    @pytest.mark.parametrize("role", ["actor", "triggering_actor"])
    @pytest.mark.parametrize("person", [SOMEBODY_ELSE, DEPENDABOT, None])
    def test_a_run_of_somebody_else_is_not_even_looked_at(
        self, served, role, person
    ):
        served.github.run[role]["id"] = person

        served.registrar.look()

        asked = {path for _, path in served.github.calls}
        assert f"actions/runs/{RUN}/jobs" not in asked
        assert _no_runner(served)
        assert served.records == []

    def test_a_person_who_takes_over_the_run_meanwhile_is_refused(self, served):
        def change():
            served.github.run["triggering_actor"]["id"] = SOMEBODY_ELSE

        served.world.at(30, change)

        served.registrar.look()

        assert _no_runner(served)
        assert served.reasons == [Reason.NOT_ALLOWED.value]

    def test_the_last_look_asks_everything_anew(self, served):
        served.keeper.refuses = Keepers.ON_BATTERY
        served.registrar.look()
        served.keeper.refuses = None
        served.github.job["id"] = 7102
        served.registrar.look()

        def is_conditional(words):
            return any("If-None-Match" in word for word in words)

        paths = [path for _, path in served.github.calls]
        conditional = list(map(is_conditional, served.github.words))
        last = served.github.calls.index(GENERATE)
        assert any(conditional[:last])
        assert not any(conditional[last - 6 : last])
        assert paths[last - 6 : last] == [
            "actions/runners",
            f"actions/runs/{RUN}",
            f"actions/runs/{RUN}/jobs",
            "pulls/395",
            "activity",
            f"actions/variables/{SWITCH}",
        ]

    def test_a_branch_name_cannot_change_the_question(self, served):
        name = "a&b={branch}/../c d#é"
        served.github.run["head_branch"] = name
        served.github.pull_request["head"]["ref"] = name

        served.registrar.look()

        [asked, *_] = [
            words[-1]
            for words in served.github.words
            if "/activity" in words[-1]
        ]
        assert asked.endswith(
            "activity?ref=refs%2Fheads%2Fa%26b%3D%7Bbranch%7D%2F..%2Fc%20d%23"
            "%C3%A9&per_page=100"
        )


class TestTheAgeOfAJob:
    def test_only_the_new_one_of_two_gets_a_runner(self, served):
        served.world.wait(9 * 60)
        now = text_of(served.world.now())
        new_run = RUN + 1
        first = served.github.run
        second = first | {"id": new_run, "created_at": now}
        served.github.runs = [first, second]
        served.github.jobs.append(
            served.github.new_job(7102)
            | {
                "run_id": new_run,
                "created_at": now,
                "labels": [LABEL.replace(str(RUN), str(new_run))],
            }
        )
        served.github.pull_request["created_at"] = now

        served.registrar.look()

        assert [each["number"] for each in served.keeper.requests] == [7102]
        assert served.reasons[0] == Obstacle.WAITED_TOO_LONG.value

    @pytest.mark.parametrize(("minutes", "is_served"), [(7, True), (8, False)])
    def test_a_job_is_taken_for_eight_minutes(self, served, minutes, is_served):
        served.keeper.ready_after = 1
        served.world.wait(minutes * 60 - 19)

        served.registrar.look()

        assert bool(served.keeper.requests) is is_served

    def test_a_job_that_grows_too_old_meanwhile_gets_no_runner(self, served):
        served.world.wait(6 * 60)
        served.keeper.ready_after = 150

        served.registrar.look()

        assert len(served.keeper.requests) == 1
        assert _no_runner(served)
        assert served.reasons == [Obstacle.WAITED_TOO_LONG.value]

    def test_a_job_that_grows_too_old_in_the_last_look_gets_no_runner(
        self, served
    ):
        served.world.wait(6 * 60)
        served.keeper.ready_after = 95
        served.world.at(454, lambda: setattr(served.github, "each_takes", 1))

        served.registrar.look()

        assert served.keeper.requests
        assert _no_runner(served)
        assert served.reasons == [Obstacle.WAITED_TOO_LONG.value]

    def test_a_job_from_the_future_is_refused(self, served):
        served.github.job["created_at"] = text_of(
            served.world.now() + timedelta(minutes=2)
        )

        served.registrar.look()

        assert served.keeper.requests == []

    def test_a_runner_that_came_too_late_gets_no_configuration(self, served):
        served.github.just_before(*GENERATE, lambda: served.world.wait(11 * 60))

        served.registrar.look()

        assert served.github.registered
        assert served.keeper.channels[0].configurations == []
        assert served.github.runners == []

    def test_a_runner_without_a_job_is_removed_after_eleven_minutes(
        self, served
    ):
        served.keeper.when_configured = lambda channel: channel.say(
            Word.STARTED
        )

        served.registrar.look()

        assert served.github.runners == []
        assert served.keeper.vms == set()
        assert served.reasons == [Obstacle.NOBODY_CAME.value]
        assert 660 <= served.world.passed + 20 < 720

    def test_a_runner_that_got_its_job_in_the_last_moment_keeps_it(
        self, served
    ):
        def configured(channel):
            channel.say(Word.STARTED)
            served.github.just_before("GET", "actions/runners", take_it_unseen)
            served.world.at(1000, served.github.end_the_job)
            served.world.at(1005, lambda: channel.say(Word.ENDED))

        def take_it_unseen():
            served.github.busy.add(served.github.registered[0]["name"])
            served.world.in_(5, served.github.take_the_job)

        served.keeper.when_configured = configured

        served.registrar.look()
        served.registrar.look()

        assert served.records[-1]["result"] == "passed"


class TestALimitOfTheMac:
    def _limit(self, served, name):
        match name:
            case "battery":
                served.mac.mains = False
                return Keepers.ON_BATTERY
            case "VPN":
                served.mac.routes += VPN_ROUTE
                return Keepers.VPN_IS_UP
            case "disk":
                served.mac.free = 49 * 10**9
                return Keepers.DISK_IS_LOW
        raise AssertionError(name)

    @pytest.mark.parametrize("name", ["battery", "VPN", "disk"])
    @pytest.mark.parametrize("while_it_starts", [False, True])
    def test_no_runner_is_registered(self, served, name, while_it_starts):
        reasons = []

        def change():
            reasons.append(self._limit(served, name).value)

        if while_it_starts:
            served.world.at(30, change)
        else:
            change()

        served.registrar.look()

        assert bool(served.keeper.requests) is while_it_starts
        assert _no_runner(served)
        assert served.reasons == reasons

    def test_a_poor_moment_is_told_once_and_ends(self, served):
        served.mac.mains = False
        served.registrar.look()
        served.registrar.look()
        served.mac.mains = True
        served.registrar.look()

        assert served.reasons == [Keepers.ON_BATTERY.value]
        assert served.github.registered

    def test_an_unclear_state_of_the_mac_is_no_good_moment(self, served):
        def broken():
            raise OSError("no such tool")

        served.mac.on_mains_power = broken

        served.registrar.look()

        assert served.keeper.requests == []
        assert served.reasons == [Obstacle.MAC_IS_UNCLEAR.value]

    @pytest.mark.parametrize(
        "reason",
        [
            Keepers.IMAGE_CHANGED,
            Keepers.IMAGE_IS_TOO_OLD,
            Keepers.ON_BATTERY,
            Keepers.DISK_IS_LOW,
            Keepers.VPN_IS_UP,
            Keepers.START_CHECK_IS_OPEN,
            Keepers.VM_HAS_NO_NETWORK,
        ],
    )
    def test_what_the_keeper_refuses_gets_no_runner(self, served, reason):
        served.keeper.refuses = reason

        served.registrar.look()
        served.registrar.look()

        assert len(served.keeper.requests) == 1
        assert _no_runner(served)
        assert served.reasons == [reason.value]

    def test_an_image_that_gets_old_is_told_and_works(self, served):
        served.keeper.warning = Keepers.IMAGE_IS_GETTING_OLD

        served.registrar.look()

        assert served.reasons == [Keepers.IMAGE_IS_GETTING_OLD.value]
        assert served.github.registered


class TestTheKeeper:
    @pytest.mark.parametrize("name", ["commit", "image"])
    @pytest.mark.parametrize("value", ["e" * 64, None, 7])
    def test_one_that_was_not_decided_on_stops_the_service(
        self, served, name, value
    ):
        setattr(served.keeper, name, value)

        with pytest.raises(MustStopError) as stopped:
            served.registrar.look()

        assert stopped.value.cause is Obstacle.ANOTHER_IMAGE
        assert served.keeper.requests == []

    def test_one_that_is_away_stops_the_service(self, served):
        served.keeper.is_there = False

        with pytest.raises(MustStopError) as stopped:
            served.registrar.look()

        assert stopped.value.cause is Obstacle.KEEPER_IS_AWAY

    def test_one_that_is_slow_gets_no_runner(self, served):
        served.keeper.ready_after = None

        served.registrar.look()

        assert _no_runner(served)
        assert served.keeper.channels[0].is_closed

    def test_one_that_leaves_gets_no_runner(self, served):
        served.world.at(
            30, lambda: [each.leave() for each in served.keeper.channels]
        )

        served.registrar.look()

        assert _no_runner(served)
        assert served.reasons == [Obstacle.KEEPER_IS_AWAY.value]

    @pytest.mark.parametrize("word", [Word.STARTED, Word.STATUS])
    def test_an_answer_out_of_turn_gets_no_runner(self, served, word):
        served.keeper.ready_after = None
        served.world.at(
            30, lambda: [each.say(word) for each in served.keeper.channels]
        )

        served.registrar.look()

        assert _no_runner(served)

    def test_a_runner_goes_when_the_keeper_cannot_take_it(self, served):
        served.keeper.when_configured = lambda channel: channel.say(
            Word.ENDED, Keepers.VM_FAILED
        )

        served.registrar.look()

        assert served.github.registered
        assert served.github.runners == []
        assert served.reasons == [Keepers.VM_FAILED.value]

    def test_a_machine_that_stays_is_told(self, served):
        served.keeper.deletes_after = 10_000

        served.registrar.look()

        assert Obstacle.MACHINE_MAY_STAY.value in served.reasons


class TestTheRunners:
    def test_an_unknown_one_stops_the_service(self, served):
        served.github.runners = [{"id": 9, "name": "another", "labels": []}]

        with pytest.raises(MustStopError) as stopped:
            served.registrar.look()

        assert stopped.value.cause is Obstacle.UNKNOWN_RUNNER
        assert served.keeper.requests == []

    def test_an_unknown_one_while_the_machine_starts_stops_it_too(self, served):
        served.world.at(
            30,
            lambda: served.github.runners.append({"id": 9, "name": "another"}),
        )

        with pytest.raises(MustStopError):
            served.registrar.look()

        assert _no_runner(served)
        assert served.keeper.vms == set()

    def test_one_of_a_crash_is_removed(self, served):
        served.runners._note("mac-vm-1-old")
        served.github.runners = [{"id": 9, "name": "mac-vm-1-old"}]

        served.registrar.look()

        assert ("DELETE", "actions/runners/9") in served.github.calls
        assert served.github.registered

    def test_one_that_looks_like_ours_and_is_not_noted_is_unknown(self, served):
        served.github.runners = [{"id": 9, "name": f"mac-vm-{RUN}-abc"}]

        with pytest.raises(MustStopError):
            served.registrar.look()

        assert ("DELETE", "actions/runners/9") not in served.github.calls

    def test_one_whose_answer_was_lost_may_still_appear(self, served):
        served.github.instead[GENERATE] = (1, b"")
        with pytest.raises(GitHubError):
            served.registrar.look()

        assert not served.runners.remove_own()

        served.world.wait(301)
        assert served.runners.remove_own()

    def test_one_that_was_answered_and_is_gone_is_gone(self, served):
        served.the_job_runs_for(60)

        served.registrar.look()

        assert served.github.registered
        assert served.runners.remove_own()

    def test_one_that_is_listed_a_little_longer_is_still_ours(self, served):
        served.runners._note("mac-vm-1-old")
        old = {"id": 9, "name": "mac-vm-1-old"}
        served.github.runners = [old]
        served.github.instead["DELETE", "actions/runners/9"] = (
            0,
            told_by_gh("204 No Content"),
        )
        served.world.wait(200)

        served.registrar.look()
        served.registrar.look()

        assert served.reasons == [Obstacle.OLD_RUNNER_STAYS.value]

    def test_one_that_cannot_be_removed_holds_up_the_next_job(self, served):
        served.runners._note("mac-vm-1-old")
        served.github.runners = [{"id": 9, "name": "mac-vm-1-old"}]
        served.github.busy = {"mac-vm-1-old"}

        served.registrar.look()

        assert served.keeper.requests == []
        assert served.reasons == [Obstacle.OLD_RUNNER_STAYS.value]

    @pytest.mark.parametrize(
        "listed",
        [
            {"total_count": 101, "runners": []},
            {"runners": []},
            {"total_count": 1, "runners": [{"name": "x"}]},
            {"total_count": 1, "runners": [None]},
            {"total_count": 1},
            [],
        ],
    )
    def test_a_list_that_is_not_clear_counts_as_a_doubt(self, served, listed):
        served.github.instead["GET", "actions/runners"] = (
            0,
            told_by_gh("200 OK", listed),
        )

        with suppress(GitHubError):
            served.registrar.look()

        assert served.keeper.requests == []

    @pytest.mark.parametrize("extra", ["self-hosted", "macOS", "ubuntu-latest"])
    def test_a_runner_with_one_more_label_is_removed_unused(
        self, served, extra
    ):
        served.github.extra_labels = [extra]

        with pytest.raises(MustStopError) as stopped:
            served.registrar.look()

        assert stopped.value.cause is Obstacle.ANOTHER_RUNNER
        assert served.keeper.channels[0].configurations == []
        assert served.github.runners == []

    @pytest.mark.parametrize(
        "given",
        [
            {},
            {"runner": {"id": 1, "name": "x", "labels": [{"name": LABEL}]}},
            {"encoded_jit_config": SECRET},
            [SECRET],
            None,
        ],
    )
    def test_an_odd_registration_is_never_used(self, served, given):
        served.github.instead[GENERATE] = (0, told_by_gh("201 Created", given))

        with pytest.raises((MustStopError, GitHubError)) as error:
            served.registrar.look()

        assert SECRET not in str(error.value)
        assert served.keeper.channels[0].configurations == []
        assert served.keeper.vms == set()

    @pytest.mark.parametrize(
        "configuration", ["", "two words", "a\nb", 7, None, "x" * 200_001]
    )
    def test_an_odd_configuration_is_never_used(
        self, served, configuration, monkeypatch
    ):
        monkeypatch.setattr(
            "tests.unit.tasks.mac_vm.pretend_github.SECRET", configuration
        )

        with pytest.raises(MustStopError):
            served.registrar.look()

        assert served.keeper.channels[0].configurations == []
        assert served.github.runners == []

    def test_a_registration_whose_answer_was_lost_is_removed(self, served):
        def lose():
            served.github.instead[GENERATE] = (1, b"")
            name = json.loads(given[-1])["name"]
            served.github.runners.append({"id": 77, "name": name})

        given: list[bytes] = []
        answers = served.github.__call__

        def noting(arguments, body=b""):
            if body:
                given.append(body)
            return answers(arguments, body)

        served.registrar.runners._github._gh = noting
        served.github.just_before(*GENERATE, lose)

        with pytest.raises(GitHubError):
            served.registrar.look()

        assert ("DELETE", "actions/runners/77") in served.github.calls
        assert served.github.runners == []


QUESTIONS = [
    ("GET", "actions/runs"),
    ("GET", f"actions/runs/{RUN}"),
    ("GET", f"actions/runs/{RUN}/jobs"),
    ("GET", "pulls/395"),
    ("GET", "activity"),
    ("GET", "actions/runners"),
    ("GET", f"actions/variables/{SWITCH}"),
    GENERATE,
]
POOR_ANSWERS = {
    "silence": (1, b""),
    "nonsense": (0, b"nonsense"),
    "another shape": (0, told_by_gh("200 OK", {"message": "?"})),
    "a list": (0, told_by_gh("200 OK", ["?"])),
    "nothing": (0, told_by_gh("200 OK", None)),
    "an error": (1, told_by_gh("502 Bad Gateway", {"message": "?"})),
    "not found": (1, told_by_gh("404 Not Found", {"message": "?"})),
    "not changed": (1, told_by_gh("304 Not Modified")),
}


class TestADoubtfulGitHub:
    @pytest.mark.parametrize("answer", POOR_ANSWERS)
    @pytest.mark.parametrize("question", QUESTIONS, ids=" ".join)
    def test_any_poor_answer_gives_no_runner(self, served, question, answer):
        def spoil():
            served.github.instead[question] = POOR_ANSWERS[answer]

        served.world.at(30, spoil)

        with suppress(GitHubError, MustStopError):
            served.registrar.look()
            served.registrar.look()

        if question != ("GET", "actions/runs"):
            assert not any(
                channel.configurations for channel in served.keeper.channels
            )
            assert served.keeper.vms == set()

    @pytest.mark.parametrize("answer", POOR_ANSWERS)
    @pytest.mark.parametrize("question", QUESTIONS[:6], ids=" ".join)
    def test_a_poor_answer_at_first_gives_no_machine(
        self, served, question, answer
    ):
        served.github.instead[question] = POOR_ANSWERS[answer]

        with suppress(GitHubError, MustStopError):
            served.registrar.look()

        assert served.keeper.requests == []

    def test_a_stop_during_the_registration_gives_no_configuration(
        self, served
    ):
        served.github.just_before(*GENERATE, served.asks_to_stop)

        served.registrar.look()

        assert served.github.registered
        assert served.keeper.channels[0].configurations == []
        assert served.github.runners == []

    def test_a_slow_last_look_registers_nothing(self, served):
        served.world.at(59, lambda: setattr(served.github, "each_takes", 11))

        served.registrar.look()

        assert _no_runner(served)
        assert served.reasons == [Obstacle.TOO_SLOW.value]

    def test_ten_minutes_of_silence_end_the_machine_and_the_service(
        self, served
    ):
        served.the_job_runs_for(3000)
        served.world.at(120, lambda: setattr(served.github, "silent", True))

        with pytest.raises(MustStopError) as stopped:
            served.registrar.look()

        assert stopped.value.cause is Obstacle.GITHUB_IS_SILENT
        assert served.keeper.vms == set()


class TestAfterTheMachine:
    def _look_until_settled(self, served):
        served.registrar.look()
        served.world.wait(70)
        served.registrar.look()

    def test_a_job_that_ended_before_its_first_step_was_refused(self, served):
        served.the_job_runs_for(
            30,
            "failure",
            steps=[
                {"name": "Set up job", "conclusion": "success"},
                {"name": "Set up runner", "conclusion": "failure"},
                {"name": "Run unit tests", "conclusion": "skipped"},
            ],
        )

        self._look_until_settled(served)

        assert served.records[-1]["result"] == "refused"
        assert served.reasons == [Obstacle.REFUSED_IN_THE_VM.value]

    @pytest.mark.parametrize("steps", [[], None, "?", [None]])
    def test_a_job_without_readable_steps_counts_as_refused(
        self, served, steps
    ):
        served.the_job_runs_for(30, "failure", steps=steps)

        self._look_until_settled(served)

        assert served.records[-1]["result"] == "refused"

    def test_a_failed_test_is_no_refusal(self, served):
        served.the_job_runs_for(300, "failure")

        self._look_until_settled(served)

        assert served.records[-1]["result"] == "failed"

    @pytest.mark.parametrize("reason", [Keepers.NONE, Keepers.VM_FAILED])
    def test_a_runner_that_another_job_took_counts_as_a_refusal(
        self, served, reason
    ):
        def configured(channel):
            channel.say(Word.STARTED)
            served.world.in_(20, lambda: channel.say(Word.ENDED, reason))

        served.keeper.when_configured = configured

        self._look_until_settled(served)

        assert served.records[-1]["result"] == "refused"
        assert served.reasons[-1] == Obstacle.RUNNER_LEFT_ITS_JOB.value

    def test_a_job_that_was_cancelled_before_it_began_is_no_refusal(
        self, served
    ):
        def configured(channel):
            channel.say(Word.STARTED)
            served.world.in_(20, lambda: _cancelled(served))

        served.keeper.when_configured = configured

        self._look_until_settled(served)

        assert served.github.runners == []
        assert served.keeper.vms == set()
        assert "refused" not in [each["result"] for each in served.records]

    @pytest.mark.parametrize(
        ("reason", "conclusion"),
        [
            (Keepers.NETWORK_CHANGED, "failure"),
            (Keepers.VPN_IS_UP, "failure"),
            (Keepers.NONE, "cancelled"),
        ],
    )
    def test_an_everyday_end_before_the_first_step_is_no_refusal(
        self, served, reason, conclusion
    ):
        def configured(channel):
            channel.say(Word.STARTED)
            served.world.in_(10, served.github.take_the_job)
            served.world.in_(
                20, lambda: served.github.end_the_job(conclusion, steps=[])
            )
            served.world.in_(25, lambda: channel.say(Word.ENDED, reason))

        served.keeper.when_configured = configured

        self._look_until_settled(served)

        assert served.records[-1]["result"] == "ended from outside"

    def test_a_runner_whose_name_comes_late_keeps_its_job(self, served):
        def configured(channel):
            channel.say(Word.STARTED)
            served.world.in_(
                10, lambda: served.github.job.update(status="in_progress")
            )
            served.world.in_(100, served.github.take_the_job)
            served.world.in_(300, served.github.end_the_job)
            served.world.in_(305, lambda: channel.say(Word.ENDED))

        served.keeper.when_configured = configured

        self._look_until_settled(served)

        assert served.records[-1]["result"] == "passed"

    @pytest.mark.parametrize("places", [[f"job-{JOB_NUMBER}"], None])
    def test_a_machine_that_may_still_be_made_is_told(self, served, places):
        served.keeper.places = places

        served.registrar.look()

        assert served.reasons == [Obstacle.MACHINE_MAY_STAY.value]

    def test_a_keeper_that_cannot_say_whether_it_deleted_is_told(self, served):
        served.world.at(365, lambda: setattr(served.keeper, "is_there", False))

        served.registrar.look()

        assert served.reasons == [Obstacle.MACHINE_MAY_STAY.value]

    def test_a_machine_that_hangs_is_ended(self, served):
        served.the_job_runs_for(10**6)

        served.registrar.look()

        assert served.keeper.vms == set()
        assert 65 * 60 < served.world.passed < 70 * 60

    def test_a_machine_that_outlives_its_job_is_ended(self, served):
        served.the_job_runs_for(100)
        end = served.keeper.when_configured

        def deaf(channel):
            end(channel)
            channel.say = lambda *_: None

        served.keeper.when_configured = deaf

        served.registrar.look()

        assert served.keeper.vms == set()
        assert served.world.passed < 10 * 60


def _each_look_finds_a_refused_job(served, count, minutes_between=0):
    for number in range(count):
        served.github.jobs = [
            served.github.new_job(
                8000 + number,
                labels=[LABEL.replace("-unit", "-other")],
            )
        ]
        served.github.job["created_at"] = text_of(served.world.now())
        served.registrar.look()
        served.registrar.look()
        served.world.wait(minutes_between * 60)


class TestThreeRefusals:
    def test_two_go_on_and_the_third_stops(self, served):
        _each_look_finds_a_refused_job(served, 2)

        with pytest.raises(MustStopError) as stopped:
            _each_look_finds_a_refused_job(served, 3)

        assert stopped.value.cause is Obstacle.THREE_REFUSALS

    def test_three_within_more_than_an_hour_go_on(self, served):
        _each_look_finds_a_refused_job(served, 5, minutes_between=31)

    def test_a_job_counts_once_however_often_it_is_seen(self, served):
        _unknown_job(served)

        for _ in range(5):
            served.registrar.look()

        assert len(served.records) == 1

    @pytest.mark.parametrize("case", REFUSED_WITHOUT_BLAME)
    def test_a_push_or_a_newer_state_does_not_count(self, served, case):
        change, _ = REFUSED_WITHOUT_BLAME[case]
        change(served)

        for number in range(5):
            served.github.jobs[0]["id"] = 8000 + number
            served.registrar.look()

        assert len(served.records) == 5

    def test_a_refusal_in_the_machine_counts_with_the_others(self, served):
        _each_look_finds_a_refused_job(served, 2)
        served.github.jobs = [served.github.new_job(9000)]
        served.the_job_runs_for(30, "failure", steps=[])

        with pytest.raises(MustStopError) as stopped:
            served.registrar.look()
            served.world.wait(70)
            served.registrar.look()

        assert stopped.value.cause is Obstacle.THREE_REFUSALS


class TestTheConfigurationIsASecret:
    def test_it_is_in_no_argument_file_log_or_line(self, served):
        served.registrar.look()
        served.registrar.look()

        assert served.keeper.channels[0].configurations == [SECRET.encode()]
        assert SECRET not in json.dumps(served.github.words)
        assert SECRET not in text_under(served.folder)
        assert SECRET not in "\n".join(served.lines)
        assert SECRET not in repr(served.registrar)

    def test_it_is_in_no_error(self, served):
        def leave(channel):
            channel.leave()

        served.keeper.when_configured = leave

        served.registrar.look()

        assert SECRET not in "\n".join(served.lines)
        assert SECRET not in text_under(served.folder)
