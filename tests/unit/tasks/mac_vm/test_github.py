import json
import os

import pytest

from tasks.mac_vm.github import GitHubError, ask_for_all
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
