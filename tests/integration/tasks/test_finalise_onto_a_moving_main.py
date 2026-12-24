import pytest

from tasks.release import prerelease_finalise, release_finalise
from tasks.shared.main_publication import (
    PushOutcomeUnknownError,
    PushRefusedError,
)
from tests.integration.tasks.moving_main import (
    RELEASE_TAG,
    ReleaseRemote,
    assert_failed_without_a_release,
    assert_published_uncontended,
)


@pytest.fixture(
    params=[prerelease_finalise, release_finalise],
    ids=["prerelease", "release"],
)
def finalise_task(request):
    return request.param


@pytest.fixture
def remote(tmp_path, monkeypatch) -> ReleaseRemote:
    return ReleaseRemote.seeded(tmp_path, monkeypatch)


def test_an_unmoved_main_gets_the_built_commit_in_one_push(
    remote, finalise_task
):
    checkout = remote.checkout()

    outcome = checkout.finalise(finalise_task)

    assert_published_uncontended(outcome, remote)


def test_an_existing_tag_fails_after_one_push_without_a_release(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.tag(RELEASE_TAG)
    main_before = remote.main

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(outcome, remote, PushRefusedError, pushes=1)
    assert f"refs/tags/{RELEASE_TAG}" in str(outcome.error)
    assert "already exists" in str(outcome.error)
    assert remote.main == main_before


def test_a_hook_rejection_fails_after_one_push_without_a_release(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.decline_push(1, "main is frozen for maintenance")
    main_before = remote.main

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(outcome, remote, PushRefusedError, pushes=1)
    assert "pre-receive hook declined" in str(outcome.error)
    assert remote.main == main_before
    assert remote.tag_object(RELEASE_TAG) is None


def test_a_dropped_connection_reports_an_unknown_outcome_without_a_release(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.drop_push(1)
    main_before = remote.main

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(
        outcome, remote, PushOutcomeUnknownError, pushes=1
    )
    assert f"exited {outcome.commands.pushes[0].exited}" in str(outcome.error)
    assert RELEASE_TAG in str(outcome.error)
    assert remote.main == main_before
    assert remote.tag_object(RELEASE_TAG) is None
