import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[2]
WATCH = SKILLS / "land-pr" / "scripts" / "watch_pr.py"
APPROVAL = SKILLS / "orchestrate-work" / "scripts" / "approval.py"
A = "a" * 40
AT = "2026-03-04T05:06:07+00:00"
GH_THAT_ANSWERS_LATE = f"""#!{sys.executable}
import json, sys, time
from pathlib import Path

here = Path(__file__).parent
if sys.argv[1:3] == ["pr", "view"]:
    merged = (here / "merged").exists()
    print(json.dumps({{
        "state": "MERGED" if merged else "OPEN",
        "mergeStateStatus": "CLEAN",
        "reviewDecision": "",
        "headRefOid": "{A}",
        "baseRefName": "main",
        "statusCheckRollup": [],
    }}))
elif sys.argv[1:3] == ["pr", "merge"]:
    (here / "asked").touch()
    if (here / "merges-before-it-answers").exists():
        (here / "merged").touch()
        time.sleep(60)
    time.sleep(1)
    (here / "merged").touch()
else:
    print("[]" if "rules/" in sys.argv[-1] else '{{"contexts": []}}')
"""


def wait_for(file):
    deadline = time.monotonic() + 20
    while not file.exists():
        assert time.monotonic() < deadline, f"no {file.name}"
        time.sleep(0.01)


@pytest.fixture
def forge(tmp_path, monkeypatch):
    folder = tmp_path / "bin"
    folder.mkdir()
    gh = folder / "gh"
    gh.write_text(GH_THAT_ANSWERS_LATE)
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", str(folder), prepend=os.pathsep)
    return folder


@pytest.fixture
def run_dir(tmp_path):
    item = {
        "status": "running",
        "next": "L7",
        "pr": 17,
        "level": 3,
        "approved": {"commit": A, "seen": A, "at": AT},
    }
    settings = {"merge_authority": True}
    folder = tmp_path / "run"
    folder.mkdir()
    (folder / "state.json").write_text(
        json.dumps({"settings": settings, "items": {"a": item}})
    )
    return folder


@pytest.mark.parametrize("stop", [None, signal.SIGTERM, signal.SIGKILL])
def test_a_withdrawal_waits_for_a_merge_that_its_watch_has_begun(
    forge, run_dir, stop
):
    options = ["--merge", "--run", str(run_dir), "--subject", "a"]
    with subprocess.Popen(
        [sys.executable, WATCH, "17", *options, "--interval", "0"],
        stdout=subprocess.PIPE,
        text=True,
    ) as watch:
        wait_for(forge / "asked")
        if stop:
            watch.send_signal(stop)
            watch.wait()
        assert not (forge / "merged").exists()

        withdrawal = subprocess.run(
            [
                *(sys.executable, APPROVAL, "withdraw", run_dir, "a", "wait"),
                *("--at", AT),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

        assert withdrawal.stdout.strip() == f"withdrawn: {A}"
        assert (forge / "merged").exists()


def test_a_merge_that_was_cut_short_is_looked_up_on_github(
    forge, run_dir, monkeypatch, capsys
):
    (forge / "merges-before-it-answers").touch()
    spec = importlib.util.spec_from_file_location("watch_pr", WATCH)
    watch_pr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(watch_pr)
    monkeypatch.setattr(watch_pr, "SECONDS_TO_MERGE", 1.0)

    status = watch_pr.main(
        ["17", "--merge", "--run", str(run_dir), "--subject", "a"]
    )

    assert (status, capsys.readouterr().out.splitlines()[-1]) == (0, "merged")
    with watch_pr.locked(run_dir, 0.05):
        assert (forge / "asked").exists()
