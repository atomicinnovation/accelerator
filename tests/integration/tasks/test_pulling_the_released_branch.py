import pytest
from invoke import UnexpectedExit

from tasks.release import prerelease_finalise, release_finalise
from tasks.shared.main_publication import PushRefusedError
from tests.integration.tasks.moving_main import (
    RELEASE_TAG,
    ReleaseRemote,
    assert_failed_without_a_release,
    assert_published_as_merge_onto,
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


def test_a_pull_brings_the_checkout_to_the_newest_main(remote):
    checkout = remote.checkout()
    tip = remote.advance_main_with_pull_request()

    checkout.prepare_from_the_newest_main()

    assert checkout.head == tip


def test_a_pull_fetches_no_branch_but_its_own(remote):
    checkout = remote.checkout()
    other = remote.push_branch("ci-experiment/one/baseline/1")
    tip = remote.advance_main()

    checkout.pull()

    assert checkout.head == tip
    assert not checkout.holds(other)
    assert checkout.refs("refs/remotes/origin/ci-experiment") == []


def test_a_pull_takes_the_branch_and_never_a_tag_of_its_name(remote):
    checkout = remote.checkout()
    branch_tip = remote.advance_main()
    remote.tag("main", on=remote.push_branch("unreviewed", leaving="main"))

    checkout.pull()

    assert checkout.head == branch_tip


def test_a_pull_fetches_no_tags(remote):
    checkout = remote.checkout()
    remote.advance_main()
    remote.tag("v1.2.3-pre.3")

    checkout.pull()

    assert checkout.refs("refs/tags") == []


def test_a_pull_on_no_branch_fails(remote):
    checkout = remote.checkout()
    checkout.detach()

    with pytest.raises(UnexpectedExit):
        checkout.pull()


def test_a_release_prepared_from_a_pulled_main_is_published(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.push_branch("ci-experiment/one/baseline/1")
    remote.advance_main_with_pull_request()
    checkout.prepare_from_the_newest_main()

    outcome = checkout.finalise(finalise_task)

    assert_published_uncontended(outcome, remote)


def test_a_release_prepared_from_a_pulled_main_merges_onto_a_moved_one(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.push_branch("ci-experiment/one/baseline/1")
    remote.advance_main_with_pull_request()
    checkout.prepare_from_the_newest_main()
    tip = remote.advance_main_with_pull_request(branch="later")

    outcome = checkout.finalise(finalise_task)

    assert_published_as_merge_onto(outcome, remote, checkout, tip)


def test_a_release_of_an_existing_version_is_refused_without_its_tag_locally(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.advance_main()
    remote.tag(RELEASE_TAG)
    tag_before = remote.tag_object(RELEASE_TAG)
    checkout.prepare_from_the_newest_main()

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(
        outcome, remote, PushRefusedError, pushes=1, tag_before=tag_before
    )
