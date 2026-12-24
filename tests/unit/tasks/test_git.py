import shlex
from unittest.mock import MagicMock

import pytest
from invoke import Context, Result, UnexpectedExit

import tasks.git as tg
from tasks.shared.main_publication import (
    BuiltCommit,
    CheckoutCommandError,
    MainUpdate,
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


BUILT = "b" * 40
PARENT = "a" * 40
MERGE = "c" * 40
GITHUB_ORIGIN = "https://github.com/o/r.git"
TOKEN_REMOTE = 'https://x-access-token:"${RELEASER_TOKEN}"@github.com/o/r.git'


class ScriptedGit:
    """A context answering each git command by its leading words."""

    def __init__(self, answers: dict[str, tuple[str, int]] | None = None):
        self.answers = {"git remote get-url origin": (GITHUB_ORIGIN, 0)}
        self.answers.update(answers or {})
        self.context = MagicMock(spec=Context)
        self.context.run.side_effect = self._run
        self.runs: list[tuple[str, dict]] = []

    def _run(self, command, **kwargs):
        self.runs.append((command, kwargs))
        stdout, exited = next(
            (
                answer
                for start, answer in self.answers.items()
                if command.startswith(start)
            ),
            ("", 0),
        )
        result = Result(command=command, stdout=stdout, exited=exited)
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
