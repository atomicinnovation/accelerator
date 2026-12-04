import re
import tomllib
from pathlib import Path, PurePosixPath

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
FRONTEND = "cli/visualiser/frontend"


def _load_mise() -> dict:
    return tomllib.loads((REPO_ROOT / "mise.toml").read_text())


@pytest.fixture
def mise() -> dict:
    return _load_mise()


def _declared_sources() -> list[tuple[str, str]]:
    return [
        (name, pattern)
        for name, task in _load_mise()["tasks"].items()
        for pattern in task.get("sources", [])
    ]


@pytest.mark.parametrize(("task", "pattern"), _declared_sources())
def test_every_task_source_pattern_matches_a_file(task, pattern) -> None:
    assert any(match.is_file() for match in REPO_ROOT.glob(pattern)), (
        f"{task} lists the source {pattern!r}, which matches no file — an "
        f"edit to the real input would leave the task's cache stale"
    )


def _task(mise: dict, name: str) -> dict:
    return mise["tasks"][name]


def _sources(mise: dict, name: str) -> list[str]:
    return _task(mise, name).get("sources", [])


def _is_source(path: str, sources: list[str]) -> bool:
    return any(PurePosixPath(path).full_match(pattern) for pattern in sources)


@pytest.mark.parametrize(
    "input_file", [f"{FRONTEND}/package.json", f"{FRONTEND}/package-lock.json"]
)
def test_the_frontend_install_reruns_when_its_inputs_change(mise, input_file):
    assert _is_source(input_file, _sources(mise, "deps:install:node"))


def test_the_frontend_install_never_counts_its_own_install_as_a_change(mise):
    assert not _is_source(
        f"{FRONTEND}/node_modules/.package-lock.json",
        _sources(mise, "deps:install:node"),
    )


def test_the_frontend_install_is_judged_by_npms_own_lockfile_copy(mise):
    assert _task(mise, "deps:install:node").get("outputs") == [
        f"{FRONTEND}/node_modules/.package-lock.json"
    ], (
        "only npm writes node_modules/.package-lock.json, and npm ci "
        "deletes it first, so a failed or deleted install counts as stale; "
        "a glob over node_modules would see tsc and Vite caches as outputs"
    )


VITE_CONFIG = REPO_ROOT / FRONTEND / "vite.config.ts"

BUNDLE_INPUTS = [
    f"{FRONTEND}/src/main.tsx",
    f"{FRONTEND}/src/components/ActivityFeed/ActivityFeed.tsx",
    f"{FRONTEND}/public/fonts/Inter-Bold.woff2",
    f"{FRONTEND}/index.html",
    f"{FRONTEND}/vite.config.ts",
    f"{FRONTEND}/tsconfig.json",
    f"{FRONTEND}/tsconfig.app.json",
    f"{FRONTEND}/package.json",
    f"{FRONTEND}/package-lock.json",
]

FILES_THE_BUILD_WRITES = [
    f"{FRONTEND}/tsconfig.e2e.tsbuildinfo",
    f"{FRONTEND}/node_modules/.tmp/tsconfig.app.tsbuildinfo",
    f"{FRONTEND}/dist/index.html",
    f"{FRONTEND}/dist/.vite/manifest.json",
]


@pytest.mark.parametrize("input_file", BUNDLE_INPUTS)
def test_the_frontend_build_reruns_when_a_bundle_input_changes(
    mise, input_file
):
    assert _is_source(input_file, _sources(mise, "build:frontend"))


@pytest.mark.parametrize("written", FILES_THE_BUILD_WRITES)
def test_the_frontend_build_never_counts_its_own_output_as_a_change(
    mise, written
):
    assert not _is_source(written, _sources(mise, "build:frontend")), (
        f"{written} is written by the build, so matching it as a source "
        f"would make build:frontend invalidate itself"
    )


def test_the_frontend_build_is_judged_by_the_vite_manifest(mise):
    assert _task(mise, "build:frontend").get("outputs") == [
        f"{FRONTEND}/dist/.vite/manifest.json"
    ], (
        "only a real Vite build writes the manifest; dist/index.html is "
        "also written by build:frontend:stub, and a placeholder newer than "
        "the sources would make mise skip the real build"
    )


def _vite_build_block() -> str:
    code = "\n".join(
        line
        for line in VITE_CONFIG.read_text().splitlines()
        if not line.lstrip().startswith("//")
    )
    assert "build:" in code, "vite.config.ts has no build block"
    opening = code.index("{", code.index("build:"))
    depth = 0
    for position in range(opening, len(code)):
        depth += {"{": 1, "}": -1}.get(code[position], 0)
        if depth == 0:
            return code[opening : position + 1]
    raise AssertionError("vite.config.ts's build block never closes")


def test_vite_writes_the_manifest_the_frontend_build_is_judged_by():
    assert re.search(r"\bmanifest:\s*true\b", _vite_build_block()), (
        "vite.config.ts must set build.manifest: true, or build:frontend "
        "never writes its declared output and reruns on every run"
    )
