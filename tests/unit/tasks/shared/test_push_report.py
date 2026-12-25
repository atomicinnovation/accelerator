import pytest

from tasks.shared.push_report import (
    PushReport,
    PushVerdict,
    Rejection,
    Unreported,
    Updated,
)

TAG_REF = "refs/tags/v1.2.3"
OLD = "1" * 40
NEW = "2" * 40
MERGE = "3" * 40

MAIN_FAST_FORWARDED = f" \tHEAD:refs/heads/main\t{OLD[:7]}..{NEW[:7]}"
MERGE_FAST_FORWARDED = f" \t{MERGE}:refs/heads/main\t{OLD[:7]}..{MERGE[:7]}"
TAG_CREATED = f"*\t{TAG_REF}:{TAG_REF}\t[new tag]"
MAIN_FETCH_FIRST = "!\tHEAD:refs/heads/main\t[rejected] (fetch first)"
MAIN_NON_FAST_FORWARD = "!\tHEAD:refs/heads/main\t[rejected] (non-fast-forward)"
MAIN_HOOK_DECLINED = (
    "!\tHEAD:refs/heads/main\t[remote rejected] (pre-receive hook declined)"
)
TAG_ATOMIC_FAILED = f"!\t{TAG_REF}:{TAG_REF}\t[rejected] (atomic push failed)"
TAG_ALREADY_EXISTS = f"!\t{TAG_REF}:{TAG_REF}\t[rejected] (already exists)"
TAG_HOOK_DECLINED = (
    f"!\t{TAG_REF}:{TAG_REF}\t[remote rejected] (pre-receive hook declined)"
)
TAG_UNREPORTED = (
    f"!\t{TAG_REF}:{TAG_REF}\t[remote failure] (remote failed to report status)"
)
MAIN_NO_MATCH = "!\tHEAD:refs/heads/main\t[no match]"


def porcelain(*lines: str) -> str:
    return "\n".join(["To file:///remote.git", *lines, "Done"]) + "\n"


def report(*lines: str, exited: int) -> PushReport:
    return PushReport.of(porcelain(*lines), exited, TAG_REF)


class TestAnAcceptedPush:
    @pytest.mark.parametrize(
        "main", [MAIN_FAST_FORWARDED, MERGE_FAST_FORWARDED]
    )
    def test_updating_main_and_creating_the_tag_is_accepted(self, main):
        assert report(main, TAG_CREATED, exited=0).verdict is (
            PushVerdict.ACCEPTED
        )

    def test_each_ref_is_read_as_updated(self):
        statuses = report(MAIN_FAST_FORWARDED, TAG_CREATED, exited=0).statuses

        assert [(s.destination, s.outcome) for s in statuses] == [
            ("refs/heads/main", Updated()),
            (TAG_REF, Updated()),
        ]

    def test_lines_that_are_not_ref_statuses_are_ignored(self):
        text = (
            "hint: Updates were rejected because the remote contains work\n"
            "To file:///remote.git\n"
            f"{MAIN_FAST_FORWARDED}\n"
            f"{TAG_CREATED}\n"
            "Done\n"
        )

        assert len(PushReport.of(text, 0, TAG_REF).statuses) == 2


class TestARefusedPush:
    @pytest.mark.parametrize(
        ("lines", "reason"),
        [
            ((MAIN_FETCH_FIRST, TAG_ALREADY_EXISTS), "already exists"),
            (
                (MAIN_HOOK_DECLINED, TAG_HOOK_DECLINED),
                "pre-receive hook declined",
            ),
            ((MAIN_NO_MATCH, TAG_ATOMIC_FAILED), "unrecognised: [no match]"),
        ],
    )
    def test_any_rejected_ref_refuses_the_push(self, lines, reason):
        refused = report(*lines, exited=1)

        assert refused.verdict is PushVerdict.REFUSED
        assert reason in [
            s.outcome.reason
            for s in refused.rejections
            if isinstance(s.outcome, Rejection)
        ]

    def test_a_remote_rejection_is_told_apart_from_a_local_one(self):
        refused = report(MAIN_HOOK_DECLINED, TAG_ATOMIC_FAILED, exited=1)

        assert [s.outcome for s in refused.rejections] == [
            Rejection(by_remote=True, reason="pre-receive hook declined"),
            Rejection(by_remote=False, reason="atomic push failed"),
        ]


MAIN_REMOTE_REJECTED = (
    "!\tHEAD:refs/heads/main\t[remote rejected] (atomic transaction failed)"
)


class TestAPushRejectedBecauseMainMoved:
    @pytest.mark.parametrize("main", [MAIN_FETCH_FIRST, MAIN_NON_FAST_FORWARD])
    def test_main_behind_the_remote_with_the_tag_held_back_is_main_moved(
        self, main
    ):
        assert report(main, TAG_ATOMIC_FAILED, exited=1).verdict is (
            PushVerdict.MAIN_MOVED
        )

    def test_a_tag_the_remote_never_reported_is_still_unknown(self):
        assert report(MAIN_FETCH_FIRST, TAG_UNREPORTED, exited=1).verdict is (
            PushVerdict.OUTCOME_UNKNOWN
        )

    @pytest.mark.parametrize(
        "lines",
        [
            (MAIN_FETCH_FIRST, TAG_ALREADY_EXISTS),
            (MAIN_HOOK_DECLINED, TAG_ATOMIC_FAILED),
        ],
        ids=["the tag already exists", "the remote declined main"],
    )
    def test_any_other_rejection_beside_it_is_still_refused(self, lines):
        assert report(*lines, exited=1).verdict is PushVerdict.REFUSED


class TestAPushOfUnknownOutcome:
    @pytest.mark.parametrize(
        "lines",
        [
            (MAIN_FAST_FORWARDED, TAG_ALREADY_EXISTS),
            (MAIN_FETCH_FIRST, TAG_CREATED),
            (MERGE_FAST_FORWARDED, TAG_HOOK_DECLINED),
        ],
        ids=[
            "main updated beside a rejected tag",
            "the tag created beside a rejected main",
            "a merge updated beside a declined tag",
        ],
    )
    def test_a_ref_updated_beside_a_rejected_one_is_unknown(self, lines):
        assert report(*lines, exited=1).verdict is PushVerdict.OUTCOME_UNKNOWN

    def test_a_ref_whose_status_the_remote_never_sent_is_unreported(self):
        unknown = report(MAIN_FAST_FORWARDED, TAG_UNREPORTED, exited=1)

        assert unknown.statuses[1].outcome == Unreported()
        assert unknown.verdict is PushVerdict.OUTCOME_UNKNOWN

    def test_an_unreported_ref_beside_a_rejection_is_still_unknown(self):
        assert report(MAIN_FETCH_FIRST, TAG_UNREPORTED, exited=1).verdict is (
            PushVerdict.OUTCOME_UNKNOWN
        )

    @pytest.mark.parametrize(
        ("lines", "exited"),
        [
            ((), 128),
            ((), 0),
            ((MAIN_FAST_FORWARDED,), 0),
        ],
        ids=[
            "failed without any status",
            "succeeded without any status",
            "succeeded without the tag's status",
        ],
    )
    def test_a_push_without_a_status_for_every_ref_is_unknown(
        self, lines, exited
    ):
        assert report(*lines, exited=exited).verdict is (
            PushVerdict.OUTCOME_UNKNOWN
        )


def main_remote_rejected(reason: str) -> str:
    return f"!\tHEAD:refs/heads/main\t[remote rejected] ({reason})"


def tag_remote_rejected(reason: str) -> str:
    return f"!\t{TAG_REF}:{TAG_REF}\t[remote rejected] ({reason})"


MAIN_LOCK_FAILED = (
    f"cannot lock ref 'refs/heads/main': is at {NEW} but expected {OLD}"
)
TAG_LOCK_FAILED = f"cannot lock ref '{TAG_REF}': reference already exists"


class TestAPushRejectedWhileMainMayHaveMoved:
    @pytest.mark.parametrize(
        "lines",
        [
            (
                main_remote_rejected("atomic transaction failed"),
                tag_remote_rejected("atomic transaction failed"),
            ),
            (MAIN_REMOTE_REJECTED, TAG_ATOMIC_FAILED),
            (
                main_remote_rejected("failed to update ref"),
                tag_remote_rejected("atomic push failure"),
            ),
            (
                main_remote_rejected(MAIN_LOCK_FAILED),
                tag_remote_rejected("atomic transaction failed"),
            ),
            (
                main_remote_rejected("incorrect old value provided"),
                tag_remote_rejected("atomic transaction failed"),
            ),
            (
                main_remote_rejected("failed to update ref"),
                tag_remote_rejected("failed to update ref"),
            ),
        ],
        ids=[
            "the transaction failed on both refs",
            "the tag held back locally",
            "main failed to update, the tag an atomic push failure",
            "main's lock failed",
            "main's old value was wrong",
            "the tag given main's own reason",
        ],
    )
    def test_a_ref_update_failure_on_main_may_mean_main_moved(self, lines):
        assert report(*lines, exited=1).verdict is (
            PushVerdict.MAIN_MAY_HAVE_MOVED
        )

    @pytest.mark.parametrize(
        "lines",
        [
            (MAIN_HOOK_DECLINED, TAG_HOOK_DECLINED),
            (main_remote_rejected("failed to update ref"), TAG_ALREADY_EXISTS),
            (
                main_remote_rejected(MAIN_LOCK_FAILED),
                tag_remote_rejected("failed to update ref"),
            ),
            (
                main_remote_rejected("atomic transaction failed"),
                tag_remote_rejected(TAG_LOCK_FAILED),
            ),
        ],
        ids=[
            "the hook declined",
            "the tag already exists",
            "the tag failed for a reason of its own",
            "the tag's own lock failed",
        ],
    )
    def test_any_rejection_of_the_tags_own_is_still_refused(self, lines):
        assert report(*lines, exited=1).verdict is PushVerdict.REFUSED

    def test_a_tag_the_remote_never_reported_is_still_unknown(self):
        unreported = report(MAIN_REMOTE_REJECTED, TAG_UNREPORTED, exited=1)

        assert unreported.verdict is PushVerdict.OUTCOME_UNKNOWN
