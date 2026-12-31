import json
import subprocess

import pytest

A, B = "a" * 40, "b" * 40
PULL_REQUEST = {
    "headRefOid": A,
    "baseRefName": "main",
    "changedFiles": 3,
    "additions": 5,
    "deletions": 7,
    "url": "https://github.com/o/r/pull/17",
}


@pytest.fixture
def forge(script):
    script("diff_fingerprint")
    return script("approval_forge")


class FakeGh:
    def __init__(self):
        self.calls = []
        self.answers = []

    def gives(self, answer):
        self.answers.append((0, answer, b""))

    def fails(self, message):
        self.answers.append((1, b"", message))

    def run(self, command, **options):
        assert "text" not in options
        self.calls.append(command)
        return subprocess.CompletedProcess(command, *self.answers.pop(0))


@pytest.fixture
def gh(forge, monkeypatch):
    gh = FakeGh()
    monkeypatch.setattr(forge.subprocess, "run", gh.run)
    return gh


def test_a_pull_request_gives_its_head_its_base_and_its_size(forge, gh):
    gh.gives(json.dumps(PULL_REQUEST).encode())

    assert forge.GitHub().pull_request(17) == forge.PullRequest(
        A, "main", (3, 5, 7), "https://github.com/o/r/pull/17"
    )
    assert gh.calls[0][:4] == ["gh", "pr", "view", "17"]


@pytest.mark.parametrize(
    "number", ["--web", "https://github.com/o/r/pull/1", "17\n", None]
)
def test_only_a_number_names_a_pull_request(forge, gh, number):
    with pytest.raises(forge.ForgeError, match="not a pull request number"):
        forge.GitHub().pull_request(number)

    assert gh.calls == []


def test_an_answer_that_is_no_json_is_a_failure(forge, gh):
    gh.gives(b"<html>")

    with pytest.raises(forge.ForgeError):
        forge.GitHub().pull_request(17)


def test_two_commits_are_compared_by_their_ids(forge, gh):
    gh.gives(b'{"status": "ahead"}')

    assert forge.GitHub().comparison(A, B) == {"status": "ahead"}
    assert gh.calls[0][:2] == ["gh", "api"]
    assert gh.calls[0][-1] == f"repos/{{owner}}/{{repo}}/compare/{A}...{B}"


def test_a_commit_that_github_dropped_has_no_comparison(forge, gh):
    gh.fails(b"gh: Not Found (HTTP 404)")

    assert forge.GitHub().comparison(A, B) is None


@pytest.mark.parametrize("status", [406, 422])
def test_a_refused_comparison_is_told_from_a_dropped_commit(forge, gh, status):
    gh.fails(f"gh: no (HTTP {status})".encode())

    with pytest.raises(forge.IncomparableError, match=f"HTTP {status}"):
        forge.GitHub().comparison(A, B)


@pytest.mark.parametrize(
    "message",
    [
        b"error connecting to api.github.com",
        b"gh: Bad credentials (HTTP 401)",
        b"gh: API rate limit exceeded (HTTP 403)",
        b"gh: Too Many Requests (HTTP 429)",
        b"gh: Server Error (HTTP 502)",
        b"",
    ],
)
def test_any_other_failure_says_nothing_about_the_commits(forge, gh, message):
    gh.fails(message)

    with pytest.raises(forge.ForgeError):
        forge.GitHub().comparison(A, B)


def test_an_answer_with_control_characters_is_asked_for_again(forge, gh):
    gh.fails(b"pass --allow-escape-sequences to output it anyway")
    gh.gives(b'{"status": "ahead"}')

    assert forge.GitHub().comparison(A, B) == {"status": "ahead"}
    assert "--allow-escape-sequences" not in gh.calls[0]
    assert gh.calls[1] == [*gh.calls[0], "--allow-escape-sequences"]


def test_a_diff_is_read_as_bytes_from_the_merge_base(forge, gh):
    gh.gives(b"\xff\r\n")

    assert forge.GitHub().diff("release/1", A) == b"\xff\r\n"
    assert gh.calls[0][:4] == [
        "gh",
        "api",
        "--header",
        "Accept: application/vnd.github.diff",
    ]
    assert gh.calls[0][-1] == (
        f"repos/{{owner}}/{{repo}}/compare/refs%2Fheads%2Frelease%2F1...{A}"
    )


@pytest.mark.parametrize("status", [404, 406, 422])
def test_a_refused_diff_cannot_be_compared(forge, gh, status):
    gh.fails(f"gh: no (HTTP {status})".encode())

    with pytest.raises(forge.IncomparableError, match=f"HTTP {status}"):
        forge.GitHub().diff("main", A)


@pytest.mark.parametrize(
    ("files", "size"),
    [(299, (299, 598, 897)), (300, None)],
    ids=["whole", "may-be-cut"],
)
def test_a_list_of_files_that_may_be_cut_gives_no_size(forge, gh, files, size):
    listed = [{"additions": 2, "deletions": 3}] * files
    gh.gives(json.dumps({"files": listed}).encode())

    assert forge.GitHub().listed_size("release/1", A) == size
    assert gh.calls[0][-1].endswith(f"refs%2Fheads%2Frelease%2F1...{A}")
