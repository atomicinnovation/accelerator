import json
import subprocess
from pathlib import Path

import httpx
import pytest
from invoke import Context, Exit, Result

from tasks.shared.targets import host_platform
from tasks.shared.vendor.archive import write_deterministic_archive
from tasks.shared.vendor.browsers import UnpinnedRevisionError
from tasks.test import integration, runtime_trees

_EXECUTABLES = {"driver": "node", "browser": "chrome-headless-shell"}
_SOUND_RUNTIME = {"driver": "driver\n", "browser": "browser\n"}
_PASSING_SUITES = Result(stdout="# pass 38\n# fail 0\n# skipped 0\n")
_WARMED_UP = Result(stdout="")
_WRONG_DIGEST = "0" * 64


def _refusal(cause):
    envelope = {"error": "ensure-failed", "cause": cause, "artifact": "driver"}
    return Result(stderr=f"{json.dumps(envelope)}\n", exited=1)


_DIGEST_MISMATCH = _refusal("digest-mismatch")


def _archive(directory, artifact):
    return directory / f"accelerator-{artifact}-{host_platform()}.tar.gz"


class Assembly:
    """Stands in for the two assembly stages the release runs."""

    def __init__(self, sources):
        self._sources = sources
        self.verified_platforms = []
        self.assembled_platforms = []
        self.refusal = None

    def verify_inputs(self, platform, inputs, *, pins):
        self.verified_platforms.append(platform)
        if self.refusal:
            raise self.refusal

    def assemble_archives(self, platform, *, inputs, staging, archives, pins):
        self.assembled_platforms.append(platform)
        for artifact in _EXECUTABLES:
            write_deterministic_archive(
                self._sources / artifact, _archive(archives, artifact)
            )


class Pins:
    def __init__(self, path, digests):
        self.path = path
        self.digests = digests
        self.pin(digests)

    def pin(self, digests):
        self.path.write_text(
            "".join(
                f"[assembled_sha256.{artifact}]\n"
                f'{host_platform()} = "{digest}"\n'
                for artifact, digest in digests.items()
            )
        )


class Lane:
    def __init__(self, context, target, assembly, pins):
        self._context = context
        self.target = target
        self.kept = target / "archives"
        self.assembly = assembly
        self.pins = pins
        self.launcher_calls = 0

    def runtime_tested_when_the_launcher_answers(self, answer):
        tested = {}

        def run(command, **arguments):
            if "cache ensure" in command:
                self.launcher_calls += 1
                return answer
            if command.startswith("node --test"):
                for artifact, executable in _EXECUTABLES.items():
                    variable = f"ACCELERATOR_TREE_{artifact.upper()}"
                    tree = Path(arguments["env"][variable])
                    tested[artifact] = (tree / executable).read_text()
                return _PASSING_SUITES
            return _WARMED_UP

        self._context.run.side_effect = run
        integration.design_automation(self._context)
        return tested


@pytest.fixture
def lane(mocker, monkeypatch, tmp_path):
    sources = tmp_path / "sources"
    digests = {}
    for artifact, executable in _EXECUTABLES.items():
        tree = sources / artifact
        tree.mkdir(parents=True)
        (tree / executable).write_text(f"{artifact}\n")
        digests[artifact] = write_deterministic_archive(
            tree, tmp_path / f"{artifact}.tar.gz"
        ).archive_sha256
        monkeypatch.delenv(
            f"ACCELERATOR_TREE_{artifact.upper()}", raising=False
        )
    monkeypatch.setenv("ACCELERATOR_BIN", "/dev/launcher")
    lane = Lane(
        mocker.MagicMock(spec=Context),
        tmp_path / "target",
        Assembly(sources),
        Pins(tmp_path / "pins.toml", digests),
    )
    monkeypatch.setattr(runtime_trees, "platform_archives", lane.assembly)
    monkeypatch.setattr(runtime_trees, "PINS_TOML", lane.pins.path)
    monkeypatch.setattr(runtime_trees, "BUILT_ARCHIVES", lane.kept)
    monkeypatch.setattr(runtime_trees, "CLI_TARGET_DIR", lane.target)
    return lane


def _kept_archives(lane):
    return sorted(path.name for path in lane.kept.glob("*"))


def test_a_digest_mismatch_builds_the_runtime_and_runs_the_suites_on_it(lane):
    tested = lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    assert tested == _SOUND_RUNTIME
    assert lane.assembly.verified_platforms == [host_platform()]
    assert lane.assembly.assembled_platforms == [host_platform()]


@pytest.mark.parametrize(
    "answer",
    [
        *(
            pytest.param(_refusal(cause), id=cause)
            for cause in (
                "unreachable",
                "signature-mismatch",
                "disk-shortfall",
                "cache-unwritable",
                "materialisation-in-progress",
                "artifact-unavailable",
                "a-cause-the-lane-does-not-know",
            )
        ),
        pytest.param(
            Result(stderr="digest-mismatch, but in prose\n", exited=1),
            id="prose",
        ),
        pytest.param(
            Result(stderr='["cause", "digest-mismatch"]\n', exited=1),
            id="other-json",
        ),
        pytest.param(Result(stderr="", exited=1), id="no-output"),
    ],
)
def test_any_other_refusal_fails_the_lane_and_builds_nothing(lane, answer):
    with pytest.raises(Exit) as refused:
        lane.runtime_tested_when_the_launcher_answers(answer)

    assert answer.stderr.strip() in str(refused.value)
    assert lane.assembly.verified_platforms == []


@pytest.mark.parametrize("artifact", _EXECUTABLES)
def test_a_build_that_differs_from_its_pin_is_refused_and_not_kept(
    lane, artifact
):
    lane.pins.pin({**lane.pins.digests, artifact: _WRONG_DIGEST})

    with pytest.raises(Exit) as refused:
        lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    assert lane.pins.digests[artifact] in str(refused.value)
    assert _WRONG_DIGEST in str(refused.value)
    assert _kept_archives(lane) == []


@pytest.mark.parametrize(
    "refusal",
    [
        ValueError("npm registry signature does not verify"),
        UnpinnedRevisionError("the pinned revision is not the declared one"),
        httpx.ConnectError("nodejs.org is unreachable"),
        FileNotFoundError("cosign"),
        subprocess.TimeoutExpired("gpg", 60),
    ],
    ids=lambda refusal: type(refusal).__name__,
)
def test_inputs_that_cannot_be_verified_fail_the_lane_before_assembly(
    lane, refusal
):
    lane.assembly.refusal = refusal

    with pytest.raises(Exit) as refused:
        lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    assert str(refusal) in str(refused.value)
    assert lane.assembly.assembled_platforms == []
    assert _kept_archives(lane) == []


def test_kept_archives_need_neither_the_launcher_nor_a_second_build(lane):
    lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    tested = lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    assert tested == _SOUND_RUNTIME
    assert lane.launcher_calls == 1
    assert lane.assembly.verified_platforms == [host_platform()]


@pytest.mark.parametrize("artifact", _EXECUTABLES)
def test_a_changed_kept_archive_is_not_used(lane, artifact):
    lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)
    _archive(lane.kept, artifact).write_bytes(b"not what was built")

    tested = lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    assert tested == _SOUND_RUNTIME
    assert lane.assembly.assembled_platforms == [host_platform()] * 2


def test_a_run_leaves_only_the_kept_archives_behind(lane):
    lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    assert [path.name for path in lane.target.iterdir()] == [lane.kept.name]
    assert _kept_archives(lane) == sorted(
        _archive(lane.kept, artifact).name for artifact in _EXECUTABLES
    )


def test_a_build_shows_what_the_launcher_said(lane, capsys):
    lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)

    assert _DIGEST_MISMATCH.stderr.strip() in capsys.readouterr().out


def _runtime_sources(output):
    return [
        line
        for line in output.splitlines()
        if line.startswith("design-automation: runtime from ")
    ]


def test_the_lane_says_once_where_its_runtime_came_from(lane, capsys, tmp_path):
    launchers = {
        artifact: tmp_path / "sources" / artifact for artifact in _EXECUTABLES
    }
    ready = Result(
        stdout="".join(
            f"{artifact}\t{tree}\tlease\n"
            for artifact, tree in launchers.items()
        )
    )

    lane.runtime_tested_when_the_launcher_answers(ready)
    assert _runtime_sources(capsys.readouterr().out) == [
        "design-automation: runtime from the launcher's trees"
    ]

    lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)
    assert _runtime_sources(capsys.readouterr().out) == [
        "design-automation: runtime from archives built now from the "
        "publishers' files"
    ]

    lane.runtime_tested_when_the_launcher_answers(_DIGEST_MISMATCH)
    assert _runtime_sources(capsys.readouterr().out) == [
        "design-automation: runtime from archives that an earlier run of "
        "this lane built"
    ]
