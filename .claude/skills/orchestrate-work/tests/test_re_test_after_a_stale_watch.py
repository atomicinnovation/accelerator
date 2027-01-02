import importlib.util
from datetime import datetime
from pathlib import Path

import pytest

AT = "2026-03-04T05:06:07+00:00"
WATCH = (
    Path(__file__).resolve().parents[2] / "land-pr" / "scripts" / "watch_pr.py"
)


class Forge:
    def __init__(self, as_pull_request):
        self.as_pull_request = as_pull_request

    def view(self, pr):
        return {
            "state": "OPEN",
            "mergeStateStatus": "CLEAN",
            "headRefOid": "a" * 40,
            "baseRefName": "main",
            "statusCheckRollup": [
                {
                    "name": "build",
                    "status": "COMPLETED",
                    "conclusion": "SUCCESS",
                    "startedAt": AT,
                }
            ],
        }

    def required_checks(self, base):
        return {"build"}

    def pull_request(self, number):
        merged_at = datetime.fromisoformat(AT) if number == "18" else None
        return self.as_pull_request(number, "main", merged_at, 1, "c" * 40)

    def changed_files(self, number):
        return [{"filename": "it's $(shared)"}]

    def holds(self, head, commit):
        return False


@pytest.fixture
def run_state(script):
    script("item_status")
    return script("run_state")


@pytest.fixture
def watch_pr():
    spec = importlib.util.spec_from_file_location("watch_pr", WATCH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_stale_watch_is_counted_and_followed_by_an_update(
    run_state, script, watch_pr, tmp_path, capsys
):
    run_dir = tmp_path / "run"
    run_state.initialise(run_dir, "run-1", AT)
    settings = {"merge_authority": True, "involvement": {"run": 2}}
    items = {
        "a": {"status": "running", "next": "L7", "pr": 17},
        "b": {"status": "landed", "pr": 18},
    }
    run_state.update_all(
        run_dir, {"settings": settings, "items": items}, AT, by="coordinator"
    )

    status = watch_pr.main(
        [
            *("17", "--merge", "--run", str(run_dir), "--subject", "a"),
            *("--events", str(run_dir / "events.log")),
        ],
        github=Forge(watch_pr.PullRequest),
        stamp=lambda: AT,
    )
    counted = script("retest").main([str(run_dir), "a", "--as", "coordinator"])

    assert (status, counted) == (watch_pr.STALE_RESULT, 0)
    assert capsys.readouterr().out.splitlines()[-1] == "update a: re-test 1"
    assert run_state.read(run_dir, "items/a/stale_because") == (
        "#18 changed it's $(shared)"
    )
    assert run_state.tick(run_dir, AT)[0] == "dispatch a update"
