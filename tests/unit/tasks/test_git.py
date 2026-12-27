import shlex
import subprocess
from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from invoke import Context, Result, UnexpectedExit

import tasks.git as tg
from tasks.shared.main_publication import (
    BuiltCommit,
    CheckoutCommandError,
    Conflicted,
    MainUpdate,
    Merged,
)
from tasks.shared.push_report import PushVerdict


@pytest.fixture
def ctx():
    m = MagicMock(spec=Context)
    m.run.return_value = MagicMock(return_code=0, stdout="")
    return m


def _commands(ctx):
    return [call.args[0] for call in ctx.run.call_args_list]


def test_head_commit_is_the_stripped_output_of_rev_parse_head(ctx):
    ctx.run.return_value = MagicMock(
        return_code=0, stdout="c33c2e1654faac2007faa0d2c430124c2de24c90\n"
    )

    assert tg.head_commit(ctx) == "c33c2e1654faac2007faa0d2c430124c2de24c90"
    assert _commands(ctx) == ["git rev-parse HEAD"]


class TestHeadCommitTime:
    def test_reads_the_committer_time_of_head_in_utc(self, ctx):
        ctx.run.return_value = MagicMock(
            return_code=0, stdout="2026-12-26T21:30:21+02:00\n"
        )

        assert tg.head_commit_time(ctx) == datetime(
            2026, 12, 26, 19, 30, 21, tzinfo=UTC
        )
        assert _commands(ctx) == [
            "git log -1 --no-show-signature --format=%cI HEAD"
        ]

    def test_reads_the_last_line_after_a_signature_block(self, ctx):
        ctx.run.return_value = MagicMock(
            return_code=0,
            stdout=(
                "gpg: Signature made Sat 26 Dec 2026\n"
                "gpg: Good signature\n"
                "2026-12-26T19:30:21Z\n"
            ),
        )

        assert tg.head_commit_time(ctx) == datetime(
            2026, 12, 26, 19, 30, 21, tzinfo=UTC
        )


BUILT = "b" * 40
PARENT = "a" * 40
MERGE = "c" * 40
GITHUB_ORIGIN = "https://github.com/o/r.git"
TOKEN_REMOTE = 'https://x-access-token:"${RELEASER_TOKEN}"@github.com/o/r.git'


class ScriptedGit:
    """A context answering each git command by its leading words."""

    def __init__(
        self,
        answers: dict[str, tuple[str, int] | tuple[str, int, str]]
        | None = None,
    ):
        self.answers = {"git remote get-url origin": (GITHUB_ORIGIN, 0)}
        self.answers.update(answers or {})
        self.context = MagicMock(spec=Context)
        self.context.run.side_effect = self._run
        self.runs: list[tuple[str, dict]] = []

    def _run(self, command, **kwargs):
        self.runs.append((command, kwargs))
        stdout, exited, *stderr = next(
            (
                answer
                for start, answer in self.answers.items()
                if command.startswith(start)
            ),
            ("", 0),
        )
        result = Result(
            command=command,
            stdout=stdout,
            stderr="".join(stderr),
            exited=exited,
        )
        if exited and not kwargs.get("warn"):
            raise UnexpectedExit(result)
        return result

    @property
    def commands(self) -> list[str]:
        return [command for command, _ in self.runs]

    def only(self, start: str) -> tuple[str, dict]:
        [run] = [run for run in self.runs if run[0].startswith(start)]
        return run


def fast_forward() -> MainUpdate:
    return MainUpdate(commit=BUILT, based_on=PARENT, merges=False)


class TestReleaseCheckout:
    def test_pushes_head_and_the_tag_to_origin_without_a_token(
        self, monkeypatch
    ):
        monkeypatch.delenv("RELEASER_TOKEN", raising=False)
        git = ScriptedGit()

        tg.ReleaseCheckout(git.context).push(fast_forward(), "v1.2.3")

        command, options = git.only("git push")
        assert command == (
            "git push --porcelain --atomic origin HEAD 'refs/tags/v1.2.3'"
        )
        assert options["warn"] is True
        assert "replace_env" not in options
        assert options["env"] == {
            "GIT_HTTP_LOW_SPEED_LIMIT": "1",
            "GIT_HTTP_LOW_SPEED_TIME": "600",
        }

    def test_reads_the_push_report_from_the_porcelain_output(self, monkeypatch):
        monkeypatch.delenv("RELEASER_TOKEN", raising=False)
        git = ScriptedGit(
            {
                "git push": (
                    " \tHEAD:refs/heads/main\taaaaaaa..bbbbbbb\n"
                    "*\trefs/tags/v1.2.3:refs/tags/v1.2.3\t[new tag]\n",
                    0,
                )
            }
        )

        report = tg.ReleaseCheckout(git.context).push(fast_forward(), "v1.2.3")

        assert report.verdict is PushVerdict.ACCEPTED

    def test_pushes_over_a_token_url_the_shell_expands(self, monkeypatch):
        monkeypatch.setenv("RELEASER_TOKEN", "ghs_secret_value")
        git = ScriptedGit()

        tg.ReleaseCheckout(git.context).push(fast_forward(), "v1.2.3")

        command, options = git.only("git push")
        assert command == (
            f"git push --porcelain --atomic {TOKEN_REMOTE} HEAD "
            "'refs/tags/v1.2.3'"
        )
        assert "ghs_secret_value" not in command
        assert options["env"] == {
            "GIT_HTTP_LOW_SPEED_LIMIT": "1",
            "GIT_HTTP_LOW_SPEED_TIME": "600",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "",
        }

    def test_an_origin_holding_a_space_stays_one_shell_word(self, monkeypatch):
        monkeypatch.setenv("RELEASER_TOKEN", "ghs_secret_value")
        git = ScriptedGit(
            {"git remote get-url origin": ("https://host/my repo.git", 0)}
        )

        tg.ReleaseCheckout(git.context).push(fast_forward(), "v1.2.3")

        command, _ = git.only("git push")
        assert shlex.split(command)[4] == (
            "https://x-access-token:${RELEASER_TOKEN}@host/my repo.git"
        )

    def test_a_real_shell_expands_the_token_into_one_remote_word(
        self, monkeypatch
    ):
        monkeypatch.setenv("RELEASER_TOKEN", "ghs_test")
        git = ScriptedGit(
            {"git remote get-url origin": ("https://host/my repo.git", 0)}
        )
        tg.ReleaseCheckout(git.context).push(fast_forward(), "v1.2.3")
        command, _ = git.only("git push")

        arguments = subprocess.run(
            ["sh", "-c", f'git() {{ printf "%s\\n" "$@"; }}; {command}'],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()

        assert arguments == [
            "push",
            "--porcelain",
            "--atomic",
            "https://x-access-token:ghs_test@host/my repo.git",
            "HEAD",
            "refs/tags/v1.2.3",
        ]

    def test_a_non_https_origin_never_carries_the_token(self, monkeypatch):
        monkeypatch.setenv("RELEASER_TOKEN", "ghs_secret_value")
        git = ScriptedGit(
            {"git remote get-url origin": ("http://host/r.git", 0)}
        )

        tg.ReleaseCheckout(git.context).push(fast_forward(), "v1.2.3")

        command, options = git.only("git push")
        assert command == (
            "git push --porcelain --atomic origin HEAD 'refs/tags/v1.2.3'"
        )
        assert "RELEASER_TOKEN" not in command
        assert "GIT_CONFIG_COUNT" not in options["env"]

    def test_a_merging_update_pushes_the_merge_commit_onto_main(
        self, monkeypatch
    ):
        monkeypatch.delenv("RELEASER_TOKEN", raising=False)
        git = ScriptedGit()

        tg.ReleaseCheckout(git.context).push(
            MainUpdate(commit=MERGE, based_on=PARENT, merges=True), "v1.2.3"
        )

        command, _ = git.only("git push")
        assert command == (
            f"git push --porcelain --atomic origin {MERGE}:refs/heads/main "
            "'refs/tags/v1.2.3'"
        )

    @pytest.mark.parametrize("token", [None, "ghs_secret_value"])
    @pytest.mark.parametrize("merges", [False, True])
    def test_never_forces_a_push(self, monkeypatch, token, merges):
        if token is None:
            monkeypatch.delenv("RELEASER_TOKEN", raising=False)
        else:
            monkeypatch.setenv("RELEASER_TOKEN", token)
        git = ScriptedGit()

        tg.ReleaseCheckout(git.context).push(
            MainUpdate(commit=MERGE, based_on=PARENT, merges=merges), "v1.2.3"
        )

        command, _ = git.only("git push")
        assert "--force" not in command
        assert not any(word.startswith("+") for word in shlex.split(command))

    def test_the_built_commit_is_head_and_its_parent(self):
        git = ScriptedGit(
            {"git rev-parse HEAD HEAD^": (f"{BUILT}\n{PARENT}\n", 0)}
        )

        built = tg.ReleaseCheckout(git.context).built_commit("v1.2.3")

        assert built == BuiltCommit(sha=BUILT, parent=PARENT, tag="v1.2.3")

    def test_a_built_commit_that_is_not_an_object_id_is_refused(self):
        git = ScriptedGit(
            {"git rev-parse HEAD HEAD^": (f"{BUILT}\nHEAD^\n", 0)}
        )

        with pytest.raises(CheckoutCommandError, match="not an object id"):
            tg.ReleaseCheckout(git.context).built_commit("v1.2.3")

    def test_a_failing_git_command_raises_a_checkout_command_error(self):
        git = ScriptedGit({"git rev-parse HEAD HEAD^": ("", 128)})

        with pytest.raises(CheckoutCommandError, match="git rev-parse"):
            tg.ReleaseCheckout(git.context).built_commit("v1.2.3")

    @pytest.mark.parametrize("object_id", ["0" * 40, "f" * 64])
    def test_an_object_id_is_forty_or_sixty_four_lowercase_hex(self, object_id):
        assert tg._object_id(object_id) == object_id

    @pytest.mark.parametrize(
        "text", ["0" * 39, "f" * 65, "F" * 40, "g" * 40, f"{BUILT} "]
    )
    def test_anything_else_is_not_an_object_id(self, text):
        with pytest.raises(CheckoutCommandError, match="not an object id"):
            tg._object_id(text)


TIP = "d" * 40
TREE = "e" * 40
FETCH_MAIN = "git fetch --no-tags https://github.com/o/r.git refs/heads/main"
MERGE_TREE = (
    f"git merge-tree --write-tree -z --name-only --no-messages {TIP} {BUILT}"
)
MERGE_MESSAGE = "Merge v1.2.3 into main [skip ci]"


class TestReleaseCheckoutFetchingMain:
    def test_fetches_only_main_anonymously_with_a_stall_bound(self):
        git = ScriptedGit({"git rev-parse FETCH_HEAD": (f"{TIP}\n", 0)})

        tip = tg.ReleaseCheckout(git.context).fetch_main()

        command, options = git.only("git fetch")
        assert command == FETCH_MAIN
        assert options["env"] == {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_HTTP_LOW_SPEED_LIMIT": "1000",
            "GIT_HTTP_LOW_SPEED_TIME": "60",
            "GIT_CONFIG_COUNT": "3",
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "",
            "GIT_CONFIG_KEY_1": "http.extraheader",
            "GIT_CONFIG_VALUE_1": "",
            "GIT_CONFIG_KEY_2": "http.https://github.com/o/r.git.extraheader",
            "GIT_CONFIG_VALUE_2": "",
        }
        assert tip == TIP

    def test_never_fetches_with_the_releaser_token(self, monkeypatch):
        monkeypatch.setenv("RELEASER_TOKEN", "ghs_secret_value")
        git = ScriptedGit({"git rev-parse FETCH_HEAD": (TIP, 0)})

        tg.ReleaseCheckout(git.context).fetch_main()

        command, _ = git.only("git fetch")
        assert "x-access-token" not in command
        assert "RELEASER_TOKEN" not in command

    def test_a_failed_fetch_never_reads_a_stale_fetch_head(self):
        git = ScriptedGit(
            {
                "git fetch": ("", 128),
                "git rev-parse FETCH_HEAD": (TIP, 0),
            }
        )

        with pytest.raises(CheckoutCommandError):
            tg.ReleaseCheckout(git.context).fetch_main()

        assert "git rev-parse FETCH_HEAD" not in git.commands

    def test_a_fetch_head_that_is_not_an_object_id_is_refused(self):
        git = ScriptedGit({"git rev-parse FETCH_HEAD": ("FETCH_HEAD", 0)})

        with pytest.raises(CheckoutCommandError, match="not an object id"):
            tg.ReleaseCheckout(git.context).fetch_main()


class TestReleaseCheckoutAncestry:
    @pytest.mark.parametrize(("exited", "contained"), [(0, True), (1, False)])
    def test_reads_containment_from_the_ancestry_check(self, exited, contained):
        git = ScriptedGit({"git merge-base --is-ancestor": ("", exited)})

        assert tg.ReleaseCheckout(git.context).contains(TIP, BUILT) is contained
        assert git.commands == [f"git merge-base --is-ancestor {BUILT} {TIP}"]

    def test_any_other_exit_is_a_git_failure(self):
        git = ScriptedGit({"git merge-base --is-ancestor": ("", 128)})

        with pytest.raises(CheckoutCommandError):
            tg.ReleaseCheckout(git.context).contains(TIP, BUILT)

    def test_a_git_failure_carries_gits_exit_code_and_error(self):
        git = ScriptedGit(
            {
                "git merge-base --is-ancestor": (
                    "",
                    128,
                    f"fatal: Not a valid commit name {BUILT}\n",
                )
            }
        )

        with pytest.raises(CheckoutCommandError) as failure:
            tg.ReleaseCheckout(git.context).contains(TIP, BUILT)

        assert str(failure.value) == (
            f"git merge-base --is-ancestor {BUILT} {TIP} exited 128: "
            f"fatal: Not a valid commit name {BUILT}"
        )


class TestReleaseCheckoutChangedFiles:
    def test_lists_the_named_paths_changed_between_two_commits(self):
        git = ScriptedGit({"git diff --name-only": ("CHANGELOG.md\n", 0)})

        changed = tg.ReleaseCheckout(git.context).files_changed(
            PARENT, TIP, ("CHANGELOG.md", "my notes.md")
        )

        assert changed == ("CHANGELOG.md",)
        assert git.commands == [
            f"git diff --name-only {PARENT} {TIP} -- CHANGELOG.md 'my notes.md'"
        ]

    def test_nothing_changed_is_an_empty_list(self):
        git = ScriptedGit({"git diff --name-only": ("", 0)})

        assert (
            tg.ReleaseCheckout(git.context).files_changed(
                PARENT, TIP, ("CHANGELOG.md",)
            )
            == ()
        )


class TestReleaseCheckoutMerging:
    def test_commits_the_merged_tree_with_main_first_and_the_built_second(
        self,
    ):
        git = ScriptedGit(
            {
                "git merge-tree": (f"{TREE}\0", 0),
                "git commit-tree": (f"{MERGE}\n", 0),
            }
        )

        merged = tg.ReleaseCheckout(git.context).merge_onto(
            TIP, BUILT, MERGE_MESSAGE
        )

        assert merged == Merged(commit=MERGE)
        assert git.commands == [
            MERGE_TREE,
            f"git commit-tree {TREE} -p {TIP} -p {BUILT} -m '{MERGE_MESSAGE}'",
        ]

    def test_a_conflict_names_the_conflicted_paths_and_never_commits(self):
        git = ScriptedGit(
            {
                "git merge-tree": (
                    f"{TREE}\0plugin.json\0cli/Cargo.lock\0",
                    1,
                )
            }
        )

        conflicted = tg.ReleaseCheckout(git.context).merge_onto(
            TIP, BUILT, MERGE_MESSAGE
        )

        assert conflicted == Conflicted(paths=("plugin.json", "cli/Cargo.lock"))
        assert not any(c.startswith("git commit-tree") for c in git.commands)

    def test_a_conflict_is_read_without_the_tree_id(self):
        git = ScriptedGit({"git merge-tree": ("not-a-tree\0plugin.json\0", 1)})

        conflicted = tg.ReleaseCheckout(git.context).merge_onto(
            TIP, BUILT, MERGE_MESSAGE
        )

        assert conflicted == Conflicted(paths=("plugin.json",))

    def test_a_failed_merge_never_commits(self):
        git = ScriptedGit({"git merge-tree": (f"{TREE}\0plugin.json\0", 2)})

        with pytest.raises(CheckoutCommandError):
            tg.ReleaseCheckout(git.context).merge_onto(
                TIP, BUILT, MERGE_MESSAGE
            )

        assert not any(c.startswith("git commit-tree") for c in git.commands)

    @pytest.mark.parametrize(
        ("exited", "error"),
        [
            (129, "error: unknown option `write-tree'"),
            (128, f"fatal: unknown object {BUILT}"),
        ],
        ids=["git-older-than-2.38", "object-missing-from-the-clone"],
    )
    def test_a_failed_merge_carries_gits_exit_code_and_error(
        self, exited, error
    ):
        git = ScriptedGit({"git merge-tree": ("", exited, f"{error}\n")})

        with pytest.raises(CheckoutCommandError) as failure:
            tg.ReleaseCheckout(git.context).merge_onto(
                TIP, BUILT, MERGE_MESSAGE
            )

        assert str(failure.value) == f"{MERGE_TREE} exited {exited}: {error}"

    @pytest.mark.parametrize(
        ("tree", "commit"),
        [("not-a-tree\0", MERGE), (f"{TREE}\0", "not-a-commit")],
        ids=["tree", "commit"],
    )
    def test_output_that_is_not_an_object_id_is_refused(self, tree, commit):
        git = ScriptedGit(
            {
                "git merge-tree": (tree, 0),
                "git commit-tree": (commit, 0),
            }
        )

        with pytest.raises(CheckoutCommandError, match="not an object id"):
            tg.ReleaseCheckout(git.context).merge_onto(
                TIP, BUILT, MERGE_MESSAGE
            )


class TestReleaseCheckoutFastForwarding:
    def test_fast_forwards_the_local_branch_only(self):
        git = ScriptedGit()

        tg.ReleaseCheckout(git.context).fast_forward_to(MERGE)

        assert git.commands == [f"git merge --ff-only {MERGE}"]

    def test_a_failed_fast_forward_is_a_git_failure(self):
        git = ScriptedGit({"git merge --ff-only": ("", 128)})

        with pytest.raises(CheckoutCommandError):
            tg.ReleaseCheckout(git.context).fast_forward_to(MERGE)

    def test_a_failed_fast_forward_carries_gits_exit_code_and_error(self):
        git = ScriptedGit(
            {"git merge --ff-only": ("", 128, "fatal: Not possible\n")}
        )

        with pytest.raises(CheckoutCommandError) as failure:
            tg.ReleaseCheckout(git.context).fast_forward_to(MERGE)

        assert str(failure.value) == (
            f"git merge --ff-only {MERGE} exited 128: fatal: Not possible"
        )


def test_no_release_checkout_command_persists_config(monkeypatch):
    monkeypatch.setenv("RELEASER_TOKEN", "ghs_secret_value")
    git = ScriptedGit(
        {
            "git rev-parse HEAD HEAD^": (f"{BUILT}\n{PARENT}", 0),
            "git rev-parse FETCH_HEAD": (TIP, 0),
            "git merge-tree": (f"{TREE}\0", 0),
            "git commit-tree": (MERGE, 0),
        }
    )
    checkout = tg.ReleaseCheckout(git.context)

    checkout.built_commit("v1.2.3")
    checkout.push(fast_forward(), "v1.2.3")
    checkout.fetch_main()
    checkout.contains(TIP, BUILT)
    checkout.files_changed(PARENT, TIP, ("CHANGELOG.md",))
    checkout.merge_onto(TIP, BUILT, MERGE_MESSAGE)
    checkout.fast_forward_to(MERGE)

    for command in git.commands:
        assert not command.startswith("git config")
        assert "remote set-url" not in command
