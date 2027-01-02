import json
import os
import sys
import time

import pytest

from tasks.mac_vm.github import GitHub, GitHubError, ask_for_all, run_gh
from tests.unit.tasks.mac_vm.recorded import told_by_gh
from tests.unit.tasks.stub_gh import StubGh


@pytest.fixture
def gh(tmp_path, monkeypatch) -> StubGh:
    stub = StubGh.on_path_in(tmp_path / "bin")
    monkeypatch.setenv(
        "PATH", f"{stub.directory}{os.pathsep}{os.environ['PATH']}"
    )
    return stub


def test_the_items_of_all_pages_are_joined(gh):
    pages = [{"jobs": [{"id": 1}]}, {"jobs": [{"id": 2}]}]
    gh.answer("api --paginate", stdout=json.dumps(pages))

    assert ask_for_all("repos/x/jobs", "jobs") == [{"id": 1}, {"id": 2}]
    assert gh.calls == [["api", "--paginate", "--slurp", "repos/x/jobs"]]


@pytest.mark.parametrize(
    "answer",
    [
        {"exit_code": 1, "stderr": "a private text (HTTP 500)"},
        {"stdout": "nonsense"},
        {"stdout": "{}"},
        {"stdout": '[{"message": "Not Found"}]'},
        {"stdout": '[{"jobs": null}]'},
        {"stdout": "[7]"},
    ],
)
def test_any_other_answer_is_an_error_without_its_text(gh, answer):
    gh.answer("api --paginate", **answer)

    with pytest.raises(GitHubError) as error:
        ask_for_all("repos/x/jobs", "jobs")

    assert "private" not in str(error.value)


def test_a_missing_program_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(GitHubError):
        ask_for_all("repos/x/jobs", "jobs")


VARIABLE = {"name": "SWITCH", "value": "2027-01-01T20:00:00Z"}
NOT_FOUND = {"message": "Not Found", "status": "404"}


class ToldGh:
    """Answers each call with the next of the given answers."""

    def __init__(self, *answers: tuple[int, bytes]) -> None:
        self.answers = list(answers)
        self.calls: list[list[str]] = []
        self.given: list[bytes] = []

    def __call__(self, arguments, given=b""):
        self.calls.append(list(arguments))
        self.given.append(given)
        return self.answers.pop(0)


def _ok(document, etag=None):
    return 0, told_by_gh("200 OK", document, etag)


def test_a_document_is_read_from_github_alone():
    gh = ToldGh(_ok(VARIABLE))

    assert GitHub(gh).read("repos/x") == VARIABLE
    assert gh.calls == [
        [
            *("api", "--hostname", "github.com", "--include"),
            *("--method", "GET", "repos/x"),
        ]
    ]


def test_an_unchanged_document_is_taken_from_the_last_answer():
    gh = ToldGh(
        _ok([1], 'W/"5"'), (1, told_by_gh("304 Not Modified", etag='W/"5"'))
    )
    github = GitHub(gh)

    assert github.read_if_changed("repos/x") == [1]
    assert github.read_if_changed("repos/x") == [1]
    assert "--header" not in gh.calls[0]
    assert 'If-None-Match: W/"5"' in gh.calls[1]


def test_a_read_never_takes_the_last_answer():
    gh = ToldGh(_ok([1], 'W/"5"'), _ok([2], 'W/"6"'))
    github = GitHub(gh)
    github.read_if_changed("repos/x")

    assert github.read("repos/x") == [2]
    assert not any("If-None-Match" in word for word in gh.calls[1])


def test_unchanged_without_a_last_answer_is_an_error():
    gh = ToldGh((1, told_by_gh("304 Not Modified")))

    with pytest.raises(GitHubError):
        GitHub(gh).read("repos/x")


def test_the_last_answers_do_not_grow_without_end():
    gh = ToldGh(*(_ok([number], f'"{number}"') for number in range(500)))
    github = GitHub(gh)
    for number in range(500):
        github.read_if_changed(f"repos/{number}")

    assert github.kept < 300


def test_something_missing_is_told_from_an_error():
    gh = ToldGh((1, told_by_gh("404 Not Found", NOT_FOUND)), (1, b""))
    github = GitHub(gh)

    assert github.find("repos/x") is None
    with pytest.raises(GitHubError):
        github.find("repos/x")


@pytest.mark.parametrize(
    "answer",
    [
        (1, told_by_gh("500 Internal Server Error", {"message": "private"})),
        (1, told_by_gh("404 Not Found", NOT_FOUND)),
        (1, told_by_gh("200 OK", VARIABLE)),
        (0, told_by_gh("202 Accepted", VARIABLE)),
        (0, told_by_gh("200 OK")),
        (0, b"private nonsense"),
        (0, b"HTTP/2.0 200 OK"),
        (0, b"HTTP/2.0 2000 OK\n\r\n{}"),
        (0, b'{"private": 1}'),
        (0, b""),
        (0, told_by_gh("200 OK") + b"\xff"),
        (0, told_by_gh("200 OK") + b"[" * 100_000),
    ],
)
def test_any_other_answer_to_a_read_is_an_error_without_its_text(answer):
    with pytest.raises(GitHubError) as error:
        GitHub(ToldGh(answer)).read("repos/x")

    assert "private" not in str(error.value)
    assert error.value.__cause__ is None


def test_a_change_sends_its_body_by_standard_input():
    gh = ToldGh((0, told_by_gh("201 Created", {"id": 7})))

    reply = GitHub(gh).change("POST", "repos/x", {"name": "a name"})

    assert reply.status == 201
    assert reply.document == {"id": 7}
    assert gh.calls[0][-5:] == ["--method", "POST", "--input", "-", "repos/x"]
    assert "a name" not in " ".join(gh.calls[0])
    assert json.loads(gh.given[0]) == {"name": "a name"}


@pytest.mark.parametrize(
    ("status", "told"),
    [
        ("204 No Content", 204),
        ("404 Not Found", 404),
        ("422 Unprocessable Entity", 422),
    ],
)
def test_a_change_tells_its_status(status, told):
    gh = ToldGh((0 if told < 300 else 1, told_by_gh(status)))

    assert GitHub(gh).change("DELETE", "repos/x").status == told


def test_no_answer_shows_its_document_in_a_traceback():
    gh = ToldGh((0, told_by_gh("201 Created", {"encoded": "SECRET"})))

    assert "SECRET" not in repr(GitHub(gh).change("POST", "repos/x", {}))


class TestTheRealProgram:
    def test_its_answer_and_its_exit_code_are_read(self, gh):
        gh.answer(
            "api --include",
            stdout=told_by_gh("404 Not Found", NOT_FOUND).decode(),
            stderr="a private text",
            exit_code=1,
        )

        code, answer = run_gh(["api", "--include"])

        assert code == 1
        assert answer.startswith(b"HTTP/2.0 404 Not Found")

    def test_its_error_text_is_shown_to_nobody(
        self, tmp_path, monkeypatch, capfd
    ):
        self._program(
            tmp_path, monkeypatch, "import sys\nsys.stderr.write('private')\n"
        )

        run_gh(["api"])

        assert capfd.readouterr() == ("", "")

    def _program(self, folder, monkeypatch, text):
        program = folder / "gh"
        program.write_text(f"#!{sys.executable}\n{text}")
        program.chmod(0o755)
        monkeypatch.setenv("PATH", str(folder))

    def test_a_slow_one_is_an_error_and_ends(self, tmp_path, monkeypatch):
        self._program(
            tmp_path,
            monkeypatch,
            "import os, pathlib, time\n"
            f"pathlib.Path({str(tmp_path / 'pid')!r})"
            ".write_text(str(os.getpid()))\n"
            "time.sleep(60)\n",
        )
        began = time.monotonic()

        with pytest.raises(GitHubError):
            run_gh(["api"], seconds=3)

        assert time.monotonic() - began < 30
        with pytest.raises(ProcessLookupError):
            os.kill(int((tmp_path / "pid").read_text()), 0)

    def test_a_missing_one_is_an_error(self, tmp_path, monkeypatch):
        monkeypatch.setenv("PATH", str(tmp_path))

        with pytest.raises(GitHubError):
            run_gh(["api"])

    def test_no_setting_sends_it_elsewhere_or_lets_it_tell_more(
        self, tmp_path, monkeypatch
    ):
        self._program(
            tmp_path,
            monkeypatch,
            "import json, os\nprint(json.dumps(dict(os.environ)))\n",
        )
        for name in ("GH_HOST", "GH_REPO", "GH_DEBUG", "DEBUG"):
            monkeypatch.setenv(name, "api")
        monkeypatch.setenv("GH_CONFIG_DIR", "kept")

        _, told = run_gh(["api"])

        environment = json.loads(told)
        assert not {"GH_HOST", "GH_REPO", "GH_DEBUG", "DEBUG"} & set(
            environment
        )
        assert environment["GH_CONFIG_DIR"] == "kept"

    def test_a_ctrl_c_at_the_terminal_does_not_reach_it(
        self, tmp_path, monkeypatch
    ):
        self._program(
            tmp_path, monkeypatch, "import os\nprint(os.getpgid(0))\n"
        )

        _, group = run_gh(["api"])

        assert int(group) != os.getpgid(0)
