import io
import json

import pytest

AT = "2026-03-04T05:06:07+00:00"


@pytest.fixture
def hook(script):
    return script("compact_hook")


def make_run(project, run_id, session=None, closed=False, started=AT):
    run_dir = project / ".accelerator" / "state" / "orchestration" / run_id
    run_dir.mkdir(parents=True)
    state = {"run_id": run_id, "started_at": started}
    if session:
        state["coordinator_session_id"] = session
    if closed:
        state["closed_at"] = AT
    (run_dir / "state.json").write_text(json.dumps(state))
    return run_dir


def fire(hook, capsys, project, session="s-1", transcript=None, raw=None):
    payload = raw or json.dumps(
        {
            "session_id": session,
            "cwd": str(project),
            "source": "compact",
            "transcript_path": str(transcript or project / "none.jsonl"),
        }
    )
    status = hook.main(io.StringIO(payload))
    return status, capsys.readouterr().out


def test_the_coordinating_session_is_told_its_run(hook, capsys, tmp_path):
    run_dir = make_run(tmp_path, "2026-03-04_05-06-07-sign-in", session="s-1")

    status, out = fire(hook, capsys, tmp_path)

    assert status == 0
    assert "2026-03-04_05-06-07-sign-in" in out
    assert str(run_dir) in out
    assert "/orchestrate-work resume 2026-03-04_05-06-07-sign-in" in out


def test_any_other_session_hears_nothing(hook, capsys, tmp_path):
    make_run(tmp_path, "run-a", session="s-other")

    assert fire(hook, capsys, tmp_path) == (0, "")


def test_a_closed_run_is_not_resumed(hook, capsys, tmp_path):
    make_run(tmp_path, "run-a", session="s-1", closed=True)

    assert fire(hook, capsys, tmp_path) == (0, "")


def test_a_project_without_runs_hears_nothing(hook, capsys, tmp_path):
    assert fire(hook, capsys, tmp_path) == (0, "")


def test_unreadable_hook_input_is_ignored(hook, capsys, tmp_path):
    assert fire(hook, capsys, tmp_path, raw="not json") == (0, "")


def test_an_unclaimed_run_named_in_the_transcript_is_found(
    hook, capsys, tmp_path
):
    make_run(tmp_path, "run-a")
    transcript = tmp_path / "t.jsonl"
    transcript.write_text('{"text": "run_state.py init .../run-a"}\n')

    _, out = fire(hook, capsys, tmp_path, transcript=transcript)

    assert "run-a" in out


def test_a_run_absent_from_the_transcript_is_not_claimed(
    hook, capsys, tmp_path
):
    make_run(tmp_path, "run-a")
    transcript = tmp_path / "t.jsonl"
    transcript.write_text('{"text": "nothing to do with runs"}\n')

    assert fire(hook, capsys, tmp_path, transcript=transcript) == (0, "")


def test_a_run_claimed_by_another_session_is_not_found_by_transcript(
    hook, capsys, tmp_path
):
    make_run(tmp_path, "run-a", session="s-other")
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("run-a\n")

    assert fire(hook, capsys, tmp_path, transcript=transcript) == (0, "")
