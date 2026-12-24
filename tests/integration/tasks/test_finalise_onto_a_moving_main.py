import pytest

from tasks.release import prerelease_finalise, release_finalise
from tasks.shared.main_publication import (
    BuiltCommitConflictsWithMainError,
    MainChangedAFrozenFileError,
    MainHistoryRewrittenError,
    MainKeptMovingError,
    PushOutcomeUnknownError,
    PushRefusedError,
)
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


def test_main_advanced_by_one_commit_gets_a_merge_of_the_built_commit(
    remote, finalise_task
):
    checkout = remote.checkout()
    tip = remote.advance_main()

    outcome = checkout.finalise(finalise_task)

    assert_published_as_merge_onto(outcome, remote, checkout, tip)
    assert "[rejected] (fetch first)" in outcome.commands.pushes[0].stdout


def test_a_pull_request_and_twenty_commits_on_main_merge_without_deepening(
    remote, finalise_task
):
    checkout = remote.checkout()
    shallow_before = checkout.shallow
    tip = remote.advance_main_with_pull_request(
        branch_commits=3, rooted_below=10, then_commits=20
    )

    outcome = checkout.finalise(finalise_task)

    assert_published_as_merge_onto(outcome, remote, checkout, tip)
    assert checkout.shallow == shallow_before


def test_a_non_fast_forward_rejection_takes_the_merge_path(
    remote, finalise_task
):
    checkout = remote.checkout()
    tip = remote.advance_main()
    checkout.fetch_main_into_a_ref()

    outcome = checkout.finalise(finalise_task)

    assert "[rejected] (non-fast-forward)" in (
        outcome.commands.pushes[0].stdout
    )
    assert_published_as_merge_onto(outcome, remote, checkout, tip)


def test_a_clean_change_to_a_bump_owned_file_is_merged(remote, finalise_task):
    checkout = remote.checkout()
    described = remote.upstream_file("plugin.json").replace(
        "Development phases for Claude Code", "Phased development"
    )
    tip = remote.advance_main(changes={"plugin.json": described})

    outcome = checkout.finalise(finalise_task)

    assert_published_as_merge_onto(outcome, remote, checkout, tip)


def test_main_moving_while_the_push_is_in_flight_takes_the_merge_path(
    remote, finalise_task
):
    checkout = remote.checkout()
    tip = remote.advance_main_while_push_in_flight(1)

    outcome = checkout.finalise(finalise_task)

    assert "[remote rejected]" in outcome.commands.pushes[0].stdout
    assert_published_as_merge_onto(outcome, remote, checkout, tip)


def test_main_moving_before_three_pushes_succeeds_on_the_fourth_push(
    remote, finalise_task
):
    checkout = remote.checkout()
    tips = [remote.advance_main_before_push(push) for push in (1, 2, 3)]

    outcome = checkout.finalise(finalise_task)

    assert remote.pushes == 4
    for tip in tips:
        assert f"main moved; merging into {tip}" in outcome.stdout
    assert_published_as_merge_onto(outcome, remote, checkout, tips[-1])
    assert (
        len(remote.merges_into_main_by(f"Merge {RELEASE_TAG} into main")) == 1
    )


def test_main_moving_before_every_push_fails_saying_it_kept_moving(
    remote, finalise_task
):
    checkout = remote.checkout()
    tips = [remote.advance_main_before_push(push) for push in (1, 2, 3, 4)]

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(
        outcome, remote, MainKeptMovingError, pushes=4
    )
    assert str(outcome.error).startswith("main kept moving")
    assert remote.main == tips[-1]
    assert remote.tag_object(RELEASE_TAG) is None


def test_a_rewritten_main_fails_without_merging(remote, finalise_task):
    checkout = remote.checkout()
    rewritten = remote.rewrite_main_before_push(1)

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(
        outcome, remote, MainHistoryRewrittenError, pushes=1
    )
    assert remote.main == rewritten
    assert remote.tag_object(RELEASE_TAG) is None
    assert remote.merges_into_main_by(f"Merge {RELEASE_TAG}") == []


def test_a_hook_rejection_after_a_merge_fails_after_two_pushes(
    remote, finalise_task
):
    checkout = remote.checkout()
    tip = remote.advance_main_before_push(1)
    remote.decline_push(2, "main is frozen for maintenance")

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(outcome, remote, PushRefusedError, pushes=2)
    assert len(outcome.commands.fetches) == 1
    assert remote.main == tip
    assert remote.tag_object(RELEASE_TAG) is None


def test_an_existing_tag_with_a_moved_main_fails_after_one_push(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.advance_main()
    remote.tag(RELEASE_TAG)

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(outcome, remote, PushRefusedError, pushes=1)
    assert outcome.commands.fetches == []


def _plugin_json_at_another_version(remote) -> dict[str, str]:
    bumped = remote.upstream_file("plugin.json").replace(
        '"version": "1.2.3-pre.3"', '"version": "1.2.3-pre.9"'
    )
    return {"plugin.json": bumped}


def test_a_conflicting_advance_fails_naming_the_paths(remote, finalise_task):
    checkout = remote.checkout()
    tip = remote.advance_main(changes=_plugin_json_at_another_version(remote))

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(
        outcome, remote, BuiltCommitConflictsWithMainError, pushes=1
    )
    assert f"conflicts with main at {tip} in: plugin.json;" in str(
        outcome.error
    )
    assert remote.main == tip
    assert remote.tag_object(RELEASE_TAG) is None


def test_a_clean_then_conflicting_advance_names_the_paths_after_two_pushes(
    remote, finalise_task
):
    checkout = remote.checkout()
    remote.advance_main_before_push(1)
    tip = remote.advance_main_before_push(
        2, changes=_plugin_json_at_another_version(remote)
    )

    outcome = checkout.finalise(finalise_task)

    assert_failed_without_a_release(
        outcome, remote, BuiltCommitConflictsWithMainError, pushes=2
    )
    assert f"conflicts with main at {tip} in: plugin.json;" in str(
        outcome.error
    )
    assert remote.main == tip
    assert remote.tag_object(RELEASE_TAG) is None


def _changelog_with_a_new_entry(remote) -> dict[str, str]:
    changelog = remote.upstream_file("CHANGELOG.md").replace(
        "### Added\n\n", "### Added\n\n- Merged mid-compile\n", 1
    )
    return {"CHANGELOG.md": changelog}


def test_a_stable_release_refuses_a_main_whose_changelog_moved(remote):
    checkout = remote.checkout()
    tip = remote.advance_main(changes=_changelog_with_a_new_entry(remote))

    outcome = checkout.finalise(release_finalise)

    assert_failed_without_a_release(
        outcome, remote, MainChangedAFrozenFileError, pushes=1
    )
    assert "CHANGELOG.md" in str(outcome.error)
    assert tip in str(outcome.error)
    assert "nothing was pushed and no release was created" in str(outcome.error)
    assert remote.main == tip
    assert remote.tag_object(RELEASE_TAG) is None


def test_a_stable_release_refuses_a_changelog_moved_on_a_retry(remote):
    checkout = remote.checkout()
    remote.advance_main_before_push(1)
    tip = remote.advance_main_before_push(
        2, changes=_changelog_with_a_new_entry(remote)
    )

    outcome = checkout.finalise(release_finalise)

    assert_failed_without_a_release(
        outcome, remote, MainChangedAFrozenFileError, pushes=2
    )
    assert remote.main == tip
    assert remote.tag_object(RELEASE_TAG) is None


def test_a_prerelease_merges_a_main_whose_changelog_moved(remote):
    checkout = remote.checkout()
    tip = remote.advance_main(changes=_changelog_with_a_new_entry(remote))

    outcome = checkout.finalise(prerelease_finalise)

    assert_published_as_merge_onto(outcome, remote, checkout, tip)
