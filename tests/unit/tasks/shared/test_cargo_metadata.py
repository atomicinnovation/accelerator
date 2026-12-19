import json
import subprocess
from types import SimpleNamespace

import pytest

from tasks.shared import cargo_metadata
from tasks.shared.cargo_metadata import DependencyGraph

PATCHED = "path+file:///w/cli/patches/zstd#zstd@0.14.3"
WRAPPER = "registry+https://github.com/rust-lang/crates.io-index#flate@0.3.5"
EMBED = "registry+https://github.com/rust-lang/crates.io-index#embed@8.12.0"
SERDE = "registry+https://github.com/rust-lang/crates.io-index#serde@1.0.0"


def _node(package_id: str, *dependencies: str) -> dict:
    return {
        "id": package_id,
        "dependencies": list(dependencies),
        "deps": [{"pkg": d} for d in dependencies],
    }


def _metadata(*nodes: dict) -> dict:
    return {"packages": [], "resolve": {"nodes": list(nodes), "root": None}}


GRAPH = DependencyGraph.from_metadata(
    _metadata(
        _node(PATCHED),
        _node(WRAPPER, PATCHED),
        _node(EMBED, WRAPPER, SERDE),
        _node(SERDE),
    )
)


def test_the_dependents_of_a_crate_include_every_crate_above_it():
    assert GRAPH.dependents_of({PATCHED}) == {PATCHED, WRAPPER, EMBED}


def test_a_crate_nothing_depends_on_has_only_itself_as_dependent():
    assert GRAPH.dependents_of({EMBED}) == {EMBED}


def test_a_crate_outside_the_graph_has_only_itself_as_dependent():
    assert GRAPH.dependents_of({"unknown"}) == {"unknown"}


def test_resolves_the_workspace_once_per_process(monkeypatch):
    calls = []

    def run(argv, **_kwargs):
        calls.append(argv)
        return SimpleNamespace(stdout=json.dumps(_metadata(_node(SERDE))))

    monkeypatch.setattr(cargo_metadata.subprocess, "run", run)
    cargo_metadata.resolved_dependencies.cache_clear()

    first = cargo_metadata.resolved_dependencies()
    second = cargo_metadata.resolved_dependencies()

    assert first is second
    assert first == DependencyGraph({SERDE: frozenset()})
    assert len(calls) == 1
    assert "--no-deps" not in calls[0]
    assert calls[0][:6] == [
        "cargo",
        "metadata",
        "--format-version",
        "1",
        "--locked",
        "--manifest-path",
    ]


def test_a_failed_resolve_raises_the_process_error(monkeypatch):
    def run(argv, **_kwargs):
        raise subprocess.CalledProcessError(101, argv)

    monkeypatch.setattr(cargo_metadata.subprocess, "run", run)
    cargo_metadata.resolved_dependencies.cache_clear()

    with pytest.raises(subprocess.CalledProcessError):
        cargo_metadata.resolved_dependencies()
