import json

import pytest

from tasks.mac_vm.guest import job
from tasks.mac_vm.rules import Reason
from tests.unit.tasks.mac_vm.prepared_guest import PreparedGuest
from tests.unit.tasks.mac_vm.recorded import (
    RUN,
    SOMEBODY_ELSE,
)


@pytest.fixture
def guest(tmp_path) -> PreparedGuest:
    return PreparedGuest(tmp_path)


def _refuses(guest: PreparedGuest, reason: str) -> None:
    assert guest.run_a_job() == -9
    assert not guest.a_step_ran
    assert guest.said == f"This runner refuses the job: {reason}\n"


def test_the_chosen_job_of_an_allowed_person_runs(guest):
    assert guest.run_a_job() == 0
    assert guest.a_step_ran
    assert guest.said == ""


def test_a_job_of_another_person_ends_with_its_worker(guest):
    guest.event["sender"]["id"] = SOMEBODY_ELSE

    _refuses(guest, Reason.NOT_ALLOWED)


@pytest.mark.parametrize(
    "base",
    [
        {"ref": "another-branch"},
        {"repo": {"full_name": "somebody/accelerator"}},
    ],
)
def test_the_chosen_job_with_another_base_is_refused(guest, base):
    guest.event["pull_request"]["base"] |= base

    _refuses(guest, Reason.ANOTHER_BASE)


@pytest.mark.parametrize(
    "other", [{"run": RUN + 1}, {"commit": "a" * 40}, {"job": "test-e2e"}]
)
def test_an_allowed_job_that_was_not_chosen_is_refused(guest, other):
    guest.chosen |= other

    _refuses(guest, Reason.NOT_THE_CHOSEN_JOB)


@pytest.mark.parametrize("chosen", [None, {}, [], "text", {"run": None}])
def test_without_a_chosen_job_every_job_is_refused(guest, chosen):
    guest.chosen = chosen

    assert guest.run_a_job() == -9
    assert not guest.a_step_ran


@pytest.mark.parametrize(
    "text",
    [
        "no file",
        "{",
        pytest.param("[" * 100_000, id="nested too deep"),
        "null",
        "[]",
        '"allowed"',
    ],
)
def test_an_event_that_cannot_be_read_is_refused(guest, text):
    guest.event_text = text

    assert guest.run_a_job() == -9
    assert not guest.a_step_ran


def test_an_event_without_a_field_is_refused(guest):
    del guest.event["pull_request"]["user"]

    _refuses(guest, Reason.UNKNOWN_PERSON)


def test_an_unexpected_error_is_a_refusal(guest):
    (guest.folder / "mac_vm/rules.py").write_text("raise RuntimeError\n")

    _refuses(guest, "the start check failed")


@pytest.mark.parametrize(
    "missing",
    ["start_check.py", "mac_vm/start_check.py", "mac_vm/allowed.py"],
)
def test_a_missing_file_is_a_refusal(guest, missing):
    (guest.folder / missing).unlink()

    _refuses(guest, "the start check failed")


def test_a_missing_python_is_a_refusal(guest):
    guest.python = str(guest.folder / "no-python")

    _refuses(guest, "the start check failed")


def test_no_text_of_the_event_reaches_the_log(guest):
    guest.event["action"] = "::warning::allowed"

    _refuses(guest, Reason.ANOTHER_ACTION)


@pytest.mark.parametrize("is_chosen", [True, False])
def test_the_keepers_rehearsal_sees_this_check_refuse(guest, is_chosen):
    guest.write_the_hook()
    if is_chosen:
        job.choose(guest.folder, json.dumps(guest.chosen).encode())

    assert job.rehearse_refusal(guest.folder, None, seconds=20) == "refused"
