import hashlib
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from tasks.shared.draft_upload import (
    HostedFile,
    IncompleteUploadError,
    ReleaseHostError,
    upload_every_file,
)
from tasks.shared.workflow_annotations import ANNOTATIONS_FILE_NAME


def hosted(path: Path, **changes: object) -> HostedFile:
    content = path.read_bytes()
    whole = {
        "name": path.name,
        "size": len(content),
        "uploaded": True,
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    return HostedFile(**{**whole, **changes})


class Draft:
    """A draft release whose uploads each follow one scripted step."""

    def __init__(self, *steps: Callable[[Draft, Sequence[Path]], None]):
        self.steps = list(steps)
        self.held: dict[str, HostedFile] = {}
        self.uploads: list[list[str]] = []
        self.unreadable: list[ReleaseHostError] = []
        self.events: list[str] = []

    def upload(self, files: Sequence[Path]) -> None:
        self.events.append("upload")
        self.uploads.append([path.name for path in files])
        step = self.steps.pop(0) if self.steps else keep_all
        step(self, files)

    def files(self) -> list[HostedFile]:
        self.events.append("read")
        if self.unreadable:
            raise self.unreadable.pop(0)
        return list(self.held.values())

    def sleep(self, seconds: float) -> None:
        self.events.append(f"sleep {seconds:g}")

    def receive(self, files: Sequence[Path]) -> None:
        upload_every_file(self, files, sleep=self.sleep)

    @property
    def pauses(self) -> list[str]:
        return [event for event in self.events if event.startswith("sleep")]


def keep_all(draft: Draft, files: Sequence[Path]) -> None:
    draft.held |= {path.name: hosted(path) for path in files}


def keep(count: int, then: Exception | None = None):
    def step(draft: Draft, files: Sequence[Path]) -> None:
        keep_all(draft, files[:count])
        if then:
            raise then

    return step


def damage(name: str, **changes: object):
    def step(draft: Draft, files: Sequence[Path]) -> None:
        keep_all(draft, files)
        [path] = [path for path in files if path.name == name]
        draft.held[name] = hosted(path, **changes)

    return step


@pytest.fixture
def files(tmp_path) -> list[Path]:
    paths = [tmp_path / name for name in ("a", "b", "c")]
    for path in paths:
        path.write_text(f"the content of {path.name}")
    return paths


BROKEN = ReleaseHostError("HTTP 502: Bad Gateway")
LIMITED = ReleaseHostError("HTTP 403: secondary rate limit", rate_limited=True)


def test_every_file_goes_up_in_one_call_without_a_pause(files):
    draft = Draft()

    draft.receive(files)

    assert draft.uploads == [["a", "b", "c"]]
    assert draft.events == ["upload", "read"]


def test_a_failed_upload_sends_only_the_missing_files_again(files):
    draft = Draft(keep(1, then=BROKEN))

    draft.receive(files)

    assert draft.uploads == [["a", "b", "c"], ["b", "c"]]


@pytest.mark.parametrize(
    "damaged",
    [{"size": 3}, {"uploaded": False}, {"sha256": "0" * 64}],
    ids=["short", "unfinished", "other content"],
)
def test_an_incomplete_file_goes_up_again(files, damaged):
    draft = Draft(damage("b", **damaged))

    draft.receive(files)

    assert draft.uploads == [["a", "b", "c"], ["b"]]


@pytest.mark.parametrize(
    ("changed", "named"),
    [({"sha256": "0" * 64}, "0" * 64), ({"size": 3}, "3 of 16 bytes")],
    ids=["same size", "another size"],
)
def test_a_finished_file_with_other_content_raises_a_warning(
    files, tmp_path, monkeypatch, changed, named
):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    draft = Draft(damage("b", **changed))

    draft.receive(files)

    [annotation] = (tmp_path / ANNOTATIONS_FILE_NAME).read_text().splitlines()
    assert annotation.startswith("::warning title=b changed on the draft")
    assert named in annotation


def test_an_ordinary_shortfall_raises_no_warning(files, tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    draft = Draft(keep(1, then=BROKEN), damage("b", uploaded=False))

    draft.receive(files)

    assert not (tmp_path / ANNOTATIONS_FILE_NAME).exists()


def test_a_file_that_was_compared_by_size_only_is_named(files, capsys):
    draft = Draft(damage("b", sha256=None))

    draft.receive(files)

    assert "compared by size only: b\n" in capsys.readouterr().out


def test_a_file_without_a_digest_counts_by_its_size(files):
    draft = Draft(damage("b", sha256=None))

    draft.receive(files)

    assert draft.uploads == [["a", "b", "c"]]


def test_an_upload_that_says_it_worked_but_lost_a_file_sends_it_again(files):
    draft = Draft(keep(2))

    draft.receive(files)

    assert draft.uploads == [["a", "b", "c"], ["c"]]


def test_a_file_that_appears_during_the_pause_is_not_sent_again(files):
    draft = Draft(keep(2))
    draft.sleep = lambda _: keep_all(draft, files)

    draft.receive(files)

    assert draft.uploads == [["a", "b", "c"]]


def test_the_pauses_grow_and_the_tries_are_bounded(files):
    draft = Draft(*[keep(0, then=BROKEN)] * 9)

    with pytest.raises(ReleaseHostError, match="502"):
        draft.receive(files)

    assert len(draft.uploads) == 4
    assert draft.pauses == ["sleep 10", "sleep 30", "sleep 90"]


def test_files_still_missing_after_the_last_try_are_all_named(files):
    draft = Draft(*[keep(0)] * 9)

    with pytest.raises(IncompleteUploadError) as failure:
        draft.receive(files)

    assert "a: missing" in str(failure.value)
    assert "b: missing" in str(failure.value)
    assert "c: missing" in str(failure.value)
    assert len(draft.uploads) == 4


def test_a_rate_limit_waits_at_least_a_minute_before_any_request(files):
    draft = Draft(*[keep(0, then=LIMITED)] * 9)

    with pytest.raises(ReleaseHostError, match="rate limit"):
        draft.receive(files)

    assert draft.pauses == ["sleep 60", "sleep 120", "sleep 240"]
    assert draft.events[:4] == ["upload", "sleep 60", "read", "upload"]


def test_an_unreadable_release_is_read_again_and_nothing_goes_up_twice(files):
    draft = Draft()
    draft.unreadable = [BROKEN, BROKEN]

    draft.receive(files)

    assert draft.uploads == [["a", "b", "c"]]


def test_a_release_that_stays_unreadable_fails(files):
    draft = Draft()
    draft.unreadable = [BROKEN] * 20

    with pytest.raises(ReleaseHostError, match="502"):
        draft.receive(files)

    assert draft.uploads == [["a", "b", "c"]]


def test_a_failed_read_before_a_retry_waits_like_any_other_fault(files):
    draft = Draft(keep(1, then=BROKEN))
    draft.unreadable = [LIMITED]

    draft.receive(files)

    assert draft.events == [
        "upload",
        "sleep 10",
        "read",
        "sleep 120",
        "read",
        "upload",
        "read",
    ]
    assert draft.uploads == [["a", "b", "c"], ["b", "c"]]


def test_each_retry_says_why_and_names_the_files(files, capsys):
    draft = Draft(keep(1, then=BROKEN))

    draft.receive(files)

    output = capsys.readouterr().out
    assert "HTTP 502: Bad Gateway" in output
    assert "b: missing" in output
    assert "c: missing" in output


def test_an_interruption_is_not_retried(files):
    draft = Draft(keep(1, then=KeyboardInterrupt()))

    with pytest.raises(KeyboardInterrupt):
        draft.receive(files)

    assert draft.events == ["upload"]
