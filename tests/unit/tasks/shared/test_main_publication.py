from dataclasses import dataclass, field

import pytest

from tasks.shared.main_publication import (
    BuiltCommit,
    MainUpdate,
    PublishedMain,
    PushOutcomeUnknownError,
    PushRefusedError,
    publish_onto_main,
)
from tasks.shared.push_report import PushReport

BUILT_SHA = "b" * 40
PARENT_SHA = "a" * 40
TAG = "v1.2.3"
TAG_REF = f"refs/tags/{TAG}"

ACCEPTED = (
    " \tHEAD:refs/heads/main\taaaaaaa..bbbbbbb\n"
    f"*\t{TAG_REF}:{TAG_REF}\t[new tag]"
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


def built() -> BuiltCommit:
    return BuiltCommit(sha=BUILT_SHA, parent=PARENT_SHA, tag=TAG)


@dataclass
class ScriptedCheckout:
    replies: list[tuple[str, int]]
    pushed: list[tuple[MainUpdate, str]] = field(default_factory=list)

    def push(self, update: MainUpdate, tag: str) -> PushReport:
        self.pushed.append((update, tag))
        porcelain, exited = self.replies.pop(0)
        return PushReport.of(porcelain, exited, f"refs/tags/{tag}")


class TestAnUncontendedPublication:
    def test_one_accepted_push_publishes_the_built_commit(self):
        checkout = ScriptedCheckout(replies=[(ACCEPTED, 0)])

        published = publish_onto_main(checkout, built())

        assert published == PublishedMain(
            update=MainUpdate(
                commit=BUILT_SHA, based_on=PARENT_SHA, merges=False
            )
        )
        assert published.tip == BUILT_SHA
        assert not published.merged
        assert checkout.pushed == [(published.update, TAG)]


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
        checkout = ScriptedCheckout(replies=[(porcelain, 1)])

        with pytest.raises(PushRefusedError) as refused:
            publish_onto_main(checkout, built())

        assert named in str(refused.value)
        assert "nothing was pushed and no release was created" in str(
            refused.value
        )
        assert len(checkout.pushed) == 1

    def test_names_both_refs_when_both_are_rejected(self):
        checkout = ScriptedCheckout(replies=[(TAG_EXISTS, 1)])

        with pytest.raises(PushRefusedError) as refused:
            publish_onto_main(checkout, built())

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
        checkout = ScriptedCheckout(replies=[(porcelain, exited)])

        with pytest.raises(PushOutcomeUnknownError) as unknown:
            publish_onto_main(checkout, built())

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


class TestABuiltCommit:
    @pytest.mark.parametrize("tag", ["v1.2.3'", "v1.2 3", "1.2.3", "v1;rm"])
    def test_admits_only_a_release_tag(self, tag):
        with pytest.raises(ValueError, match="not a release tag"):
            BuiltCommit(sha=BUILT_SHA, parent=PARENT_SHA, tag=tag)

    def test_admits_a_prerelease_tag(self):
        assert BuiltCommit(
            sha=BUILT_SHA, parent=PARENT_SHA, tag="v1.2.3-pre.4"
        ).tag == ("v1.2.3-pre.4")
