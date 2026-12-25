from dataclasses import dataclass, field

import pytest

from tasks.shared.main_publication import (
    BuiltCommit,
    BuiltCommitConflictsWithMainError,
    CheckoutCommandError,
    Conflicted,
    FrozenFiles,
    GitFailedAfterARejectionError,
    LocalCheckoutNotAdvancedError,
    MainAlreadyHoldsTheBuiltCommitError,
    MainChangedAFrozenFileError,
    MainCouldNotBeFetchedError,
    MainHistoryRewrittenError,
    MainKeptMovingError,
    MainPublicationError,
    MainUpdate,
    Merged,
    PublishedMain,
    PushOutcomeUnknownError,
    PushRefusedError,
    ReleaseKind,
    ReleaseNotPublishedError,
    publish_onto_main,
    reporting_an_unfinished_release,
)
from tasks.shared.push_report import PushReport

BUILT_SHA = "b" * 40
PARENT_SHA = "a" * 40
FIRST_TIP = "1" * 40
SECOND_TIP = "2" * 40
THIRD_TIP = "3" * 40
FOURTH_TIP = "4" * 40
TAG = "v1.2.3"
TAG_REF = f"refs/tags/{TAG}"

ACCEPTED = (
    " \tHEAD:refs/heads/main\taaaaaaa..bbbbbbb\n"
    f"*\t{TAG_REF}:{TAG_REF}\t[new tag]"
)
MAIN_MOVED = (
    "!\tHEAD:refs/heads/main\t[rejected] (fetch first)\n"
    f"!\t{TAG_REF}:{TAG_REF}\t[rejected] (atomic push failed)"
)
MAIN_MAY_HAVE_MOVED = (
    "!\tHEAD:refs/heads/main\t[remote rejected] (atomic transaction failed)\n"
    f"!\t{TAG_REF}:{TAG_REF}\t[remote rejected] (atomic transaction failed)"
)
TAG_EXISTS = (
    "!\tHEAD:refs/heads/main\t[rejected] (atomic push failed)\n"
    f"!\t{TAG_REF}:{TAG_REF}\t[rejected] (already exists)"
)
HOOK_DECLINED = (
    "!\tHEAD:refs/heads/main\t[remote rejected] (pre-receive hook declined)\n"
    f"!\t{TAG_REF}:{TAG_REF}\t[remote rejected] (pre-receive hook declined)"
)
TAG_UNREPORTED = (
    " \tHEAD:refs/heads/main\taaaaaaa..bbbbbbb\n"
    f"!\t{TAG_REF}:{TAG_REF}\t[remote failure] (remote failed to report status)"
)

NOTHING_FROZEN = ReleaseKind(frozen=None)
CHANGELOG_FROZEN = ReleaseKind(
    frozen=FrozenFiles(
        paths=("CHANGELOG.md",),
        why="prepare filed every unreleased entry under the release",
    )
)
LOCKFILE_FROZEN = ReleaseKind(
    frozen=FrozenFiles(paths=("cli/Cargo.lock",), why="the lock was frozen")
)


RECOVERY = (
    'see "Recovering a release finalise left unfinished" in tasks/README.md'
)


POST_STABLE_SKIPPED = (
    "a stable release also skipped its post-stable prerelease, which the "
    "next push to main cuts"
)


def built() -> BuiltCommit:
    return BuiltCommit(sha=BUILT_SHA, parent=PARENT_SHA, tag=TAG)


def merge_onto(tip: str) -> str:
    return f"merge-of-{BUILT_SHA[:7]}-onto-{tip[:7]}"


@dataclass
class ScriptedCheckout:
    replies: list[tuple[str, int]]
    tips: list[str] = field(default_factory=list)
    rewritten: set[str] = field(default_factory=set)
    holding_built: set[str] = field(default_factory=set)
    changed: dict[str, tuple[str, ...]] = field(default_factory=dict)
    conflicts: dict[str, tuple[str, ...]] = field(default_factory=dict)
    failing: dict[str, Exception] = field(default_factory=dict)
    pushed: list[tuple[MainUpdate, str]] = field(default_factory=list)
    fetches: int = 0
    containment_checks: list[tuple[str, str]] = field(default_factory=list)
    diffs: list[tuple[str, str, tuple[str, ...]]] = field(default_factory=list)
    merges: list[tuple[str, str, str]] = field(default_factory=list)
    fast_forwards: list[str] = field(default_factory=list)

    def _fail_if_scripted(self, operation: str) -> None:
        if operation in self.failing:
            raise self.failing[operation]

    def push(self, update: MainUpdate, tag: str) -> PushReport:
        self.pushed.append((update, tag))
        porcelain, exited = self.replies.pop(0)
        return PushReport.of(porcelain, exited, f"refs/tags/{tag}")

    def fetch_main(self) -> str:
        self._fail_if_scripted("fetch_main")
        self.fetches += 1
        return self.tips.pop(0)

    def contains(self, tip: str, commit: str) -> bool:
        self._fail_if_scripted("contains")
        self.containment_checks.append((tip, commit))
        if commit == BUILT_SHA:
            return tip in self.holding_built
        return tip not in self.rewritten

    def files_changed(
        self, base: str, tip: str, paths: tuple[str, ...]
    ) -> tuple[str, ...]:
        self._fail_if_scripted("files_changed")
        self.diffs.append((base, tip, paths))
        return tuple(p for p in self.changed.get(tip, ()) if p in paths)

    def merge_onto(
        self, tip: str, commit: str, message: str
    ) -> Merged | Conflicted:
        self._fail_if_scripted("merge_onto")
        self.merges.append((tip, commit, message))
        if tip in self.conflicts:
            return Conflicted(paths=self.conflicts[tip])
        return Merged(commit=merge_onto(tip))

    def fast_forward_to(self, commit: str) -> None:
        self._fail_if_scripted("fast_forward_to")
        self.fast_forwards.append(commit)


@dataclass
class Publication:
    checkout: ScriptedCheckout
    announcements: list[str] = field(default_factory=list)

    def run(self, kind: ReleaseKind = NOTHING_FROZEN) -> PublishedMain:
        return publish_onto_main(
            self.checkout, built(), kind, self.announcements.append
        )


def publication(**script) -> Publication:
    return Publication(checkout=ScriptedCheckout(**script))


class TestAnUncontendedPublication:
    def test_one_accepted_push_publishes_the_built_commit(self):
        publishing = publication(replies=[(ACCEPTED, 0)])

        published = publishing.run()

        assert published == PublishedMain(
            update=MainUpdate(
                commit=BUILT_SHA, based_on=PARENT_SHA, merges=False
            )
        )
        assert published.tip == BUILT_SHA
        assert not published.merged
        assert publishing.checkout.pushed == [(published.update, TAG)]
        assert publishing.checkout.fetches == 0
        assert publishing.announcements == []


class TestARefusedPush:
    @pytest.mark.parametrize(
        ("porcelain", "named"),
        [
            (TAG_EXISTS, f"{TAG_REF} [rejected] (already exists)"),
            (
                HOOK_DECLINED,
                "refs/heads/main [remote rejected] (pre-receive hook declined)",
            ),
        ],
    )
    def test_names_every_rejected_ref_and_its_reason(self, porcelain, named):
        publishing = publication(replies=[(porcelain, 1)])

        with pytest.raises(PushRefusedError) as refused:
            publishing.run()

        assert named in str(refused.value)
        assert "nothing was pushed and no release was created" in str(
            refused.value
        )
        assert len(publishing.checkout.pushed) == 1
        assert publishing.checkout.fetches == 0

    def test_names_both_refs_when_both_are_rejected(self):
        publishing = publication(replies=[(TAG_EXISTS, 1)])

        with pytest.raises(PushRefusedError) as refused:
            publishing.run()

        message = str(refused.value)
        assert "refs/heads/main [rejected] (atomic push failed)" in message
        assert f"{TAG_REF} [rejected] (already exists)" in message


class TestAPushOfUnknownOutcome:
    @pytest.mark.parametrize(
        ("porcelain", "exited"),
        [("", 128), (TAG_UNREPORTED, 1)],
        ids=["no status lines", "a ref the remote never reported"],
    )
    def test_is_reported_as_unknown(self, porcelain, exited):
        publishing = publication(replies=[(porcelain, exited)])

        with pytest.raises(PushOutcomeUnknownError) as unknown:
            publishing.run()

        assert unknown.value.built == built()
        assert unknown.value.report.exited == exited
        message = str(unknown.value)
        assert f"exited {exited}" in message
        assert TAG in message
        assert "authentication or connection failure before transfer" in (
            message
        )
        assert "nothing was published" in message
        assert f"If the remote holds {TAG}, do not re-run" in message
        assert "a maintainer creates it by hand" in message
        assert "nothing was pushed" not in message
        assert not message.startswith("nothing")

    @pytest.mark.parametrize(
        ("replies", "tips", "pushed_main"),
        [
            ([("", 128)], [], BUILT_SHA),
            ([(MAIN_MOVED, 1), ("", 128)], [FIRST_TIP], merge_onto(FIRST_TIP)),
        ],
        ids=["the built commit", "a merge onto a moved main"],
    )
    def test_names_the_main_commit_it_tried_to_push(
        self, replies, tips, pushed_main
    ):
        publishing = publication(replies=replies, tips=tips)

        with pytest.raises(PushOutcomeUnknownError) as unknown:
            publishing.run()

        assert f"main at {pushed_main}" in str(unknown.value)

    def test_says_how_to_check_the_remote_and_recover(self):
        publishing = publication(replies=[("", 128)])

        with pytest.raises(PushOutcomeUnknownError) as unknown:
            publishing.run()

        message = str(unknown.value)
        assert (
            f"git ls-remote origin refs/heads/main refs/tags/{TAG}" in message
        )
        assert RECOVERY in message


class TestAMovedMain:
    def test_merges_the_built_commit_onto_the_fetched_tip(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1), (ACCEPTED, 0)], tips=[FIRST_TIP]
        )

        published = publishing.run()

        checkout = publishing.checkout
        assert checkout.fetches == 1
        assert checkout.merges == [
            (FIRST_TIP, BUILT_SHA, f"Merge {TAG} into main [skip ci]")
        ]
        assert checkout.pushed[1] == (
            MainUpdate(
                commit=merge_onto(FIRST_TIP), based_on=FIRST_TIP, merges=True
            ),
            TAG,
        )
        assert publishing.announcements == [
            f"main moved; merging into {FIRST_TIP}"
        ]
        assert published.merged
        assert published.tip == merge_onto(FIRST_TIP)

    def test_stops_after_four_pushes_saying_main_kept_moving(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)] * 5,
            tips=[FIRST_TIP, SECOND_TIP, THIRD_TIP, FOURTH_TIP],
        )

        with pytest.raises(MainKeptMovingError) as kept_moving:
            publishing.run()

        checkout = publishing.checkout
        assert len(checkout.pushed) == 4
        assert checkout.fetches == 4
        assert len(checkout.merges) == 3
        assert str(kept_moving.value).startswith("main kept moving")

    def test_succeeds_on_the_fourth_push_merging_onto_the_newest_tip(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)] * 3 + [(ACCEPTED, 0)],
            tips=[FIRST_TIP, SECOND_TIP, THIRD_TIP],
        )

        published = publishing.run()

        checkout = publishing.checkout
        assert len(checkout.pushed) == 4
        assert publishing.announcements == [
            f"main moved; merging into {tip}"
            for tip in (FIRST_TIP, SECOND_TIP, THIRD_TIP)
        ]
        assert [(tip, commit) for tip, commit, _ in checkout.merges] == [
            (FIRST_TIP, BUILT_SHA),
            (SECOND_TIP, BUILT_SHA),
            (THIRD_TIP, BUILT_SHA),
        ]
        assert published.tip == merge_onto(THIRD_TIP)

    def test_a_refusal_after_a_merge_is_not_retried(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1), (HOOK_DECLINED, 1)], tips=[FIRST_TIP]
        )

        with pytest.raises(PushRefusedError):
            publishing.run()

        assert len(publishing.checkout.pushed) == 2
        assert publishing.checkout.fetches == 1

    def test_a_tip_still_at_the_pushs_base_means_main_did_not_move(self):
        publishing = publication(replies=[(MAIN_MOVED, 1)], tips=[PARENT_SHA])

        with pytest.raises(PushRefusedError) as refused:
            publishing.run()

        assert (
            f"a fetch found main still at {PARENT_SHA}, so main did not move"
        ) in str(refused.value)
        assert publishing.checkout.merges == []

    def test_a_tip_that_already_holds_the_built_commit_is_not_merged(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)],
            tips=[FIRST_TIP],
            holding_built={FIRST_TIP},
        )

        with pytest.raises(MainAlreadyHoldsTheBuiltCommitError):
            publishing.run()

        assert publishing.checkout.merges == []
        assert len(publishing.checkout.pushed) == 1

    def test_a_tip_that_no_longer_holds_the_base_is_refused(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)], tips=[FIRST_TIP], rewritten={FIRST_TIP}
        )

        with pytest.raises(MainHistoryRewrittenError) as rewritten:
            publishing.run()

        assert FIRST_TIP in str(rewritten.value)
        assert PARENT_SHA in str(rewritten.value)
        assert publishing.checkout.merges == []

    def test_a_retry_checks_the_previous_tip_is_still_held(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)] * 2,
            tips=[FIRST_TIP, SECOND_TIP],
            rewritten={SECOND_TIP},
        )

        with pytest.raises(MainHistoryRewrittenError) as rewritten:
            publishing.run()

        assert (SECOND_TIP, FIRST_TIP) in (
            publishing.checkout.containment_checks
        )
        assert rewritten.value.based_on == FIRST_TIP
        assert len(publishing.checkout.merges) == 1


class TestAPushRejectedWhileMainMayHaveMoved:
    def test_a_moved_tip_is_merged_and_pushed_again(self):
        publishing = publication(
            replies=[(MAIN_MAY_HAVE_MOVED, 1), (ACCEPTED, 0)],
            tips=[FIRST_TIP],
        )

        published = publishing.run()

        assert published.merged
        assert published.tip == merge_onto(FIRST_TIP)
        assert len(publishing.checkout.pushed) == 2
        assert publishing.announcements == [
            f"main moved; merging into {FIRST_TIP}"
        ]

    def test_an_unmoved_tip_refuses_the_push_after_one_fetch(self):
        publishing = publication(
            replies=[(MAIN_MAY_HAVE_MOVED, 1)], tips=[PARENT_SHA]
        )

        with pytest.raises(PushRefusedError) as refused:
            publishing.run()

        assert "so main did not move" in str(refused.value)
        assert publishing.checkout.fetches == 1
        assert publishing.checkout.merges == []

    def test_an_unmoved_tip_on_the_last_push_is_refused_not_kept_moving(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)] * 3 + [(MAIN_MAY_HAVE_MOVED, 1)],
            tips=[FIRST_TIP, SECOND_TIP, THIRD_TIP, THIRD_TIP],
        )

        with pytest.raises(PushRefusedError) as refused:
            publishing.run()

        assert not isinstance(refused.value, MainKeptMovingError)
        assert f"a fetch found main still at {THIRD_TIP}" in str(refused.value)
        assert len(publishing.checkout.pushed) == 4


class TestAConflictWithMain:
    def test_a_conflicting_first_merge_names_the_paths_after_one_push(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)],
            tips=[FIRST_TIP],
            conflicts={FIRST_TIP: ("plugin.json", "cli/Cargo.lock")},
        )

        with pytest.raises(BuiltCommitConflictsWithMainError) as conflicted:
            publishing.run()

        assert conflicted.value.built == built()
        assert conflicted.value.tip == FIRST_TIP
        assert conflicted.value.paths == ("plugin.json", "cli/Cargo.lock")
        assert str(conflicted.value) == (
            f"{TAG} conflicts with main at {FIRST_TIP} in: plugin.json, "
            "cli/Cargo.lock; nothing was pushed and no release was created"
        )
        assert len(publishing.checkout.pushed) == 1
        assert publishing.checkout.fetches == 1
        assert publishing.announcements == [
            f"main moved; merging into {FIRST_TIP}"
        ]

    def test_a_conflicting_second_merge_stops_after_two_pushes(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)] * 2,
            tips=[FIRST_TIP, SECOND_TIP],
            conflicts={SECOND_TIP: ("plugin.json",)},
        )

        with pytest.raises(BuiltCommitConflictsWithMainError) as conflicted:
            publishing.run()

        assert conflicted.value.tip == SECOND_TIP
        assert len(publishing.checkout.pushed) == 2
        assert publishing.checkout.fetches == 2


class TestGitFailingAfterARejection:
    def test_a_failed_fetch_says_main_could_not_be_fetched(self):
        cause = CheckoutCommandError("git fetch")
        publishing = publication(
            replies=[(MAIN_MOVED, 1)], failing={"fetch_main": cause}
        )

        with pytest.raises(MainCouldNotBeFetchedError) as failed:
            publishing.run()

        assert failed.value.__cause__ is cause

    @pytest.mark.parametrize(
        "operation", ["contains", "files_changed", "merge_onto"]
    )
    def test_any_later_git_failure_names_the_tip(self, operation):
        cause = CheckoutCommandError(f"git {operation}")
        publishing = publication(
            replies=[(MAIN_MOVED, 1)],
            tips=[FIRST_TIP],
            failing={operation: cause},
        )

        with pytest.raises(GitFailedAfterARejectionError) as failed:
            publishing.run(CHANGELOG_FROZEN)

        assert FIRST_TIP in str(failed.value)
        assert failed.value.__cause__ is cause
        assert len(publishing.checkout.pushed) == 1

    @pytest.mark.parametrize(
        "operation", ["fetch_main", "contains", "files_changed", "merge_onto"]
    )
    def test_a_failure_that_is_not_gits_propagates_unchanged(self, operation):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)],
            tips=[FIRST_TIP],
            failing={operation: KeyError(operation)},
        )

        with pytest.raises(KeyError):
            publishing.run(CHANGELOG_FROZEN)


class TestFrozenFiles:
    def test_a_frozen_file_changed_on_main_stops_before_merging(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)],
            tips=[FIRST_TIP],
            changed={FIRST_TIP: ("CHANGELOG.md",)},
        )

        with pytest.raises(MainChangedAFrozenFileError) as changed:
            publishing.run(CHANGELOG_FROZEN)

        message = str(changed.value)
        assert message.startswith("CHANGELOG.md changed on main")
        assert FIRST_TIP in message
        assert CHANGELOG_FROZEN.frozen is not None
        assert CHANGELOG_FROZEN.frozen.why in message
        assert len(publishing.checkout.pushed) == 1
        assert publishing.checkout.merges == []

    def test_names_whichever_file_the_kind_froze(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)],
            tips=[FIRST_TIP],
            changed={FIRST_TIP: ("cli/Cargo.lock", "CHANGELOG.md")},
        )

        with pytest.raises(MainChangedAFrozenFileError) as changed:
            publishing.run(LOCKFILE_FROZEN)

        assert changed.value.files == ("cli/Cargo.lock",)
        assert "CHANGELOG.md" not in str(changed.value)

    def test_a_kind_freezing_nothing_asks_for_no_changes_and_merges(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1), (ACCEPTED, 0)],
            tips=[FIRST_TIP],
            changed={FIRST_TIP: ("CHANGELOG.md",)},
        )

        assert publishing.run(NOTHING_FROZEN).merged
        assert publishing.checkout.diffs == []

    def test_a_frozen_file_changed_before_a_retry_stops_after_two_pushes(self):
        publishing = publication(
            replies=[(MAIN_MOVED, 1)] * 2,
            tips=[FIRST_TIP, SECOND_TIP],
            changed={SECOND_TIP: ("CHANGELOG.md",)},
        )

        with pytest.raises(MainChangedAFrozenFileError):
            publishing.run(CHANGELOG_FROZEN)

        checkout = publishing.checkout
        assert len(checkout.pushed) == 2
        assert [(base, tip) for base, tip, _ in checkout.diffs] == [
            (PARENT_SHA, FIRST_TIP),
            (PARENT_SHA, SECOND_TIP),
        ]


class TestSettlingTheCheckout:
    def test_a_merged_publication_fast_forwards_the_checkout(self):
        checkout = ScriptedCheckout(replies=[])
        merged = MainUpdate(commit=SECOND_TIP, based_on=FIRST_TIP, merges=True)

        PublishedMain(update=merged).settle(checkout)

        assert checkout.fast_forwards == [SECOND_TIP]

    def test_an_uncontended_publication_leaves_the_checkout_alone(self):
        checkout = ScriptedCheckout(replies=[])

        PublishedMain(update=MainUpdate.fast_forward_to(built())).settle(
            checkout
        )

        assert checkout.fast_forwards == []

    def test_a_failed_fast_forward_says_the_release_is_published(self):
        cause = CheckoutCommandError("git merge --ff-only")
        checkout = ScriptedCheckout(
            replies=[], failing={"fast_forward_to": cause}
        )
        merged = MainUpdate(commit=SECOND_TIP, based_on=FIRST_TIP, merges=True)

        with pytest.raises(LocalCheckoutNotAdvancedError) as not_advanced:
            PublishedMain(update=merged).settle(checkout)

        assert not isinstance(not_advanced.value, MainPublicationError)
        assert not_advanced.value.__cause__ is cause
        assert SECOND_TIP in str(not_advanced.value)


class TestReleasingFromThePublishedMain:
    def test_a_failed_release_says_main_and_the_tag_are_published(self):
        merged = MainUpdate(commit=SECOND_TIP, based_on=FIRST_TIP, merges=True)
        cause = RuntimeError("gh release create failed")

        with (
            pytest.raises(ReleaseNotPublishedError) as unfinished,
            reporting_an_unfinished_release(PublishedMain(merged), TAG),
        ):
            raise cause

        message = str(unfinished.value)
        assert unfinished.value.__cause__ is cause
        assert f"main is at {SECOND_TIP} and {TAG} is published" in message
        assert "do not re-run the release" in message
        assert RECOVERY in message
        assert POST_STABLE_SKIPPED in message
        assert "nothing was pushed" not in message

    def test_a_finished_release_passes_through(self):
        published = PublishedMain(MainUpdate.fast_forward_to(built()))

        with reporting_an_unfinished_release(published, TAG):
            pass


REFUSED_REPORT = PushReport.of(TAG_EXISTS, 1, TAG_REF)

FAILURES_THAT_PUSHED_NOTHING = [
    MainKeptMovingError(built(), pushes=4),
    MainChangedAFrozenFileError(
        built(), FIRST_TIP, ("CHANGELOG.md",), CHANGELOG_FROZEN.frozen
    ),
    MainHistoryRewrittenError(built(), PARENT_SHA, FIRST_TIP),
    MainCouldNotBeFetchedError(built()),
    GitFailedAfterARejectionError(built(), FIRST_TIP),
    BuiltCommitConflictsWithMainError(built(), FIRST_TIP, ("plugin.json",)),
    PushRefusedError(REFUSED_REPORT),
    PushRefusedError(REFUSED_REPORT, main_unmoved_at=PARENT_SHA),
]


FAILURES_THAT_MAY_HAVE_PUBLISHED = (
    MainAlreadyHoldsTheBuiltCommitError,
    PushOutcomeUnknownError,
)


def _subclasses(cls: type) -> set[type]:
    direct = set(cls.__subclasses__())
    return direct.union(*(_subclasses(each) for each in direct))


class TestWhatEachFailureSaysReachedTheRemote:
    def test_every_failure_is_classified_by_what_reached_the_remote(self):
        classified = {type(each) for each in FAILURES_THAT_PUSHED_NOTHING}
        classified |= set(FAILURES_THAT_MAY_HAVE_PUBLISHED)

        assert _subclasses(MainPublicationError) == classified

    @pytest.mark.parametrize(
        "failure",
        FAILURES_THAT_PUSHED_NOTHING,
        ids=lambda failure: type(failure).__name__,
    )
    def test_a_failure_before_any_publication_says_nothing_was_pushed(
        self, failure
    ):
        assert isinstance(failure, MainPublicationError)
        assert "nothing was pushed and no release was created" in str(failure)

    def test_main_already_holding_the_built_commit_says_it_is_published(self):
        failure = MainAlreadyHoldsTheBuiltCommitError(built(), FIRST_TIP)

        message = str(failure)
        assert isinstance(failure, MainPublicationError)
        assert "main and the tag are published" in message
        assert "Do not re-run" in message
        assert "a maintainer creates it by hand" in message
        assert RECOVERY in message
        assert BUILT_SHA in message
        assert "nothing was pushed" not in message

    def test_a_checkout_left_behind_says_not_to_re_run_the_release(self):
        failure = LocalCheckoutNotAdvancedError(FIRST_TIP)

        message = str(failure)
        assert "the release is published" in message
        assert "do not re-run the release" in message
        assert POST_STABLE_SKIPPED in message
        assert "nothing was pushed" not in message


class TestABuiltCommit:
    @pytest.mark.parametrize("tag", ["v1.2.3'", "v1.2 3", "1.2.3", "v1;rm"])
    def test_admits_only_a_release_tag(self, tag):
        with pytest.raises(ValueError, match="not a release tag"):
            BuiltCommit(sha=BUILT_SHA, parent=PARENT_SHA, tag=tag)

    def test_admits_a_prerelease_tag(self):
        assert BuiltCommit(
            sha=BUILT_SHA, parent=PARENT_SHA, tag="v1.2.3-pre.4"
        ).tag == ("v1.2.3-pre.4")

    def test_its_merge_into_main_skips_ci(self):
        assert built().merge_message == f"Merge {TAG} into main [skip ci]"
