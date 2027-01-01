import importlib.util
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from watch_support import FakeClock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SETTINGS = {"involvement": {"run": 2}, "merge_authority": True}


@pytest.fixture
def script():
    def load(name):
        spec = importlib.util.spec_from_file_location(
            name, SCRIPTS / f"{name}.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    return load


@pytest.fixture
def watch_pr(script):
    return script("watch_pr")


@pytest.fixture
def watch(watch_pr, capsys):
    def run(github, *arguments):
        clock = FakeClock()
        status = watch_pr.main(
            ["17", "--interval", "10", "--timeout", "1000", *arguments],
            github=github,
            clock=clock,
            stamp=lambda: "2026-03-04T05:06:07+00:00",
        )
        return status, capsys.readouterr().out.splitlines()

    return run


@pytest.fixture
def record(tmp_path):
    def write(settings=None, others=None, **fields):
        item = {"status": "running", "next": "L7", "pr": 17, **fields}
        state = {
            "settings": SETTINGS | (settings or {}),
            "items": {"a": item, **(others or {})},
        }
        (tmp_path / "state.json").write_text(json.dumps(state))
        return tmp_path

    return write
